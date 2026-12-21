"""Queen tracking (card 18).

Queen tracking is an option each beekeeper turns on in their Queen
preferences. Views use queensEnabled() to decide whether to show queen pages;
templates get the same answer as trackQueens from
context_processors.queen_settings.
"""


def queensEnabled(user):
    """True when this signed-in user has turned queen tracking on."""
    if not getattr(user, "is_authenticated", False):
        return False
    profile = getattr(user, "profile", None)
    return bool(profile and profile.trackQueens)


def queensOffRedirect(request):
    """Send a beekeeper who has queen tracking off to the page that turns
    it on, saying why."""
    from django.contrib import messages
    from django.http import HttpResponseRedirect
    from django.urls import reverse

    messages.info(request, "Queen tracking is off. Turn it on to see your queens.")
    return HttpResponseRedirect(reverse("beedb:queenPrefDetail"))


# --- Queens in colonies (card 916) -------------------------------------------
#
# Every change to which queen heads a colony goes through these, so the
# colony's queenRight flag and the Audit history stay in step. Audit codes:
# 11 introduced, 12 removed or replaced, 13 died or went missing, 14 status
# changed.


def currentQueen(colony):
    """The current queen heading this colony, or None."""
    from .models import Queen

    return (
        Queen.objects.filter(colony=colony, status__in=Queen.CURRENT_STATUSES)
        .order_by("-introducedDt", "-id")
        .first()
    )


def _audit(beek, code, queen, colony, detail, when=None):
    """when: the time it happened, when not now (a back-dated
    introduction), so the queen's history is in the right order."""
    from django.utils import timezone

    from .models import Audit

    Audit.objects.create(
        dt=when or timezone.now(),
        beek=beek,
        transaction_cd=code,
        queen=queen,
        colony=colony,
        apiary=colony.apiary if colony else None,
        detail=detail,
    )


def _statusName(status):
    from .models import Queen

    return dict(Queen.STATUS_CHOICES)[status]


def removeQueen(beek, queen, status, detail="", when=None):
    """Take a queen out of her colony with this status (e.g. dead, replaced,
    caged or banked). The colony is no longer queen-right. when: as for
    _audit."""
    from django.utils import timezone

    col = queen.colony
    queen.status = status
    queen.statusDt = timezone.now()
    queen.colony = None
    queen.save()
    if col:
        col.queenRight = False
        col.save()
    code = 13 if status in ("D", "M") else 12
    where = f" from colony {col.colonyID}" if col else ""
    _audit(
        beek,
        code,
        queen,
        col,
        detail or f"Queen {queen.ref} taken out{where}: {_statusName(status)}",
        when,
    )


def setQueenStatus(beek, queen, status):
    """Change a queen's status, keeping her colony in step: a laying queen
    makes it queen-right, and a queen who is no longer current (dead,
    missing, replaced, superseded, sold) leaves it."""
    from django.utils import timezone

    old = queen.status
    if status == old:
        queen.save()
        return
    col = queen.colony
    if col and status not in queen.CURRENT_STATUSES:
        removeQueen(
            beek,
            queen,
            status,
            f"Queen {queen.ref} in colony {col.colonyID}: "
            f"{_statusName(old)} to {_statusName(status)}",
        )
        return
    queen.status = status
    queen.statusDt = timezone.now()
    queen.save()
    if col:
        col.queenRight = status == "L"
        col.save()
    _audit(
        beek,
        14,
        queen,
        col,
        f"Queen {queen.ref} status changed from {_statusName(old)} to "
        f"{_statusName(status)}",
    )


def introduceQueen(beek, colony, queen, status, when, oldStatus="R"):
    """Put a queen into a colony, going in as status (laying, caged or
    virgin). A current queen already there is taken out with oldStatus.
    The colony is queen-right only when the new queen is laying."""
    from django.db import transaction
    from django.utils import timezone

    with transaction.atomic():
        old = currentQueen(colony)
        if old and old.pk != queen.pk:
            removeQueen(
                beek,
                old,
                oldStatus,
                f"Queen {old.ref} replaced in colony {colony.colonyID} by "
                f"{queen.ref}: {_statusName(oldStatus)}",
                when,
            )
        # A queen moving from another colony leaves it without a queen.
        fromCol = queen.colony if queen.colony_id != colony.id else None
        queen.colony = colony
        queen.introducedDt = when
        if queen.status != status:
            queen.status = status
            queen.statusDt = timezone.now()
        queen.save()
        if fromCol:
            fromCol.queenRight = False
            fromCol.save()
        colony.queenRight = status == "L"
        colony.lastAction = timezone.now()
        colony.save()
        moved = f", moved from colony {fromCol.colonyID}" if fromCol else ""
        _audit(
            beek,
            11,
            queen,
            colony,
            f"Queen {queen.ref} introduced to colony {colony.colonyID}: "
            f"{_statusName(status)}{moved}",
            when,
        )


# Reminders made when a queen is introduced (card 920), by how she goes in:
# status -> (days after introduction, subject, details). A laying queen
# needs none.
REMINDERS = {
    "C": (
        5,
        "Check queen {queen} was released",
        "Queen {queen} went into colony {colony} in a cage on {date}. "
        "Check she is out of the cage, and release her if not.",
    ),
    "V": (
        21,
        "Check colony {colony} for eggs",
        "Queen {queen} went into colony {colony} as a virgin or queen cell on "
        "{date}. Check for eggs to see that she has mated and is laying.",
    ),
}


def reminderDays(status):
    """Days until the check for a queen going in with status, or None."""
    rule = REMINDERS.get(status)
    return rule[0] if rule else None


def addQueenReminder(beek, colony, queen, status, when):
    """Add the Diary reminder for a queen just introduced with status (card
    920). Returns it, or None when this status needs no check or its due
    date has already passed (a back-dated introduction)."""
    import datetime

    from django.utils import timezone

    from .models import Diary

    rule = REMINDERS.get(status)
    if rule is None:
        return None
    days, subject, details = rule
    due = when + datetime.timedelta(days=days)
    if due <= timezone.now():
        return None
    words = {
        "queen": queen.ref,
        "colony": colony.colonyID,
        "date": timezone.localtime(when).strftime("%-d %b %Y"),
    }
    return Diary.objects.create(
        beek=beek,
        apiary=colony.apiary,
        colony=colony,
        dueDt=due,
        subject=subject.format(**words)[:100],
        details=details.format(**words),
    )


def weeklyQueens(beek, today=None):
    """The queens part of a beekeeper's weekly summary email (card 921), or
    None when they have queen tracking off (the email doesn't change).

    notQueenRight: current colonies without a laying queen, each as
    {"colony", "queen"} where queen is any caged or virgin queen in it.
    oldQueens: current queens at or past the beekeeper's replacement age
    (Profile.queenReplaceYears), oldest first, each as {"queen", "age"}.
    """
    from .models import Colony, Queen

    if not queensEnabled(beek):
        return None
    colonies = (
        Colony.objects.filter(apiary__beek=beek, status="C", queenRight=False)
        .select_related("apiary")
        .order_by("apiary__apiaryID", "colonyID")
    )
    notQueenRight = [{"colony": c, "queen": currentQueen(c)} for c in colonies]
    years = beek.profile.queenReplaceYears
    oldQueens = []
    for q in Queen.objects.filter(
        beek=beek, status__in=Queen.CURRENT_STATUSES
    ).select_related("colony"):
        age = q.ageYears(today)
        if age >= years:
            oldQueens.append({"queen": q, "age": age})
    oldQueens.sort(key=lambda d: (-d["age"], d["queen"].ref))
    return {
        "notQueenRight": notQueenRight,
        "oldQueens": oldQueens,
        "replaceYears": years,
    }


# --- Queen history for reports (card 922) ------------------------------------
#
# Which queen headed which colony, and when, is read from the queen Audit
# rows: a reign starts at code 11 (introduced) and ends at code 12 or 13
# (taken out, died, missing), at the queen's next 11 into another colony
# (moved), or at another queen's 11 into the same colony.

QUEEN_AUDIT_CODES = (11, 12, 13, 14)


def _reigns(audits):
    """Reigns from queen Audit rows in time order: a list of
    {"queen", "colony", "start", "end"}, end None while she's still there."""
    reigns, byQueen, byColony = [], {}, {}

    def close(reign, when):
        reign["end"] = when
        byQueen.pop(reign["queen"].pk, None)
        byColony.pop(reign["colony"].pk, None)

    for a in audits:
        if a.queen_id is None:
            continue
        mine = byQueen.get(a.queen_id)
        if a.transaction_cd == 11 and a.colony_id:
            if mine and mine["colony"].pk == a.colony_id:
                continue  # already heading this colony
            if mine:
                close(mine, a.dt)
            there = byColony.get(a.colony_id)
            if there:
                close(there, a.dt)
            reign = {"queen": a.queen, "colony": a.colony, "start": a.dt, "end": None}
            reigns.append(reign)
            byQueen[a.queen_id] = byColony[a.colony_id] = reign
        elif a.transaction_cd in (12, 13) and mine:
            close(mine, a.dt)
    return reigns


def colonyReigns(colony, since=None):
    """The queens that headed this colony, oldest first; with since, only
    those heading it at some time from then on."""
    from .models import Audit

    queenIds = Audit.objects.filter(
        colony=colony, transaction_cd=11, queen__isnull=False
    ).values("queen_id")
    audits = (
        Audit.objects.filter(
            transaction_cd__in=QUEEN_AUDIT_CODES, queen_id__in=queenIds
        )
        .select_related("queen", "colony")
        .order_by("dt", "id")
    )
    out = [r for r in _reigns(audits) if r["colony"].pk == colony.pk]
    if since:
        out = [r for r in out if r["end"] is None or r["end"] >= since]
    return out


def queenReigns(queen):
    """The colonies this queen has headed, oldest first, each with the
    health of the colony while she headed it: "inspections" (how many) and
    "health", the average Inspection.scoredHealth() of those that were
    scored (None when none was)."""
    from .models import Audit

    audits = (
        Audit.objects.filter(transaction_cd__in=QUEEN_AUDIT_CODES, queen=queen)
        .select_related("queen", "colony", "colony__apiary")
        .order_by("dt", "id")
    )
    reigns = _reigns(audits)
    for r in reigns:
        inspections = r["colony"].inspection_set.filter(dt__gte=r["start"])
        if r["end"]:
            inspections = inspections.filter(dt__lt=r["end"])
        scores = [i.scoredHealth() for i in inspections]
        scores = [s for s in scores if s is not None]
        r["inspections"] = len(inspections)
        r["scored"] = len(scores)
        r["health"] = round(sum(scores) / len(scores)) if scores else None
    return reigns


def colonyLeaves(beek, colony, status, why):
    """A colony died, absconded or was sold: take its current queen out with
    this status (dead, missing or sold). Done whether or not the beekeeper
    tracks queens now, so a queen never stays current in a colony that's
    gone. Returns the queen, or None when none was recorded."""
    queen = currentQueen(colony)
    if queen:
        removeQueen(beek, queen, status, f"Queen {queen.ref} {why}")
    return queen


def combineQueens(beek, keepCol, goneCol, keep=None, otherStatus="R"):
    """goneCol is being combined into keepCol (card 918). keep: the queen
    the beekeeper chose to keep when both have one (else keepCol's queen
    stays); the other is taken out with otherStatus. When only goneCol has a
    queen, she moves to keepCol."""
    from django.utils import timezone

    q1, q2 = currentQueen(keepCol), currentQueen(goneCol)
    if not q2:
        return
    if not q1 or (keep is not None and keep.pk == q2.pk):
        introduceQueen(beek, keepCol, q2, q2.status, timezone.now(), otherStatus)
        return
    removeQueen(
        beek,
        q2,
        otherStatus,
        f"Queen {q2.ref} taken out when colony {goneCol.colonyID} was combined "
        f"into {keepCol.colonyID}: {_statusName(otherStatus)}",
    )


def splitQueen(beek, original, newCol, queenTo="original"):
    """A new colony was split from original (card 918). Its queen stays, or
    moves to the new colony when queenTo is "new". The colony left without
    her is not queen-right."""
    from django.utils import timezone

    queen = currentQueen(original)
    if queen and queenTo == "new":
        introduceQueen(beek, newCol, queen, queen.status, timezone.now())
    else:
        newCol.queenRight = False
        newCol.save()
