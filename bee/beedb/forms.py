from django import forms  # type: ignore
from django.db import transaction  # type: ignore
from django.db.models import Q  # type: ignore
from django.utils import timezone  # type: ignore
from django.contrib.auth import password_validation  # type: ignore
from django.contrib.auth.forms import PasswordResetForm  # type: ignore
from django.contrib.auth.models import User  # type: ignore
from django.core.exceptions import ValidationError  # type: ignore
from django.contrib.auth.tokens import default_token_generator  # type: ignore
from django.utils.encoding import force_bytes  # type: ignore
from django.utils.http import urlsafe_base64_encode  # type: ignore
from django.template.loader import render_to_string  # type: ignore

from .utils import sizeChoices
from .widgets import NativeDateInput

from . import models
import os
import datetime
import json
import decimal
import logging

# define some re-used choice options
VARROA_CHOICES = [
    (0, "Not recorded"),
    (1, "No varroa seen"),
    (2, "1 - 2 varroa / 300 bees"),
    (3, "3 - 6 varroa / 300 bees"),
    (4, "7 - 15 varroa / 300 bees"),
    (5, "More than 15 varroa / 300 bees"),
]


def bootstrapClass(widget):
    """The Bootstrap 5 class for a form widget (card 940): form-select for a
    drop-down, form-check-input for a tick box, form-control otherwise."""
    if isinstance(widget, forms.CheckboxInput):
        return "form-check-input"
    if isinstance(widget, forms.Select):  # includes SelectMultiple
        return "form-select"
    return "form-control"


class BootstrapFields:
    """Gives every field the Bootstrap 5 class for its widget (card 963), so
    it sits full width on its own line under its label. Put it first in the
    form's bases; a form that adds fields in __init__ calls
    bootstrapFields() again at the end."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.bootstrapFields()

    def bootstrapFields(self):
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", bootstrapClass(field.widget))


class ApiaryAddForm(forms.ModelForm):
    class Meta:
        model = models.Apiary
        fields = [
            "apiaryID",
            "descr",
            "ownerResident",
            "residentPhone",
            "address",
            "latitude",
            "longitude",
            "location",
            "hazards",
        ]
        # Readable labels for the model's field names (card 751).
        labels = {
            "apiaryID": "Apiary name",
            "descr": "Description",
            "residentPhone": "Phone",
        }
        widgets = {
            "descr": forms.Textarea(attrs={"rows": 3}),
            "address": forms.Textarea(attrs={"rows": 3}),
            "location": forms.Textarea(attrs={"rows": 3}),
            "hazards": forms.Textarea(attrs={"rows": 3}),
        }


"""
class ApiaryModForm(forms.Form):
    apiaryID =forms.CharField(max_length=50, label="Apiary name:")
    descr = forms.CharField(widget=forms.Textarea,
                            label="Description", required=False)
    descr.widget.attrs.update(rows=3)
    latitude = forms.DecimalField(label="Latitude")
    longitude = forms.DecimalField(label="Longitude")
    ownerResident = forms.CharField(max_length=200, label="Name of owner / occupier")
    descr.widget.attrs.update(rows=3)
    residentPhone = forms.CharField(max_length=50)
    address = forms.CharField(widget=forms.Textarea)
    address.widget.attrs.update(rows=3)
    location = forms.CharField(widget=forms.Textarea, label="Where the hives are located"
    )
    location.widget.attrs.update(rows=3)
    hazards = forms.CharField(widget=forms.Textarea)
    hazards.widget.attrs.update(rows=3)
"""


class PhotoForm(forms.ModelForm):
    class Meta:
        model = models.Picture
        fields = ["title", "img"]


class PhotoForm2(forms.Form):
    title = forms.CharField(max_length=100)
    img = forms.ImageField(
        label="Photo",
        validators=[models.validate_picture_file],
        help_text="JPEG, PNG, WebP or GIF, up to 10 MB.",
    )


class MultipleImageInput(forms.ClearableFileInput):
    """A file input that lets the user pick several images at once.

    accept="image/*" makes a phone offer the camera as well as the photo
    library. (capture= is left off: it forces the camera and stops the
    beekeeper choosing several photos already taken.)
    """

    allow_multiple_selected = True

    def __init__(self, attrs=None):
        super().__init__({"accept": "image/*", **(attrs or {})})


class MultipleImageField(forms.ImageField):
    """An ImageField that takes one or more files and returns a list.

    Each file gets the normal image checks and validate_picture_file; any
    errors name the file they belong to.
    """

    widget = MultipleImageInput

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        files = [f for f in files if f]
        if not files:
            return super().clean(None, initial)  # "This field is required."
        if len(files) > INSPECTION_PHOTOS_MAX:
            raise ValidationError(
                f"Add up to {INSPECTION_PHOTOS_MAX} photos at a time.",
                code="too_many_photos",
            )
        cleaned, errors = [], []
        for f in files:
            try:
                cleaned.append(super().clean(f, initial))
            except ValidationError as e:
                errors += [f"{f.name}: {m}" for m in e.messages]
        if errors:
            raise ValidationError(errors)
        return cleaned


# Photos one inspection upload may carry (card 774).
INSPECTION_PHOTOS_MAX = 10


class InspectionPhotosForm(BootstrapFields, forms.Form):
    """Add one or more photos to an inspection (card 774)."""

    title = forms.CharField(
        max_length=100,
        required=False,
        help_text="Optional. Left blank, photos are named after the colony and date.",
    )
    img = MultipleImageField(
        label="Photos",
        validators=[models.validate_picture_file],
        help_text=f"Take a photo or choose up to {INSPECTION_PHOTOS_MAX}. "
        "JPEG, PNG, WebP or GIF, up to 10 MB each.",
    )


class PhotoEditForm(forms.Form):
    """Edit a picture's title and optionally replace its file."""

    title = forms.CharField(max_length=100)
    img = forms.ImageField(
        required=False,
        label="Replace image",
        help_text="Leave empty to keep the current image. JPEG, PNG, WebP or GIF, up to 10 MB.",
        widget=forms.FileInput,
        validators=[models.validate_picture_file],
    )


class ColonyModelForm(forms.ModelForm):
    class Meta:
        model = models.Colony
        fields = [
            "colonyID",
            "descr",
            "size",
        ]
        labels = {"colonyID": "Colony name", "descr": "Description"}
        widgets = {
            "descr": forms.Textarea(attrs={"rows": 3}),
        }


class ColonyDeadForm(forms.ModelForm):
    # Only these two: selling and combining have their own pages (card 752).
    # (The old Meta widget attrs={"choices": ...} only set an HTML attribute,
    # so every colony status was offered and accepted.)
    status = forms.ChoiceField(
        choices=[("D", "Dead"), ("A", "Absconded")],
        initial="D",
        label="What happened",
    )

    class Meta:
        model = models.Colony
        fields = [
            "status",
            "notes",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # A current colony starts on "Dead", not its own (unoffered) status.
        if self.initial.get("status") not in ("D", "A"):
            self.initial["status"] = "D"


class ColonySwarmedForm(forms.Form):
    """A colony has swarmed (card 513): the date, any notes and, for a
    beekeeper who tracks queens, what happened to the colony's queen.
    queen: the colony's current queen to ask about, or None to not ask."""

    dt = forms.DateField(
        initial=timezone.localdate, label="Date it swarmed", widget=NativeDateInput()
    )
    queenFate = forms.ChoiceField(
        choices=[
            ("left", "She left with the swarm (recorded as missing)"),
            ("stayed", "She stayed in the colony"),
            ("unknown", "Don't know yet"),
        ],
        initial="left",
        widget=forms.RadioSelect,
    )
    notes = forms.CharField(widget=forms.Textarea, required=False)
    notes.widget.attrs.update(rows=3)

    def __init__(self, *args, queen=None, **kwargs):
        super().__init__(*args, **kwargs)
        if queen is None:
            del self.fields["queenFate"]
        else:
            self.fields["queenFate"].label = f"Queen {queen}"

    def clean_dt(self):
        dt = self.cleaned_data["dt"]
        if dt > timezone.localdate():
            raise ValidationError("The date can't be in the future.")
        return dt


def colonySizeField(initial):
    """The colony's size, with the same choices as editing a colony (card 752).

    The add, swarm, purchase and split forms used to ask for a bare number
    on a different scale (1-4, frames of bees) from the colony's own size.
    """
    return forms.TypedChoiceField(
        choices=models.Colony.SIZE_CHOICES,
        coerce=int,
        initial=initial,
        label="Size",
        help_text="How big the colony is; you can change it later.",
    )


class ColonyAddForm(forms.Form):
    colonyName = forms.CharField(max_length=50, label="Colony name:")
    descr = forms.CharField(widget=forms.Textarea, label="Description", required=False)
    descr.widget.attrs.update(rows=3)
    size = colonySizeField(initial=3)
    notes = forms.CharField(widget=forms.Textarea, required=False)
    notes.widget.attrs.update(rows=3)


class InspectionForm(forms.ModelForm):
    class Meta:
        model = models.Inspection
        fields = [
            "dt",
            "numbers",
            "eggs",
            "varroa",
            "weight",
            "disease",
            "temper",
            "broodFrames",
            "queen_seen",
            "queenCells",
            "markedQueenSeen",
            "notes",
        ]
        widgets = {
            "notes": forms.Textarea(
                attrs={"rows": 3, "cols": 20, "style": "width: 100%; max-width: 30em"}
            ),
            "dt": NativeDateInput(),
        }

    QUEEN_FIELDS = ("queenCells", "markedQueenSeen")

    def __init__(self, *args, inColony, trackQueens=False, **kwargs):
        """trackQueens: the beekeeper has queen tracking on. When off, the
        queen fields are left out, so saving keeps what they hold."""
        try:
            self.colony = inColony
            super(InspectionForm, self).__init__(*args, **kwargs)
            # logging.info(f"colony is {self.colony.colonyID}")
            # self.fields['numbers'].choices=sizeChoices(self.colony.size, "Number")
            self.fields["numbers"] = forms.ChoiceField(
                choices=sizeChoices(self.colony.size, "Number"),
                help_text="How many bees in the hive (seams of bees)?",
            )
            self.fields["weight"] = forms.ChoiceField(
                choices=sizeChoices(self.colony.size, "Weight"),
                help_text="How heavy is the hive?",
            )

        except Exception as e:
            logging.debug(f"Initialisation error is {e}")
        if not trackQueens:
            for name in self.QUEEN_FIELDS:
                self.fields.pop(name, None)


class TransferForm(forms.ModelForm):
    class Meta:
        model = models.Transfer
        fields = [
            "dt",
            "beek_name",
            "beek_registration",
            "beek_email",
            "beek_phone",
            "beek_address",
            "notes",
            "cost",
        ]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
            "beek_address": forms.Textarea(attrs={"rows": 3}),
            "dt": NativeDateInput(),
        }
        labels = {
            "dt": "Date",
            "beek_name": "New owner's name",
            "beek_registration": "New owner's registration",
            "beek_email": "New owner's email",
            "beek_phone": "New owner's phone",
            "beek_address": "New owner's address",
            "cost": "Price",
        }


class SwarmForm(forms.Form):
    colonyName = forms.CharField(max_length=50, label="Colony name:")
    descr = forms.CharField(widget=forms.Textarea, label="Description", required=False)
    descr.widget.attrs.update(rows=3)
    location = forms.CharField(max_length=200, label="Where it was caught")
    dt = forms.DateField(
        initial=timezone.localdate, label="Date caught", widget=NativeDateInput()
    )
    size = colonySizeField(initial=2)
    notes = forms.CharField(widget=forms.Textarea, required=False)
    notes.widget.attrs.update(rows=3)


class PurchaseForm(forms.Form):
    colonyName = forms.CharField(max_length=50, label="Colony name:")
    descr = forms.CharField(widget=forms.Textarea, label="Description", required=False)
    descr.widget.attrs.update(rows=3)
    beekName = forms.CharField(max_length=100, label="Seller's name")
    beekReg = forms.CharField(max_length=100, label="Seller's registration")
    beekEmail = forms.EmailField(max_length=100, label="Seller's email")
    beekPhone = forms.CharField(max_length=100, label="Seller's phone number")
    beekAddress = forms.CharField(widget=forms.Textarea, label="Seller's address")
    beekAddress.widget.attrs.update(rows=3)
    dt = forms.DateField(
        initial=timezone.localdate, label="Date", widget=NativeDateInput()
    )
    size = colonySizeField(initial=3)
    notes = forms.CharField(widget=forms.Textarea, required=False)
    notes.widget.attrs.update(rows=3)
    cost = forms.DecimalField(
        label="Cost of hive", max_digits=8, decimal_places=2, initial=0
    )


def tickBox():
    """A tick box styled for a <div class="form-check"> in the template."""
    return forms.CheckboxInput(attrs={"class": "form-check-input"})


class DiaryModelForm(BootstrapFields, forms.ModelForm):
    class Meta:
        model = models.Diary
        fields = ["subject", "details", "dueDt", "completed"]
        labels = {
            "subject": "Subject",
            "details": "Description",
            "dueDt": "Due",
            "completed": "Completed",
        }
        widgets = {
            "details": forms.Textarea(attrs={"rows": 3}),
            "dueDt": NativeDateInput(),
            "completed": tickBox(),
        }


class DiaryForm(BootstrapFields, forms.Form):
    subject = forms.CharField(max_length=100, label="Subject", required=False)
    details = forms.CharField(
        widget=forms.Textarea, label="Description", required=False
    )
    details.widget.attrs.update(rows=3)
    dueDt = forms.DateField(
        # A callable, so it is a week from today, not from when the server
        # started (card 755).
        initial=lambda: timezone.localdate() + datetime.timedelta(weeks=1),
        label="Due:",
        widget=NativeDateInput(),
    )

    def clean(self):
        cleaned_data = super().clean()
        subject = cleaned_data.get("subject")
        details = cleaned_data.get("details")

        if details and not subject:
            self.add_error("subject", "Need to have a subject for the reminder")


class MessagePasswordResetForm(PasswordResetForm):
    """ "Forgot password": queue the reset email as a Message (card 759).

    Django's own form sends the email from the web container, which has no
    SMTP settings, and only logs the failure. Like every other email, it
    now goes through the Message table and background.py sends it.
    """

    def send_mail(
        self,
        subject_template_name,
        email_template_name,
        context,
        from_email,
        to_email,
        html_email_template_name=None,
    ):
        subject = "".join(render_to_string(subject_template_name, context).split("\n"))
        body = render_to_string(email_template_name, context)
        html = body
        if html_email_template_name:
            html = render_to_string(html_email_template_name, context)
        # background.py sends to the user's address (context["user"].email,
        # which is to_email) and uses the HTML part.
        models.Message.objects.create(
            beek=context["user"], subject=subject.strip(), body=body, html=html
        )


class CustomUserCreationForm(forms.Form):
    # username = forms.CharField(label="Enter Username", min_length=4, max_length=150)
    email = forms.EmailField(label="Enter email")
    password1 = forms.CharField(label="Enter password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput)

    # def clean_username(self):
    #    username = self.cleaned_data["username"].lower()
    #    r = User.objects.filter(username=username)
    #    if r.count():
    #        raise ValidationError("Username already exists")
    #    return username

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        r = User.objects.filter(username=email)
        if r.count():
            raise ValidationError("Email already exists")
        return email

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            raise ValidationError("Password don't match")

        # The same rules as changing or resetting a password (card 759).
        if password2:
            email = self.cleaned_data.get("email", "")
            password_validation.validate_password(
                password2, User(username=email, email=email)
            )
        return password2

    def save(self, request):
        eWeb_Base_URL = os.getenv("BEEDB_WEB_BASE_URL", "http://beedb.west.net.nz")
        user = User.objects.create_user(
            # self.cleaned_data["username"],
            self.cleaned_data["email"],
            self.cleaned_data["email"],
            self.cleaned_data["password1"],
        )
        user.is_active = False
        user.save()

        context = {
            "request": request,
            "protocol": request.scheme,
            "username": self.cleaned_data.get("email"),
            "domain": request.get_host(),
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": default_token_generator.make_token(user),
            "email": user.email,
            "base_url": eWeb_Base_URL,
        }

        subject = render_to_string("accounts/email/activation_subject.txt", context)
        email = render_to_string("accounts/email/activation_email.txt", context)
        html_msg = render_to_string("accounts/email/activation_email.html", context)

        msg = models.Message(beek=user, subject=subject, body=email, html=html_msg)
        msg.save()

        return user


class ProfileForm(forms.Form):
    firstName = forms.CharField(max_length=50, label="First name:")
    surName = forms.CharField(max_length=100, label="Surname:")
    phoneNumber = forms.CharField(max_length=50, label="Mobile phone number:")
    bkRegistration = forms.CharField(max_length=10, label="Registration number:")
    address = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 4}), label="Physical address:"
    )
    email = forms.EmailField(
        label="Email address",
        help_text="You also sign in with this. A new address only replaces the "
        "old one once you click the link we email to it.",
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_email(self):
        """A new address can't be another account's email or sign-in name
        (card 778)."""
        email = self.cleaned_data["email"].strip()
        others = User.objects.all()
        if self.user is not None:
            others = others.exclude(pk=self.user.pk)
        if others.filter(Q(username__iexact=email) | Q(email__iexact=email)).exists():
            raise ValidationError("That email address is used by another account.")
        return email


class InspectPreferenceModelForm(forms.ModelForm):
    class Meta:
        model = models.Profile
        fields = [
            "inspectPeriodSummer",
            "inspectPeriodAutumn",
            "inspectPeriodWinter",
            "inspectPeriodSpring",
            # "inspectHealthIndex",
            # "inspectManualIndex",
            # "inspectDiaryAdd",
        ]
        widgets = {
            f: forms.NumberInput(attrs={"class": "form-control"})
            for f in (
                "inspectPeriodSummer",
                "inspectPeriodAutumn",
                "inspectPeriodWinter",
                "inspectPeriodSpring",
            )
        }


class CommsPreferenceModelForm(forms.ModelForm):
    class Meta:
        model = models.Profile
        fields = [
            "commsWeeklySummary",
            # "commsInspectionReminder",
        ]
        labels = {"commsWeeklySummary": "Send me the weekly summary email"}
        widgets = {
            "commsWeeklySummary": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            )
        }


class QueenPreferenceModelForm(forms.ModelForm):
    """Queen preferences (card 18): turn queen tracking on or off."""

    class Meta:
        model = models.Profile
        fields = ["trackQueens", "queenReplaceYears"]
        labels = {"trackQueens": "Track my queens"}
        help_texts = {
            "queenReplaceYears": "Queens older than this are listed in your "
            "weekly summary email, so you can plan to replace them.",
        }
        widgets = {
            "trackQueens": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "queenReplaceYears": forms.NumberInput(
                attrs={"class": "form-control", "min": 1, "max": 10}
            ),
        }


QUEEN_NAME_HELP = (
    "No name? Leave it empty, or press Tab to use the one shown, "
    "e.g. #2026-1 for your first 2026 queen without a name."
)


def _queenNameField(form, beek, year=None):
    """Card 925: the name box proposes a default name ("#<year>-<n>") that
    Tab accepts. The page's script works out the proposal for the year in
    the year box from data-next: {year: next number}."""
    field = form.fields["ref"]
    field.required = False
    field.help_text = QUEEN_NAME_HELP
    nums = models.Queen.nextDefaultNumbers(beek)
    year = year or timezone.localdate().year
    field.widget.attrs["data-next"] = json.dumps(nums)
    field.widget.attrs["placeholder"] = f"#{year}-{nums.get(year, 1)}"
    field.widget.attrs["autocomplete"] = "off"


class QueenForm(forms.ModelForm):
    """Add or change a queen (card 915). The colony she heads and when she
    went in are set by introducing her to a colony, not here.

    beek: the queen's owner; mother is chosen from their other queens."""

    class Meta:
        model = models.Queen
        fields = [
            "ref",
            "year",
            "emergedDt",
            "markColour",
            "clipped",
            "source",
            "supplier",
            "line",
            "mother",
            "status",
            "notes",
        ]
        widgets = {
            "emergedDt": NativeDateInput(),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, beek, **kwargs):
        super().__init__(*args, **kwargs)
        mothers = models.Queen.objects.filter(beek=beek)
        if self.instance.pk:
            mothers = mothers.exclude(pk=self.instance.pk)
        self.fields["mother"].queryset = mothers
        self.fields["mother"].required = False
        self.beek = beek
        _queenNameField(self, beek, self.instance.year if self.instance.pk else None)
        self.fields["year"].required = False
        self.fields[
            "year"
        ].help_text = "Filled in from the date she emerged, if you give one."
        if not self.instance.pk and not self.is_bound:
            year = timezone.localdate().year
            self.initial.setdefault("year", year)
            self.initial.setdefault("markColour", models.markColourForYear(year))
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", bootstrapClass(field.widget))

    def clean(self):
        data = super().clean()
        emerged = data.get("emergedDt")
        if emerged:
            # The date settles the year: a queen from last season is
            # entered with this year still in the year box.
            if emerged > timezone.localdate():
                self.add_error("emergedDt", "This date is in the future.")
            else:
                data["year"] = emerged.year
                self.errors.pop("year", None)
        elif data.get("year") is None and "year" not in self.errors:
            self.add_error("year", "Enter the year she emerged, or the date.")
        if not data.get("ref") and data.get("year"):
            data["ref"] = models.Queen.defaultRef(self.beek, data["year"])
            self.errors.pop("ref", None)
        return data


class QueenIntroduceForm(forms.Form):
    """Introduce a queen to a colony, or replace its queen (card 916).

    Pick one of the beekeeper's queens who isn't in a colony, or enter a
    new one. current: the colony's queen now, or None; when there is one
    the form asks what happened to her."""

    ARRIVAL_CHOICES = [
        ("L", "Mated and laying"),
        ("C", "In a cage, to be released"),
        ("V", "Virgin queen or queen cell"),
    ]
    OLD_CHOICES = [
        ("R", "Replaced (taken out)"),
        ("D", "Dead"),
        ("C", "Caged or banked"),
    ]

    existing = forms.ModelChoiceField(
        queryset=models.Queen.objects.none(),
        required=False,
        empty_label="A new queen (enter her below)",
        label="Queen",
    )
    ref = forms.CharField(label="Name or tag", max_length=50, required=False)
    year = forms.IntegerField(
        label="Year she emerged", min_value=1990, max_value=2100, required=False
    )
    markColour = forms.ChoiceField(
        label="Marking colour", choices=models.Queen.MARK_CHOICES, required=False
    )
    source = forms.ChoiceField(
        choices=models.Queen.SOURCE_CHOICES, initial="U", required=False
    )
    arrival = forms.ChoiceField(
        label="She's going in", choices=ARRIVAL_CHOICES, initial="L"
    )
    introducedDt = forms.DateField(
        label="Date introduced",
        initial=timezone.localdate,  # NZ date, not the server's UTC one
        widget=NativeDateInput(),
    )
    oldStatus = forms.ChoiceField(
        label="What happened to the queen there now", choices=OLD_CHOICES, initial="R"
    )
    addReminder = forms.BooleanField(
        label="Add a reminder",
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
        help_text="For a caged queen, to check she was released; for a virgin "
        "or queen cell, to check for eggs.",
    )

    def __init__(self, *args, beek, current=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.beek = beek
        self.current = current
        self.fields["existing"].queryset = models.Queen.objects.filter(
            beek=beek,
            colony__isnull=True,
            status__in=models.Queen.CURRENT_STATUSES,
        )
        if current is None:
            del self.fields["oldStatus"]
        _queenNameField(self, beek)
        year = timezone.localdate().year
        self.initial.setdefault("year", year)
        self.initial.setdefault("markColour", models.markColourForYear(year))
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", bootstrapClass(field.widget))

    def clean_introducedDt(self):
        dt = self.cleaned_data["introducedDt"]
        if dt > timezone.localdate():
            raise forms.ValidationError("This date is in the future.")
        return dt

    def clean(self):
        data = super().clean()
        if not data.get("existing"):
            if data.get("year") is None and "year" not in self.errors:
                self.add_error("year", "Enter the year she emerged.")
            elif not data.get("ref") and data.get("year"):
                data["ref"] = models.Queen.defaultRef(self.beek, data["year"])
        return data

    def queen(self):
        """The queen to introduce: the one picked, or a new unsaved one."""
        data = self.cleaned_data
        if data.get("existing"):
            return data["existing"]
        return models.Queen(
            beek=self.beek,
            ref=data["ref"],
            year=data["year"],
            markColour=data.get("markColour") or "",
            source=data.get("source") or "U",
        )

    def introducedAt(self):
        """The date introduced as a time: now for today, else midday."""
        day = self.cleaned_data["introducedDt"]
        if day == timezone.localdate():
            return timezone.now()
        return timezone.make_aware(datetime.datetime.combine(day, datetime.time(12)))


class QueenSplitForm(forms.Form):
    """The queen when splitting a colony (card 918), for a beekeeper who
    tracks queens. hasQueen: the colony has a current queen, so ask which
    colony keeps her."""

    queenTo = forms.ChoiceField(
        label="Which colony keeps the queen",
        choices=[("original", "The original colony"), ("new", "The new colony")],
        initial="original",
        widget=forms.RadioSelect,
    )
    queenless = forms.ChoiceField(
        label="The colony without a queen",
        choices=[
            ("raise", "Raises its own queen (walk-away split)"),
            ("give", "Gets a queen or queen cell now"),
        ],
        initial="raise",
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, hasQueen, **kwargs):
        super().__init__(*args, prefix="q", **kwargs)
        if not hasQueen:
            del self.fields["queenTo"]
            self.fields["queenless"].label = "The new colony"


class UserFeedbackModelForm(forms.ModelForm):
    class Meta:
        model = models.Feedback
        fields = [
            "feedbackType",
            "subject",
            "detail",
        ]
        labels = {"feedbackType": "Type", "detail": "Details"}


class AdminFeedbackModelForm(forms.ModelForm):
    class Meta:
        model = models.Feedback
        fields = [
            "status",
            "devComment",
        ]


class NewTreatmentForm(BootstrapFields, forms.ModelForm):
    class Meta:
        model = models.Treatment
        fields = [
            "treatmentType",
            "insertDt",
            "removeDt",
            "preVarroa",
            "trNotes",
            "completed",
        ]
        widgets = {
            # this adds an 'onchange' attribute to the field. Every time the field changes
            # the form is submitted. This allows the remove Dt to be initialised
            # treatmentType.widget.attrs.update(onchange="this.form.submit()")
            "treatmentType": forms.Select(
                attrs={"onchange": "TreatRemoveDt('id_insertDt')"}
            ),
            # Insert dt also uses the javascript function
            "insertDt": NativeDateInput(
                attrs={
                    "onchange": "TreatRemoveDt('id_insertDt')",
                }
            ),
            "removeDt": NativeDateInput(),
            "trNotes": forms.Textarea(attrs={"rows": 3}),
            "completed": tickBox(),
        }


class ModTreatmentForm(BootstrapFields, forms.ModelForm):
    class Meta:
        model = models.Treatment
        fields = [
            "treatmentType",
            "insertDt",
            "removeDt",
            "preVarroa",
            "postVarroa",
            "trNotes",
            "completed",
        ]
        widgets = {
            # this adds an 'onchange' attribute to the field. Every time the field changes
            # the form is submitted. This allows the remove Dt to be initialised
            "treatmentType": forms.Select(
                attrs={"onchange": "TreatRemoveDt('id_insertDt')"}
            ),
            "insertDt": NativeDateInput(
                attrs={
                    "onchange": "TreatRemoveDt('id_insertDt')",
                }
            ),
            "removeDt": NativeDateInput(),
            "trNotes": forms.Textarea(attrs={"rows": 3}),
            "completed": tickBox(),
        }


class RemoveTreatmentForm(BootstrapFields, forms.ModelForm):
    class Meta:
        model = models.Treatment
        fields = ["removeDt", "postVarroa", "trNotes", "completed"]
        widgets = {
            "removeDt": NativeDateInput(),
            "trNotes": forms.Textarea(attrs={"rows": 3}),
            "completed": tickBox(),
        }


REPORT_DURATIONS = [
    (1, "1 month"),
    (2, "6 months"),
    (3, "1 year"),
    (4, "5 years"),
    (5, "All information"),
]


def reportDurationField():
    """The time-frame drop-down on the report choosers (card 957)."""
    return forms.ChoiceField(
        choices=REPORT_DURATIONS,
        initial=3,
        label="Time frame",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class ColonyReportForm(forms.Form):
    duration = reportDurationField()
    colID = forms.IntegerField(widget=forms.HiddenInput(), required=False)


class ApiaryReportForm(forms.Form):
    duration = reportDurationField()
    apID = forms.IntegerField(widget=forms.HiddenInput(), required=False)


class ExtractionForm(BootstrapFields, forms.ModelForm):
    """Record or change a honey extraction (card 337).

    colonies: the colonies to offer, each with a tick box and a kg box.
    single: True when recording from a colony's page. The one colony is
    always in and is always weighed separately, so only its kg is asked for.

    Either a total for mixed honey or a kg for every ticked colony, never
    both. After is_valid(), chosen holds (colony, kg or None) pairs.
    """

    totalKg = forms.DecimalField(
        label="Total honey (kg)",
        max_digits=7,
        decimal_places=1,
        min_value=decimal.Decimal("0.1"),
        required=False,
    )
    perColony = forms.BooleanField(
        label="Weigh each colony separately", required=False, widget=tickBox()
    )

    class Meta:
        model = models.Extraction
        fields = ["dt", "honeyType", "totalKg", "notes"]
        widgets = {
            "dt": NativeDateInput(),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, colonies, single=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.colonies = list(colonies)
        self.single = single
        self.chosen = []
        lines = {}
        if self.instance.pk:
            lines = {line.colony_id: line for line in self.instance.lines.all()}
            self.fields["perColony"].initial = not self.instance.isMixed()
        else:
            self.fields["perColony"].initial = single
        self.colonyRows = []
        for col in self.colonies:
            tick = f"col_{col.id}"
            kg = f"kg_{col.id}"
            self.fields[tick] = forms.BooleanField(
                label=col.colonyID,
                required=False,
                widget=tickBox(),
                initial=(col.id in lines) if lines else True,
            )
            self.fields[kg] = forms.DecimalField(
                label="Honey (kg)" if single else f"{col.colonyID} (kg)",
                max_digits=7,
                decimal_places=1,
                min_value=decimal.Decimal("0.1"),
                required=False,
                initial=lines[col.id].kg if col.id in lines else None,
            )
            self.colonyRows.append({"colony": col, "tick": self[tick], "kg": self[kg]})
        self.bootstrapFields()

    def clean(self):
        data = super().clean()
        perColony = self.single or data.get("perColony")
        ticked = [c for c in self.colonies if self.single or data.get(f"col_{c.id}")]
        if not ticked:
            raise forms.ValidationError("Tick at least one colony.")
        if perColony:
            for col in ticked:
                if data.get(f"kg_{col.id}") is None and not self.errors.get(
                    f"kg_{col.id}"
                ):
                    self.add_error(f"kg_{col.id}", "Enter the honey from this colony.")
            data["totalKg"] = None
            self.chosen = [(c, data.get(f"kg_{c.id}")) for c in ticked]
        else:
            if data.get("totalKg") is None and not self.errors.get("totalKg"):
                self.add_error(
                    "totalKg",
                    "Enter the total honey, or choose to weigh each colony separately.",
                )
            self.chosen = [(c, None) for c in ticked]
        return data

    def save(self, commit=True):
        """Saves the extraction and its colonies. The view sets apiary."""
        with transaction.atomic():
            ex = super().save(commit=True)
            keep = [c.id for c, _ in self.chosen]
            ex.lines.exclude(colony_id__in=keep).delete()  # type: ignore
            for col, kg in self.chosen:
                models.ExtractionColony.objects.update_or_create(
                    extraction=ex, colony=col, defaults={"kg": kg}
                )
        return ex
