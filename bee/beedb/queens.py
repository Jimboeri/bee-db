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


def _audit(beek, code, queen, colony, detail):
    from .models import Audit

    Audit.objects.create(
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


def removeQueen(beek, queen, status, detail=""):
    """Take a queen out of her colony with this status (e.g. dead, replaced,
    caged or banked). The colony is no longer queen-right."""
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
        )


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
