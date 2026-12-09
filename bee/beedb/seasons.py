"""Hemisphere-aware seasons and the beekeeper's current inspection cycle.

Used by background.py (weekly summary) and the web app (API). Seasons
change at the solstices and equinoxes (about the 21st) and are flipped for
the southern hemisphere; see CLAUDE.md.
"""

from django.utils import timezone  # type: ignore

SEASON_NAMES = {1: "spring", 2: "summer", 3: "autumn", 4: "winter"}


def seasonCheck(latitude, inDt):
    """Returns season based on Date & latitude (north / south hemisphere)
    1 - Spring
    2 - Summer
    3 - Autumn
    4 - Winter
    """
    if inDt.month < 3 or (inDt.month == 3 and inDt.day < 22):  # before March 21
        if latitude > 0:  # Northern hemisphere
            return 4
        else:
            return 2

    if inDt.month < 6 or (inDt.month == 6 and inDt.day < 22):  # before June 21
        if latitude > 0:  # Northern hemisphere
            return 1
        else:
            return 3

    if inDt.month < 9 or (inDt.month == 9 and inDt.day < 22):  # before Sept 21
        if latitude > 0:  # Northern hemisphere
            return 2
        else:
            return 4

    if inDt.month < 12 or (inDt.month == 12 and inDt.day < 22):  # before Dec 21
        if latitude > 0:  # Northern hemisphere
            return 3
        else:
            return 1

    # Any thing left is after Dec 21
    if latitude > 0:  # Northern hemisphere
        return 4
    else:
        return 2


def currentInspectionCycle(beek):
    """
    Checks for first apiary in N or S hemisphere, then reviews profile
    """
    # Prefer a current apiary; a retired one may be somewhere else entirely.
    apList = beek.apiary_set.order_by("status", "apiaryID")
    if len(apList) > 0:
        season = seasonCheck(apList[0].latitude, timezone.now())
    else:
        season = 1  # Make spring the default
    if season == 1:  # Spring
        return beek.profile.inspectPeriodSpring
    elif season == 2:
        return beek.profile.inspectPeriodSummer
    elif season == 3:
        return beek.profile.inspectPeriodAutumn
    else:
        return beek.profile.inspectPeriodWinter
