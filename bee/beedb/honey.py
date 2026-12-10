"""Honey extraction totals for the apiary and colony pages (card 337)."""

import decimal

from .models import ExtractionColony
from .seasons import honeySeason


def apiarySeason(ap, day=None):
    """This season's extractions from an apiary and their total kg.

    Returns honeySeason's dict plus extractions (newest first) and kg.
    """
    season = honeySeason(ap.latitude, day)
    extractions = list(
        ap.extraction_set.filter(  # type: ignore
            dt__gte=season["start"], dt__lt=season["end"]
        ).prefetch_related("lines__colony")
    )
    season["extractions"] = extractions
    season["kg"] = sum((e.kg() for e in extractions), decimal.Decimal("0"))
    return season


def colonySeason(col, day=None):
    """This season's extractions that included a colony.

    Returns honeySeason's dict (for the colony's apiary) plus:
    extractions  every extraction the colony was in, newest first
    kg           the colony's own weighed honey
    weighed      how many extractions weighed it separately
    shared       extractions where its honey was mixed with other colonies'
    """
    season = honeySeason(col.apiary.latitude, day)
    lines = (
        ExtractionColony.objects.filter(
            colony=col,
            extraction__dt__gte=season["start"],
            extraction__dt__lt=season["end"],
        )
        .select_related("extraction")
        .order_by("-extraction__dt", "-extraction__id")
    )
    season["extractions"] = [line.extraction for line in lines]
    weighed = [line for line in lines if not line.extraction.isMixed()]
    season["kg"] = sum((line.kg or 0 for line in weighed), decimal.Decimal("0"))
    season["weighed"] = len(weighed)
    season["shared"] = [line.extraction for line in lines if line.extraction.isMixed()]
    return season
