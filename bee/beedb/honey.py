"""Honey extraction totals for the apiary and colony pages, the apiary and
colony reports and the honey report (card 337)."""

import decimal

from .models import Extraction, ExtractionColony
from .seasons import homeLatitude, honeySeason, honeySeasonFor, recentHoneySeasons

ZERO = decimal.Decimal("0")
NO_TYPE = "Not given"


def _sum(values):
    return sum((v or ZERO for v in values), ZERO)


def _typeKey(honeyType):
    label = (honeyType or "").strip() or NO_TYPE
    return label.casefold(), label


def _bestLabels(honeyTypes):
    """For each type key, the spelling to show: the one used most, and on
    a tie one that starts with a capital letter."""
    counts = {}
    for honeyType in honeyTypes:
        key, label = _typeKey(honeyType)
        counts.setdefault(key, {})
        counts[key][label] = counts[key].get(label, 0) + 1
    return {
        key: max(spellings, key=lambda lbl: (spellings[lbl], lbl[:1].isupper(), lbl))
        for key, spellings in counts.items()
    }


def typeTotals(pairs):
    """Add up (honey type, kg) pairs by type, largest first.

    Types are free text, so "Manuka", "manuka " and "MANUKA" count as one
    (see _bestLabels for the spelling shown). A blank type is "Not given".
    Returns a list of (type, kg).
    """
    pairs = list(pairs)
    labels = _bestLabels(t for t, _ in pairs)
    totals = {}
    for honeyType, kg in pairs:
        key = _typeKey(honeyType)[0]
        totals[key] = totals.get(key, ZERO) + (kg or ZERO)
    return sorted(
        ((labels[k], v) for k, v in totals.items()), key=lambda t: (-t[1], t[0])
    )


def _withLines(extractions):
    return extractions.select_related("apiary").prefetch_related("lines__colony")


def apiaryPeriod(ap, start, end=None):
    """An apiary's extractions from start (a date) up to end, if given.

    Returns extractions (newest first), kg, and byType (see typeTotals).
    """
    qs = ap.extraction_set.filter(dt__gte=start)  # type: ignore
    if end:
        qs = qs.filter(dt__lt=end)
    extractions = list(_withLines(qs))
    return {
        "extractions": extractions,
        "kg": _sum(e.kg() for e in extractions),
        "byType": typeTotals((e.honeyType, e.kg()) for e in extractions),
    }


def colonyPeriod(col, start, end=None):
    """Extractions that included a colony, from start up to end, if given.

    Returns:
    extractions  every extraction the colony was in, newest first
    kg           the colony's own weighed honey
    weighed      how many extractions weighed it separately
    shared       extractions where its honey was mixed with other colonies'
    lines        the colony's ExtractionColony rows, newest first
    """
    lines = ExtractionColony.objects.filter(colony=col, extraction__dt__gte=start)
    if end:
        lines = lines.filter(extraction__dt__lt=end)
    lines = list(
        lines.select_related("extraction", "extraction__apiary")
        .prefetch_related("extraction__lines__colony")
        .order_by("-extraction__dt", "-extraction__id")
    )
    weighed = [line for line in lines if not line.extraction.isMixed()]
    return {
        "extractions": [line.extraction for line in lines],
        "kg": _sum(line.kg for line in weighed),
        "weighed": len(weighed),
        "shared": [line.extraction for line in lines if line.extraction.isMixed()],
        "lines": lines,
    }


def apiarySeason(ap, day=None):
    """This season's extractions from an apiary: honeySeason's dict plus
    apiaryPeriod's."""
    season = honeySeason(ap.latitude, day)
    season.update(apiaryPeriod(ap, season["start"], season["end"]))
    return season


def colonySeason(col, day=None):
    """This season's extractions that included a colony: honeySeason's dict
    (for the colony's apiary) plus colonyPeriod's."""
    season = honeySeason(col.apiary.latitude, day)
    season.update(colonyPeriod(col, season["start"], season["end"]))
    return season


def honeyReport(beek, count=5, day=None):
    """Honey from all of a beekeeper's apiaries over the last count seasons.

    Seasons follow the beekeeper's first apiary (seasons.homeLatitude), so
    every apiary is split at the same date.

    Returns:
    seasons    oldest first, each honeySeason's dict plus kg
    apiaries   rows for apiaries with honey in the period, by name:
               {"apiary", "cells": [{"season", "kg"}...], "kg"}
    types      the same by honey type, largest first: {"label", "cells", "kg"}
    kg         total for the whole period
    """
    latitude = homeLatitude(beek)
    seasons = recentHoneySeasons(latitude, count, day)
    extractions = list(
        _withLines(
            Extraction.objects.filter(
                apiary__beek=beek,
                dt__gte=seasons[0]["start"],
                dt__lt=seasons[-1]["end"],
            )
        )
    )

    def seasonIndex(ex):
        for i, s in enumerate(seasons):
            if s["start"] <= ex.dt < s["end"]:
                return i

    def rows(keyOf):
        table = {}
        for ex in extractions:
            key, label = keyOf(ex)
            row = table.setdefault(key, {"label": label, "kgs": [ZERO] * len(seasons)})
            row["kgs"][seasonIndex(ex)] += ex.kg()
        return table

    apiaryTable = rows(lambda ex: (ex.apiary.id, ex.apiary))
    apiaries = []
    for row in sorted(apiaryTable.values(), key=lambda r: r["label"].apiaryID):
        apiaries.append(
            {
                "apiary": row["label"],
                "cells": [
                    {"season": s, "kg": kg} for s, kg in zip(seasons, row["kgs"])
                ],
                "kg": _sum(row["kgs"]),
            }
        )

    labels = _bestLabels(ex.honeyType for ex in extractions)

    def typeKey(ex):
        key = _typeKey(ex.honeyType)[0]
        return key, labels[key]

    typeTable = rows(typeKey)
    types = [
        {
            "label": row["label"],
            "cells": [{"season": s, "kg": kg} for s, kg in zip(seasons, row["kgs"])],
            "kg": _sum(row["kgs"]),
        }
        for row in typeTable.values()
    ]
    types.sort(key=lambda r: (-r["kg"], r["label"]))

    for i, s in enumerate(seasons):
        s["kg"] = _sum(ex.kg() for ex in extractions if seasonIndex(ex) == i)
    return {
        "seasons": seasons,
        "apiaries": apiaries,
        "types": types,
        "kg": _sum(s["kg"] for s in seasons),
        "latitude": latitude,
    }


def apiaryHoneySeason(ap, year):
    """One apiary's extractions in the season starting in year, split the
    same way as honeyReport (the beekeeper's first apiary)."""
    season = honeySeasonFor(homeLatitude(ap.beek), year)
    season.update(apiaryPeriod(ap, season["start"], season["end"]))
    return season
