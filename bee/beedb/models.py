import datetime
import decimal
import io
import logging
import posixpath
import re

from django.contrib.auth.models import User  # type: ignore
from django.core.files.base import ContentFile  # type: ignore
from django.core.exceptions import ValidationError  # type: ignore
from django.core.validators import MaxValueValidator, MinValueValidator  # type: ignore
from django.db import models, transaction  # type: ignore
from django.db.models.signals import post_delete, post_save  # type: ignore
from django.dispatch import receiver  # type: ignore
from django.utils import timezone  # type: ignore

# define some re-used choice options
VARROA_CHOICES = [
    (0, "Not recorded"),
    (1, "No varroa seen"),
    (2, "1 - 2 varroa / 300 bees"),
    (3, "3 - 6 varroa / 300 bees"),
    (4, "7 - 15 varroa / 300 bees"),
    (5, "More than 15 varroa / 300 bees"),
]

QUEEN_CELL_CHOICES = [
    (0, "Not recorded"),
    (1, "None"),
    (2, "Swarm cells"),
    (3, "Supersedure cells"),
    (4, "Emergency cells"),
]

EGG_CHOICES = [
    (0, "Not recorded"),
    (1, "Lots of eggs & larvae, good brood pattern"),
    (2, "Lots of eggs & larvae, but spotty brood"),
    (3, "Small - reasonable eggs & larvae"),
    (4, "A few larvae, no eggs seen"),
    (5, "None"),
]

DISEASE_CHOICES = [
    (0, "Not recorded"),
    (1, "No disease present"),
    (3, "Some disease"),
    (5, "Heavy disease infection"),
]

TEMPER_CHOICES = [
    (0, "Not recorded"),
    (1, "Calm bees"),
    (3, "Bees a bit defensive"),
    (5, "Bees attack beekeeper"),
]

STATUS_CHOICES = [
    ("C", "Current"),
    ("D", "Dead"),
    ("A", "Absconded"),
    ("S", "Sold/given"),
    ("M", "Combined"),
]

APIARY_STATUS_CHOICES = [
    ("C", "Current"),
    ("R", "Retired"),
]
# Create your models here.


# Retired apiaries stay in the reports this long after retiring.
RETIRED_REPORT_DAYS = 365


class ApiaryQuerySet(models.QuerySet):
    def forReports(self, beek):
        """A beekeeper's apiaries to offer in reports: every current one,
        plus those retired in the last RETIRED_REPORT_DAYS days."""
        cutoff = timezone.now() - datetime.timedelta(days=RETIRED_REPORT_DAYS)
        return self.filter(beek=beek).filter(
            models.Q(status="C") | models.Q(status="R", status_dt__gte=cutoff)
        )


class Apiary(models.Model):
    """A beekeeper's site. Status is Current or Retired; status_dt records
    when it last changed (set when the apiary is retired or reinstated)."""

    objects = ApiaryQuerySet.as_manager()

    # beekold1 = models.ForeignKey(Beek, on_delete=models.SET_NULL, null=True, blank=True)
    beek = models.ForeignKey(User, on_delete=models.CASCADE)
    apiaryID = models.CharField(max_length=50)
    descr = models.TextField(blank=True, null=True)
    latitude = models.DecimalField(max_digits=12, decimal_places=7, default=0)  # type: ignore
    longitude = models.DecimalField(max_digits=12, decimal_places=7, default=0)  # type: ignore
    ownerResident = models.CharField(
        "Name of owner / occupier", max_length=200, blank=True, null=True
    )
    residentPhone = models.CharField(max_length=50, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    location = models.TextField(
        blank=True, null=True, help_text="Where the hives are located"
    )
    hazards = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=1,
        choices=APIARY_STATUS_CHOICES,
        default="C",
        help_text="Retired apiaries are hidden from the apiary list",
    )
    status_dt = models.DateTimeField(
        null=True, blank=True, help_text="When the status last changed"
    )

    class Meta:
        ordering = ["apiaryID"]

    def __str__(self):
        return self.apiaryID

    @property
    def isRetired(self):
        return self.status == "R"

    def currentColonies(self):
        """Colonies still in this apiary (status Current)."""
        return self.colony_set.filter(status="C")  # type: ignore

    def canRetire(self):
        """An apiary can only be retired once it has no current colonies."""
        return not self.isRetired and not self.currentColonies().exists()

    def openReminders(self):
        """Open reminders for the apiary itself and for its current colonies,
        soonest first. Colony reminders are found through the colony, so a
        moved colony's reminders follow it to its new apiary."""
        return (
            Diary.objects.filter(completed=False)
            .filter(
                models.Q(colony__isnull=True, apiary=self)
                | models.Q(colony__apiary=self, colony__status="C")
            )
            .select_related("colony")
            .order_by("dueDt")
        )

    def apiaryReminders(self):
        """Reminders for the apiary itself (not linked to a colony)."""
        return self.diary_set.filter(colony__isnull=True)  # type: ignore

    def diaryDue(self):
        """Apiary reminders that are due and have already been emailed."""
        return (
            self.apiaryReminders()
            .order_by("dueDt")
            .filter(dueDt__lt=timezone.now(), completed=False, notifyDt__isnull=False)
        )

    def diaryDueNew(self):
        """Apiary reminders that are due and have not been emailed yet."""
        return (
            self.apiaryReminders()
            .order_by("dueDt")
            .filter(dueDt__lt=timezone.now(), completed=False, notifyDt__isnull=True)
        )


class Profile(models.Model):
    """
    This model is used to extend the user model.

    """

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    phoneNumber = models.CharField(max_length=50, blank=True, null=True)
    bkRegistration = models.CharField(max_length=10, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    lastApiary = models.ForeignKey(
        Apiary,
        blank=True,
        null=True,
        help_text="The last apiary selected from the index page",
        on_delete=models.SET_NULL,
    )
    inspectPeriodSummer = models.IntegerField(
        "Days between inspections in summer", default=14
    )
    inspectPeriodAutumn = models.IntegerField(
        "Days between inspections in autumn/fall", default=14
    )
    inspectPeriodWinter = models.IntegerField(
        "Days between inspections in winter", default=60
    )
    inspectPeriodSpring = models.IntegerField(
        "Days between inspections in spring", default=7
    )
    inspectHealthIndex = models.BooleanField(default=True)
    inspectManualIndex = models.BooleanField(default=False)
    inspectDiaryAdd = models.BooleanField(default=True)

    commsWeeklySummary = models.BooleanField(
        "Do you want weekly summary emails?", default=False
    )
    commsInspectionReminder = models.BooleanField(default=False)
    commsLstWeeklyEmail = models.DateTimeField(null=True, blank=True)

    # Queen tracking is optional (card 18): off until the beekeeper turns it
    # on. Turning it off hides queen pages but never deletes queen records.
    trackQueens = models.BooleanField("Track my queens", default=False)
    queenReplaceYears = models.PositiveSmallIntegerField(
        "Replace queens after this many years",
        default=2,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
    )

    def __str__(self):
        return self.user.username


@receiver(post_save, sender=User)
def createProfile(sender, **kwargs):
    if kwargs.get("created", False):
        Profile.objects.get_or_create(user=kwargs.get("instance"))


class Colony(models.Model):
    SIZE_CHOICES = [
        (1, "Micro - 3 - mini frames"),
        (2, "Little - queen castle or nuc"),
        (3, "Small - single storey brood chamber, 9-10 frames"),
        (4, "Large - double storey brood chamber, 18 - 20 frames"),
        (5, "Huge - 3 or more storey brood chamber"),
    ]

    apiary = models.ForeignKey(Apiary, on_delete=models.CASCADE)
    colonyID = models.CharField(max_length=50)
    descr = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    status = models.CharField(
        max_length=1,
        help_text="Current status of hive)",
        choices=STATUS_CHOICES,
        default="C",
    )
    status_dt = models.DateTimeField(null=True, blank=True, default=timezone.now)
    lastAction = models.DateTimeField(null=True, blank=True, default=timezone.now)
    queenRight = models.BooleanField(default=True)
    size = models.IntegerField(
        default=3,
        help_text="Size of the colony",
        choices=SIZE_CHOICES,
    )

    class Meta:
        ordering = ["colonyID"]

    def __str__(self):
        return self.colonyID

    def lastInspection(self):
        lstInsp = self.inspection_set.order_by("-dt")[:1]  # type: ignore
        if len(lstInsp) > 0:
            return lstInsp[0]
        else:
            # logging.debug("No inspections available")
            return

    def statusDisplay(self):
        for e in STATUS_CHOICES:
            if e[0] == self.status:
                return e[1]
        return "?"

    def diaryDue(self):
        """
        Return a list of due diary entries, that have already nee notified
        """
        dueDiaries = self.diary_set.order_by("dueDt").filter(  # type: ignore
            dueDt__lt=timezone.now(), completed=False, notifyDt__isnull=False
        )
        return dueDiaries

    def diaryDueNew(self):
        """
        Return a list of due diary entries, that have not yet been notified"""
        dueDiaries = self.diary_set.order_by("dueDt").filter(  # type: ignore
            dueDt__lt=timezone.now(), completed=False, notifyDt__isnull=True
        )
        return dueDiaries


class Inspection(models.Model):
    """
    Model for colony inspections
    """

    # These choices are overwritten from a DB table, but are necessary for validation
    WEIGHT_CHOICES = [
        (0, "Not recorded"),
        (1, "Not recorded"),
        (2, "Not recorded"),
        (3, "Not recorded"),
        (4, "Not recorded"),
        (5, "No stores"),
    ]

    colony = models.ForeignKey(Colony, on_delete=models.CASCADE)
    dt = models.DateTimeField(
        null=True,
        blank=True,
        default=timezone.now,
    )
    notes = models.TextField(blank=True, null=True)
    numbers = models.IntegerField(
        default=0,
    )
    eggs = models.IntegerField(
        help_text="How much eggs and larvae is in the hive?",
        choices=EGG_CHOICES,
        default=0,
    )
    varroa = models.IntegerField(
        help_text="How much varroa is in the hive?",
        choices=VARROA_CHOICES,
        default=0,
    )
    weight = models.IntegerField(
        default=0,
    )
    disease = models.IntegerField(
        help_text="How healthy is the hive?",
        choices=DISEASE_CHOICES,
        default=0,
    )
    temper = models.IntegerField(
        help_text="How happy is the hive?",
        choices=TEMPER_CHOICES,
        default=0,
    )
    broodFrames = models.IntegerField(
        help_text="Number of frames with brood", default=0
    )

    queen_seen = models.BooleanField(default=False)
    # Queen tracking (card 919): only on the pages when tracking is on
    queenCells = models.IntegerField(
        "Queen cells",
        help_text="Any queen cells, and what kind?",
        choices=QUEEN_CELL_CHOICES,
        default=0,
    )
    markedQueenSeen = models.BooleanField(
        "Marked queen seen",
        default=False,
        help_text="Was the colony's marked queen seen?",
    )
    # addDiary = models.BooleanField(default=False, help_text="Add a reminder?")
    # addTreatment = models.BooleanField(
    #    default=False, help_text="Add a reminder?")
    size = models.IntegerField(blank=True, null=True)

    class Meta:
        ordering = ["-dt"]

    def numChoiceDisplay(self):
        Numbs = (
            SizeChoice.objects.filter(size=self.size)
            .filter(type__iexact="Number")
            .filter(value=self.numbers)
        )
        if Numbs:
            return Numbs[0].text
        return " "

    def weightChoiceDisplay(self):
        Numbs = (
            SizeChoice.objects.filter(size=self.size)
            .filter(type__iexact="Weight")
            .filter(value=self.weight)
        )
        if Numbs:
            return Numbs[0].text
        return " "

    def varroaChoiceDisplay(self):
        for v in VARROA_CHOICES:
            if v[0] == self.varroa:
                return v[1]
        return "?"

    def eggChoiceDisplay(self):
        for e in EGG_CHOICES:
            if e[0] == self.eggs:
                return e[1]
        return "?"

    def diseaseChoiceDisplay(self):
        for e in DISEASE_CHOICES:
            if e[0] == self.disease:
                return e[1]
        return "?"

    def temperChoiceDisplay(self):
        for e in TEMPER_CHOICES:
            if e[0] == self.temper:
                return e[1]
        return "?"

    def healthScore(self):
        nPoss = 0
        nScore = 0
        if self.numbers > 0:
            nPoss = nPoss + 5
            nScore = nScore + 6 - self.numbers

        if self.eggs > 0:
            nPoss = nPoss + 5
            nScore = nScore + 6 - self.eggs

        if self.varroa > 0:
            # No varroa seen (1) earns all 10 points, then 2 fewer a step.
            nPoss = nPoss + 10
            nScore = nScore + 12 - self.varroa * 2
        else:
            nPoss = nPoss + 1

        if self.weight > 0:
            nPoss = nPoss + 5
            nScore = nScore + 6 - self.weight

        if self.disease > 0:
            nPoss = nPoss + 3
            nScore = nScore + 4 - self.disease

        if self.temper > 0:
            nPoss = nPoss + 3
            nScore = nScore + 4 - self.temper

        # logging.debug(
        #    f"Health score, Poss: {nPoss}, Score {nScore}, result {(nScore / nPoss) * 100}%")
        return (nScore / nPoss) * 100

    def scoredHealth(self):
        """Health score 0-100 rounded to a whole number, or None when none of
        the scored items was recorded. healthScore() gives 0 then, which
        would read as a very sick colony."""
        scored = (
            self.numbers,
            self.eggs,
            self.varroa,
            self.weight,
            self.disease,
            self.temper,
        )
        if not any(v and v > 0 for v in scored):
            return None
        return round(self.healthScore())

    def __str__(self):
        return f"Date: {self.dt}, Colony: {self.colony.colonyID}, health: {self.healthScore():.1f}"


class Transfer(models.Model):
    colony = models.ForeignKey(Colony, on_delete=models.SET_NULL, null=True, blank=True)
    dt = models.DateTimeField(null=True, blank=True, default=timezone.now)
    outgoing = models.BooleanField(
        default=True, help_text="True if colony going to another beekeeper"
    )
    transaction = models.IntegerField(
        default=0,
        help_text="1 - Sold/given, 2 - Bought/received, 3 - Swarm, 4 - New entry, 5 - Split",
    )
    beek_name = models.CharField(max_length=50, blank=True, null=True)
    beek_registration = models.CharField(max_length=50, blank=True, null=True)
    beek_email = models.EmailField(max_length=50, blank=True, null=True)
    beek_phone = models.CharField(max_length=50, blank=True, null=True)
    beek_address = models.TextField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    cost = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)
    location = models.CharField(max_length=200, blank=True, null=True)
    size = models.IntegerField(
        default=0,
        help_text="1 - Small (0 - 3 frames), 2 - Medium (4 - 8 frames), 3 - Regular(9 - 20 frames), 4 Large (>20 frames)",
    )

    class Meta:
        ordering = ["-dt"]

    def __str__(self):
        return f"Colony: {self.colony.colonyID}"  # type: ignore


# International queen marking colours, by the last digit of the year she
# emerged: 1/6 white, 2/7 yellow, 3/8 red, 4/9 green, 5/0 blue.
MARK_COLOURS = ["blue", "white", "yellow", "red", "green"]


# A default queen name: "#2026-3" (card 925).
DEFAULT_REF = re.compile(r"^#(\d{4})-(\d+)$")


def markColourForYear(year):
    """The marking colour for a queen that emerged in this year."""
    return MARK_COLOURS[year % 5]


class Queen(models.Model):
    """A queen bee (card 18). She belongs to the beekeeper rather than a
    colony: she can be caged, banked, sold or dead. colony is the colony
    she heads now; her history is in Audit rows with queen set."""

    MARK_CHOICES = [
        ("", "Not marked"),
        ("white", "White (years ending 1 or 6)"),
        ("yellow", "Yellow (years ending 2 or 7)"),
        ("red", "Red (years ending 3 or 8)"),
        ("green", "Green (years ending 4 or 9)"),
        ("blue", "Blue (years ending 5 or 0)"),
        ("other", "Other colour"),
    ]

    SOURCE_CHOICES = [
        ("U", "Unknown"),
        ("O", "Own rearing"),
        ("B", "Bought"),
        ("W", "Swarm"),
        ("S", "Supersedure"),
        ("E", "Emergency"),
        ("A", "Walk-away split"),
    ]

    # Laying, virgin and caged/banked queens are current; the rest are past.
    CURRENT_STATUSES = ("L", "V", "C")
    STATUS_CHOICES = [
        ("L", "Laying"),
        ("V", "Virgin / not yet mated"),
        ("C", "Caged or banked"),
        ("S", "Superseded"),
        ("R", "Replaced"),
        ("D", "Dead"),
        ("M", "Missing"),
        ("X", "Sold or given away"),
    ]

    beek = models.ForeignKey(User, on_delete=models.CASCADE)
    colony = models.ForeignKey(
        Colony,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="The colony she heads now",
    )
    ref = models.CharField("Name or tag", max_length=50)
    year = models.PositiveSmallIntegerField(
        "Year she emerged",
        validators=[MinValueValidator(1990), MaxValueValidator(2100)],
    )
    emergedDt = models.DateField("Date she emerged", null=True, blank=True)
    markColour = models.CharField(
        "Marking colour", max_length=6, choices=MARK_CHOICES, blank=True, default=""
    )
    clipped = models.BooleanField("Wing clipped", default=False)
    source = models.CharField(max_length=1, choices=SOURCE_CHOICES, default="U")
    supplier = models.CharField(max_length=100, blank=True, default="")
    line = models.CharField("Line or breed", max_length=100, blank=True, default="")
    mother = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="daughters",
    )
    introducedDt = models.DateTimeField(
        "Introduced to her colony", null=True, blank=True
    )
    status = models.CharField(max_length=1, choices=STATUS_CHOICES, default="L")
    statusDt = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-year", "ref"]

    def __str__(self):
        return f"{self.ref} ({self.year})"

    def isCurrent(self):
        return self.status in self.CURRENT_STATUSES

    def suggestedColour(self):
        return markColourForYear(self.year)

    # Default names (card 925): not every beekeeper names their queens.
    # "#" + the year she emerged + a number unique among the beekeeper's
    # queens of that year, e.g. "#2026-3".
    @staticmethod
    def nextDefaultNumbers(beek):
        """{year: next number} for each year the beekeeper already has a
        default-named queen; any other year starts at 1."""
        nums = {}
        refs = Queen.objects.filter(beek=beek, ref__startswith="#").values_list(
            "ref", flat=True
        )
        for ref in refs:
            m = DEFAULT_REF.match(ref)
            if m:
                year, n = int(m.group(1)), int(m.group(2))
                nums[year] = max(nums.get(year, 1), n + 1)
        return nums

    @staticmethod
    def defaultRef(beek, year):
        """The next default name for a queen of this year, e.g. "#2026-3"."""
        return f"#{year}-{Queen.nextDefaultNumbers(beek).get(year, 1)}"

    def ageYears(self, today=None):
        """Whole years old: from emergedDt when known, else from the year
        (a queen counts as 0 in the year she emerged)."""
        today = today or timezone.localdate()
        if self.emergedDt:
            e = self.emergedDt
            return today.year - e.year - ((today.month, today.day) < (e.month, e.day))
        return max(today.year - self.year, 0)


class Audit(models.Model):
    """
    Table to store transactions
    Transaction codes:
    1 - Sell / gift to another beek
    2 - Split colony
    3 - Collect swarm
    4 - Purchase / acquire colony
    5 - Initial colony creation
    6 - Combine colonies
    7 - Move colony to new apiary
    8 - Colony dead
    9 - Apiary retired
    10 - Apiary reinstated
    11 - Queen introduced to a colony (queen and colony set)
    12 - Queen removed or replaced
    13 - Queen died or went missing
    14 - Queen status changed
    15 - Colony swarmed (it stays current; card 513)
    """

    dt = models.DateTimeField(null=True, blank=True, default=timezone.now)
    beek = models.ForeignKey(User, on_delete=models.CASCADE)
    apiary = models.ForeignKey(Apiary, on_delete=models.SET_NULL, null=True, blank=True)
    colony = models.ForeignKey(Colony, on_delete=models.SET_NULL, null=True, blank=True)
    colony1 = models.ForeignKey(
        Colony, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    transaction_cd = models.IntegerField(
        default=0,
    )
    detail = models.TextField(blank=True, null=True)
    transfer = models.ForeignKey(
        Transfer, on_delete=models.SET_NULL, null=True, blank=True
    )
    queen = models.ForeignKey(Queen, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Date: {self.dt}, beek: {self.beek.username}, Col: {self.colony.colonyID}, Tr code: {self.transaction_cd} "  # type: ignore


def _diary_default_due_dt():
    return timezone.now() + datetime.timedelta(weeks=1)


class Diary(models.Model):
    beek = models.ForeignKey(User, on_delete=models.CASCADE)
    apiary = models.ForeignKey(Apiary, on_delete=models.SET_NULL, null=True, blank=True)
    colony = models.ForeignKey(Colony, on_delete=models.SET_NULL, null=True, blank=True)
    createdDt = models.DateTimeField(null=True, blank=True, default=timezone.now)
    startDt = models.DateTimeField(null=True, blank=True)
    dueDt = models.DateTimeField("Date to complete by", default=_diary_default_due_dt)
    notifyDt = models.DateTimeField(null=True, blank=True)
    subject = models.CharField(max_length=100, null=True, blank=True)
    details = models.TextField(blank=True, null=True)
    completed = models.BooleanField(default=False)

    def __str__(self):
        return f"Beek: {self.beek.username}, Subject: {self.subject}"

    def isDue(self):
        if self.dueDt < timezone.now() and not self.completed:
            return True
        return False

    class Meta:
        ordering = ["-dueDt"]


class Config(models.Model):
    key = models.CharField(max_length=500)
    configDt = models.DateTimeField(null=True, blank=True)
    configValue = models.FloatField(null=True, blank=True)
    lastUpdate = models.DateTimeField(null=True, blank=True, default=timezone.now)

    def __str__(self):
        return f"{self.key}"


class Message(models.Model):
    """An email for background.py to send to the beekeeper."""

    beek = models.ForeignKey(User, on_delete=models.CASCADE)
    # Sent here instead of beek.email when set: confirming a new email
    # address before it replaces the old one (card 778).
    toEmail = models.EmailField(blank=True, null=True)
    subject = models.CharField(max_length=100)
    body = models.TextField(blank=True, null=True)
    html = models.TextField(blank=True, null=True)
    processed = models.BooleanField(default=False)
    createdDt = models.DateTimeField(
        default=timezone.now,
    )
    processedDt = models.DateTimeField(null=True, blank=True)
    attempts = models.IntegerField(default=0)
    lastTryDt = models.DateTimeField(null=True, blank=True)


class Feedback(models.Model):
    """
    Table to store feedback, bug reports etc
    """

    FEEDBACK_CHOICES = [
        ("F", "General feedback"),
        ("B", "Bug report (error)"),
        ("R", "Request a feature"),
        ("S", "Suggestion"),
    ]
    STATUS_CHOICES = [
        ("N", "New feedback"),
        ("I", "Issue raised"),
        ("A", "Archived"),
    ]
    beek = models.ForeignKey(User, on_delete=models.CASCADE)
    subject = models.CharField(max_length=100, help_text="A short description")
    detail = models.TextField(
        blank=True, null=True, help_text="The detail of your feedback"
    )
    feedbackType = models.CharField(
        max_length=1,
        help_text="What sort of feedback is this?",
        choices=FEEDBACK_CHOICES,
        default="F",
    )
    status = models.CharField(
        max_length=1,
        blank=True,
        null=True,
        default="N",
        choices=STATUS_CHOICES,
    )
    # status codes:
    #       N - New
    #       A - Archived (won't be seen)
    devComment = models.TextField(blank=True, null=True)
    createdDt = models.DateTimeField(
        default=timezone.now,
    )
    lstStatusDt = models.DateTimeField(null=True, blank=True)
    lstCommentDt = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.subject} (from {self.beek.username})"


class TreatmentType(models.Model):
    """
    Table to store types of treatments
    """

    name = models.CharField(max_length=100)
    manufacturer = models.CharField(max_length=100)
    organic = models.BooleanField(default=False)
    requireRemoval = models.BooleanField(default=False)
    daysInHive = models.IntegerField(blank=True, null=True)
    url = models.URLField(blank=True, null=True)
    description = models.TextField()
    instructions = models.TextField()

    def __str__(self):
        return f"{self.name}"


class Treatment(models.Model):
    treatmentType = models.ForeignKey(TreatmentType, on_delete=models.CASCADE)
    colony = models.ForeignKey(Colony, on_delete=models.CASCADE)
    completed = models.BooleanField("Treatment completed & removed", default=False)
    insertDt = models.DateTimeField(
        "Date treatment put in", default=timezone.now, blank=True, null=True
    )
    removeDt = models.DateTimeField(
        "Date treatment to be removed", blank=True, null=True
    )
    trNotes = models.TextField(blank=True, null=True)
    inspection = models.ForeignKey(
        Inspection, on_delete=models.SET_NULL, null=True, blank=True
    )
    preVarroa = models.IntegerField(
        "Varroa count before treatment",
        help_text="How much varroa is in the hive before treating?",
        choices=VARROA_CHOICES,
        default=0,
    )
    postVarroa = models.IntegerField(
        "Varroa count after treatment",
        help_text="How much varroa is in the hive after treating?",
        choices=VARROA_CHOICES,
        default=0,
    )

    def preVarroaChoiceDisplay(self):
        for v in VARROA_CHOICES:
            if v[0] == self.preVarroa:
                return v[1]
        return "?"

    def postVarroaChoiceDisplay(self):
        for v in VARROA_CHOICES:
            if v[0] == self.postVarroa:
                return v[1]
        return "?"

    def __str__(self):
        return f"{self.treatmentType.name} in {self.colony.colonyID}"


class Extraction(models.Model):
    """One honey harvest from an apiary (card 337).

    Either the honey from the colonies was mixed and weighed together
    (totalKg set, each ExtractionColony.kg empty), or each colony was
    weighed separately (totalKg empty, every ExtractionColony.kg set).
    One made from a colony's page has a single colony, weighed separately.
    """

    apiary = models.ForeignKey(Apiary, on_delete=models.CASCADE)
    # NZ date, not the server's UTC one (card 948)
    dt = models.DateField("Date extracted", default=timezone.localdate)
    honeyType = models.CharField(
        "Honey type",
        max_length=100,
        blank=True,
        help_text="e.g. Manuka, clover, bush",
    )
    totalKg = models.DecimalField(
        "Total honey (kg)", max_digits=7, decimal_places=1, null=True, blank=True
    )
    notes = models.TextField(blank=True)
    insertDt = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-dt", "-id"]

    def isMixed(self):
        """True when the colonies' honey was weighed together."""
        return self.totalKg is not None

    def kg(self):
        """Total honey in kg: totalKg, or the colonies' weights added up."""
        if self.totalKg is not None:
            return self.totalKg
        return sum((c.kg or 0 for c in self.lines.all()), decimal.Decimal("0"))  # type: ignore

    def colonies(self):
        return [line.colony for line in self.lines.select_related("colony")]  # type: ignore

    def __str__(self):
        return f"{self.dt}: {self.kg()} kg from {self.apiary.apiaryID}"


class ExtractionColony(models.Model):
    """A colony that honey in an Extraction came from, with its weight when
    it was weighed separately."""

    extraction = models.ForeignKey(
        Extraction, on_delete=models.CASCADE, related_name="lines"
    )
    colony = models.ForeignKey(Colony, on_delete=models.CASCADE)
    kg = models.DecimalField(max_digits=7, decimal_places=1, null=True, blank=True)

    class Meta:
        ordering = ["colony__colonyID"]
        constraints = [
            models.UniqueConstraint(
                fields=["extraction", "colony"], name="unique_extraction_colony"
            )
        ]

    def __str__(self):
        return f"{self.colony.colonyID} in {self.extraction}"


class SizeChoice(models.Model):
    size = models.IntegerField()
    type = models.CharField(max_length=10)
    value = models.IntegerField()
    text = models.CharField(max_length=40)

    class Meta:
        ordering = ["type", "size", "value"]

    def __str__(self):
        return f"Size: {self.size}, type: {self.type}, value: {self.value}, text: {self.text}"


def user_directory(instance, filename):
    if instance.inspection:
        return f"images/{instance.inspection.colony.apiary.beek.id}/{instance.inspection.colony.apiary.id}/{instance.inspection.colony.id}/{instance.inspection.id}/{filename}"

    if instance.colony:
        return f"images/{instance.colony.apiary.beek.id}/{instance.colony.apiary.id}/{instance.colony.id}/{filename}"

    if instance.apiary:
        return f"images/{instance.apiary.beek.id}/{instance.apiary.id}/{filename}"

    if instance.beek:
        return f"images/{instance.beek.id}/{filename}"

    return f"images/{filename}"


def thumbnail_directory(instance, filename):
    """Thumbnails sit next to their photo, in a thumbs/ folder (card 776)."""
    return posixpath.join(posixpath.dirname(instance.img.name), "thumbs", filename)


# Thumbnails (card 776): small JPEG copies used wherever a photo is shown
# small. 600 px on the long side stays sharp in the 400 px photo cards on a
# high-density phone screen, at a few tens of KB instead of several MB.
THUMBNAIL_MAX = 600
THUMBNAIL_QUALITY = 80


# Upload limits for pictures (card 741, agreed with Jim 2026-12-05).
PICTURE_MAX_BYTES = 10 * 1024 * 1024
PICTURE_FORMATS = {"JPEG": "JPEG", "PNG": "PNG", "WEBP": "WebP", "GIF": "GIF"}


def validate_picture_file(f):
    """Reject picture uploads that are too big or not an accepted image format.

    Used on Picture.img (admin) and the upload/replace forms.
    """
    size = getattr(f, "size", None)
    if size is not None and size > PICTURE_MAX_BYTES:
        raise ValidationError(
            f"Photos must be {PICTURE_MAX_BYTES // (1024 * 1024)} MB or smaller "
            f"(this one is {size / (1024 * 1024):.1f} MB).",
            code="picture_too_large",
        )
    # ImageField attaches the opened PIL image to new uploads; stored files
    # already in the database were checked when they were uploaded.
    image = getattr(f, "image", None)
    fmt = getattr(image, "format", None)
    if image is not None and fmt not in PICTURE_FORMATS:
        raise ValidationError(
            f"Only {', '.join(PICTURE_FORMATS.values())} photos are accepted.",
            code="picture_bad_format",
        )


class Picture(models.Model):
    title = models.CharField(max_length=100)
    img = models.ImageField(
        upload_to=user_directory, validators=[validate_picture_file]
    )
    beek = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    # Deleting an apiary, colony or inspection deletes its pictures too
    # (decided on card 740); deletePictureFile then removes the files.
    apiary = models.ForeignKey(Apiary, on_delete=models.CASCADE, null=True, blank=True)
    colony = models.ForeignKey(Colony, on_delete=models.CASCADE, null=True, blank=True)
    inspection = models.ForeignKey(
        Inspection, on_delete=models.CASCADE, null=True, blank=True
    )
    uploadDt = models.DateTimeField(default=timezone.now)
    # Made from img on save (card 776); empty if it couldn't be made.
    thumbnail = models.ImageField(
        upload_to=thumbnail_directory, blank=True, null=True, editable=False
    )

    class Meta:
        # -id breaks ties between pictures uploaded at the same moment.
        ordering = ["-uploadDt", "-id"]
        constraints = [
            # A picture is always linked to at least one apiary/colony/inspection.
            models.CheckConstraint(
                condition=models.Q(apiary__isnull=False)
                | models.Q(colony__isnull=False)
                | models.Q(inspection__isnull=False),
                name="picture_has_target",
            ),
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The stored image name as loaded, to spot a new or replaced image.
        self._imgNameAtLoad = self.img.name if self.img else ""

    def __str__(self):
        return f"Title: {self.title}, uploaded {self.uploadDt}"

    def save(self, *args, **kwargs):
        imgChanged = bool(self.img) and self.img.name != self._imgNameAtLoad
        super().save(*args, **kwargs)  # stores a new image file first
        self._imgNameAtLoad = self.img.name if self.img else ""
        if imgChanged:
            self.makeThumbnail()

    @property
    def thumbnailUrl(self):
        """The thumbnail's URL, or the full image's if there is no thumbnail."""
        if self.thumbnail:
            return self.thumbnail.url
        return self.img.url

    def makeThumbnail(self):
        """(Re)make the thumbnail from img and store it; True if made.

        The thumbnail is upright (EXIF orientation applied), at most
        THUMBNAIL_MAX pixels on its long side, and a JPEG without metadata.
        If the image can't be read the picture keeps no thumbnail, and pages
        fall back to the full image. Saves only the thumbnail column, so it
        is safe to call from save() and from the make_thumbnails command.
        """
        from PIL import Image, ImageOps  # type: ignore

        oldName = self.thumbnail.name if self.thumbnail else ""
        try:
            with self.img.open("rb") as f, Image.open(f) as src:
                im = ImageOps.exif_transpose(src)
                im.thumbnail((THUMBNAIL_MAX, THUMBNAIL_MAX))
                if im.mode in ("RGBA", "LA", "P"):
                    # Transparent areas go white, not black, in a JPEG.
                    im = im.convert("RGBA")
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    bg.paste(im, mask=im.getchannel("A"))
                    im = bg
                else:
                    im = im.convert("RGB")
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=THUMBNAIL_QUALITY)
        except Exception:
            logging.warning(
                f"Could not make a thumbnail for picture {self.pk}", exc_info=True
            )
            if oldName:
                # An old thumbnail would show the replaced image: drop it.
                self.thumbnail = None
                Picture.objects.filter(pk=self.pk).update(thumbnail=None)
                self.thumbnail.storage.delete(oldName)
            return False

        stem = posixpath.splitext(posixpath.basename(self.img.name))[0]
        self.thumbnail.save(f"{stem}.jpg", ContentFile(buf.getvalue()), save=False)
        Picture.objects.filter(pk=self.pk).update(thumbnail=self.thumbnail.name)
        if oldName and oldName != self.thumbnail.name:
            self.thumbnail.storage.delete(oldName)
        return True

    def clean(self):
        """Pictures link at every level, so the links must agree with each other.

        e.g. an inspection photo has inspection, its colony and that colony's
        apiary set. Runs in Django admin and anywhere full_clean() is called.
        """
        super().clean()
        if not (self.apiary_id or self.colony_id or self.inspection_id):
            raise ValidationError(
                "A photo must belong to an apiary, colony or inspection."
            )
        errors = {}
        if self.inspection_id and self.inspection.colony_id != self.colony_id:
            errors["colony"] = "Must be the inspection's colony."
        if self.colony_id and self.colony.apiary_id != self.apiary_id:
            errors["apiary"] = "Must be the colony's apiary."
        if self.apiary_id and self.apiary.beek_id != self.beek_id:
            errors["beek"] = "Must be the apiary's beekeeper."
        if errors:
            raise ValidationError(errors)


@receiver(post_delete, sender=Picture)
def deletePictureFile(sender, instance, **kwargs):
    """Remove a picture's stored file once its row deletion has committed.

    Runs for every delete path: the photo delete view, Django admin, and
    cascades from a deleted apiary/colony/inspection. A missing file is ignored.
    """
    storage = instance.img.storage
    names = [n for n in (instance.img.name, instance.thumbnail.name) if n]
    if not names:
        return

    def _remove():
        for name in names:
            try:
                storage.delete(name)
            except Exception:
                logging.warning(f"Could not delete picture file {name}", exc_info=True)

    transaction.on_commit(_remove)
