"""Hemisphere-aware seasons and the beekeeper's current inspection cycle.

Used by background.py (weekly summary) and the web app (API). Seasons
change at the solstices and equinoxes (about the 21st) and are flipped for
the southern hemisphere; see CLAUDE.md.
"""

import datetime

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


def homeLatitude(beek):
    """Latitude of the beekeeper's first apiary, or None if they have none.

    Prefers a current apiary; a retired one may be somewhere else entirely.
    """
    ap = beek.apiary_set.order_by("status", "apiaryID").first()
    return ap.latitude if ap else None


def currentInspectionCycle(beek):
    """
    Checks for first apiary in N or S hemisphere, then reviews profile
    """
    latitude = homeLatitude(beek)
    if latitude is not None:
        season = seasonCheck(latitude, timezone.now())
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


def honeySeason(latitude, day=None):
    """The honey season that contains a date, for an apiary at latitude.

    A season runs from spring to autumn, so in the southern hemisphere it
    crosses New Year: it starts on 1 July and is labelled like "2025/26".
    In the northern hemisphere it is the calendar year, labelled "2026".
    Latitude 0 counts as southern, as in seasonCheck.

    Returns a dict: year (the year it starts), start (first day), last
    (last day), end (first day of the next season), and label.
    """
    day = day or timezone.localdate()
    if _south(latitude):
        year = day.year if day.month >= 7 else day.year - 1
        start = datetime.date(year, 7, 1)
        end = datetime.date(year + 1, 7, 1)
        label = f"{year}/{str(year + 1)[-2:]}"
    else:
        year = day.year
        start = datetime.date(year, 1, 1)
        end = datetime.date(year + 1, 1, 1)
        label = str(year)
    return {
        "year": year,
        "start": start,
        "last": end - datetime.timedelta(days=1),
        "end": end,
        "label": label,
    }


def _south(latitude):
    return latitude is None or latitude <= 0


def honeySeasonFor(latitude, year):
    """The honey season that starts in year (see honeySeason)."""
    return honeySeason(latitude, datetime.date(year, 7 if _south(latitude) else 1, 1))


def recentHoneySeasons(latitude, count=5, day=None):
    """The current honey season and the ones before it, oldest first."""
    year = honeySeason(latitude, day)["year"]
    return [honeySeasonFor(latitude, y) for y in range(year - count + 1, year + 1)]
