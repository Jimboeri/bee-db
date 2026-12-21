import datetime

from django.urls import reverse
from django.utils import timezone
from rest_framework import serializers

from . import honey, seasons
from .models import APIARY_STATUS_CHOICES, STATUS_CHOICES, Colony, TreatmentType


class TreatmentTypeView(serializers.ModelSerializer):
    class Meta:
        model = TreatmentType
        fields = ["id", "name", "organic", "description"]


class TreatmentTypeDetail(serializers.ModelSerializer):
    class Meta:
        model = TreatmentType
        fields = [
            "id",
            "name",
            "manufacturer",
            "organic",
            "requireRemoval",
            "daysInHive",
            "url",
            "description",
            "instructions",
        ]


# ----------------------------------------------------------------------
# Card 141: read-only API for a beekeeper's own apiaries and colonies.
# Plain functions building dicts (DRF renders them as JSON). Verbose on
# purpose: codes come with their display text, dates are ISO 8601, and
# every object carries links to its web page and API address.
# ----------------------------------------------------------------------


def _iso(dt):
    """ISO 8601 in local time (settings.TIME_ZONE), with the UTC offset."""
    return timezone.localtime(dt).isoformat() if dt else None


def _link(request, name, *args):
    return request.build_absolute_uri(reverse(f"beedb:{name}", args=args))


def _text(choices, code):
    return dict(choices).get(code)


def _health(ins):
    """Health score 0-100 to one decimal (Inspection.healthScore), or None
    when nothing scored was recorded (see Inspection.scoredHealth)."""
    if ins.scoredHealth() is None:
        return None
    return round(ins.healthScore(), 1)


def pictureData(request, pic):
    return {
        "id": pic.id,
        "title": pic.title,
        "uploaded": _iso(pic.uploadDt),
        "imageUrl": request.build_absolute_uri(pic.img.url) if pic.img else None,
        "thumbnailUrl": request.build_absolute_uri(pic.thumbnailUrl)
        if pic.img
        else None,
    }


def reminderData(request, d):
    now = timezone.now()
    return {
        "id": d.id,
        "subject": d.subject,
        "details": d.details,
        "due": _iso(d.dueDt),
        "overdue": bool(d.dueDt and d.dueDt < now and not d.completed),
        "completed": d.completed,
        "created": _iso(d.createdDt),
        "emailed": _iso(d.notifyDt),
        "apiaryId": d.apiary_id,
        "colonyId": d.colony_id,
        "colonyName": d.colony.colonyID if d.colony else None,
        "url": _link(request, "diaryDetail", d.id),
    }


def treatmentData(request, t):
    now = timezone.now()
    return {
        "id": t.id,
        "treatmentType": t.treatmentType.name,
        "treatmentTypeId": t.treatmentType_id,
        "organic": t.treatmentType.organic,
        "requiresRemoval": t.treatmentType.requireRemoval,
        "inserted": _iso(t.insertDt),
        "removeBy": _iso(t.removeDt),
        "removalOverdue": bool(t.removeDt and t.removeDt < now and not t.completed),
        "completed": t.completed,
        "notes": t.trNotes,
        "varroaBefore": t.preVarroa,
        "varroaBeforeText": t.preVarroaChoiceDisplay(),
        "varroaAfter": t.postVarroa,
        "varroaAfterText": t.postVarroaChoiceDisplay(),
        "url": _link(request, "treatDetail", t.id),
    }


def inspectionData(request, ins):
    return {
        "id": ins.id,
        "date": _iso(ins.dt),
        "notes": ins.notes,
        "healthScore": _health(ins),
        "numbers": ins.numbers,
        "numbersText": ins.numChoiceDisplay().strip() or None,
        "weight": ins.weight,
        "weightText": ins.weightChoiceDisplay().strip() or None,
        "eggs": ins.eggs,
        "eggsText": ins.eggChoiceDisplay(),
        "varroa": ins.varroa,
        "varroaText": ins.varroaChoiceDisplay(),
        "disease": ins.disease,
        "diseaseText": ins.diseaseChoiceDisplay(),
        "temper": ins.temper,
        "temperText": ins.temperChoiceDisplay(),
        "broodFrames": ins.broodFrames,
        "queenSeen": ins.queen_seen,
        "queenCells": ins.queenCells,
        "queenCellsText": ins.get_queenCells_display(),
        "markedQueenSeen": ins.markedQueenSeen,
        "size": ins.size,
        "sizeText": _text(Colony.SIZE_CHOICES, ins.size),
        "url": _link(request, "inspectDetail", ins.id),
    }


def _kg(value):
    """kg as a number (one decimal place), or None."""
    return float(value) if value is not None else None


def _date(d):
    return d.isoformat() if d else None


def _seasonFields(season):
    return {
        "season": season["label"],
        "seasonStartYear": season["year"],
        "seasonStart": _date(season["start"]),
        "seasonEnd": _date(season["last"]),
    }


def extractionData(request, ex):
    """A honey extraction (card 337). Either mixed (totalKg set, each
    colony's kg null) or weighed per colony (totalKg null, each kg set)."""
    season = seasons.honeySeason(ex.apiary.latitude, ex.dt)
    return {
        "id": ex.id,
        "date": _date(ex.dt),
        "season": season["label"],
        "apiaryId": ex.apiary_id,
        "apiaryName": ex.apiary.apiaryID,
        "honeyType": ex.honeyType,
        "kg": _kg(ex.kg()),
        "mixed": ex.isMixed(),
        "totalKg": _kg(ex.totalKg),
        "colonies": [
            {
                "colonyId": line.colony_id,
                "colonyName": line.colony.colonyID,
                "kg": _kg(line.kg),
                "url": _link(request, "colDetail", line.colony_id),
                "apiUrl": _link(request, "api-colony-detail", line.colony_id),
            }
            for line in ex.lines.all()  # type: ignore
        ],
        "notes": ex.notes,
        "url": _link(request, "exDetail", ex.id),
        "apiUrl": _link(request, "api-extraction-detail", ex.id),
    }


def apiaryHoneyData(request, ap):
    """Honey extracted from an apiary this season."""
    info = honey.apiarySeason(ap)
    return {
        **_seasonFields(info),
        "kg": _kg(info["kg"]),
        "extractionCount": len(info["extractions"]),
        "extractions": [extractionData(request, ex) for ex in info["extractions"]],
    }


def colonyHoneyData(request, col):
    """Honey extracted this season that included a colony."""
    info = honey.colonySeason(col)
    return {
        **_seasonFields(info),
        "weighedKg": _kg(info["kg"]),
        "weighedExtractionCount": info["weighed"],
        "sharedExtractionCount": len(info["shared"]),
        "extractions": [extractionData(request, ex) for ex in info["extractions"]],
    }


def honeyReportData(request, report):
    """honey.honeyReport as JSON: kg per season, by apiary and by type."""
    labels = [s["label"] for s in report["seasons"]]

    def bySeason(cells):
        return {label: _kg(c["kg"]) for label, c in zip(labels, cells)}

    return {
        "seasons": [
            {**_seasonFields(s), "kg": _kg(s["kg"])} for s in report["seasons"]
        ],
        "kg": _kg(report["kg"]),
        "apiaries": [
            {
                "apiaryId": row["apiary"].id,
                "apiaryName": row["apiary"].apiaryID,
                "kgBySeason": bySeason(row["cells"]),
                "kg": _kg(row["kg"]),
                "apiUrl": _link(request, "api-apiary-detail", row["apiary"].id),
            }
            for row in report["apiaries"]
        ],
        "honeyTypes": [
            {
                "honeyType": row["label"],
                "kgBySeason": bySeason(row["cells"]),
                "kg": _kg(row["kg"]),
            }
            for row in report["types"]
        ],
        "url": _link(request, "honeyReport"),
    }


# --- Queens (card 923) ---------------------------------------------------
# Always returned, whatever the beekeeper's queen tracking setting.


def queenData(request, q, detail=False):
    """A queen; detail=True adds the colonies she has headed (with the
    colony's average health while she did) and her daughters."""
    from .queens import queenReigns

    age = q.ageYears()
    data = {
        "id": q.id,
        "name": q.ref,
        "year": q.year,
        "emerged": _date(q.emergedDt),
        "ageYears": age,
        "replacementDue": q.isCurrent() and age >= q.beek.profile.queenReplaceYears,
        "markColour": q.markColour or None,
        "markColourText": q.get_markColour_display() if q.markColour else None,
        "clipped": q.clipped,
        "source": q.source,
        "sourceText": q.get_source_display(),
        "supplier": q.supplier or None,
        "line": q.line or None,
        "status": q.status,
        "statusText": q.get_status_display(),
        "statusDate": _iso(q.statusDt),
        "current": q.isCurrent(),
        "colonyId": q.colony_id,
        "colonyName": q.colony.colonyID if q.colony else None,
        "introduced": _iso(q.introducedDt) if q.colony else None,
        "motherId": q.mother_id,
        "motherName": q.mother.ref if q.mother else None,
        "url": _link(request, "queenDetail", q.id),
        "apiUrl": _link(request, "api-queen-detail", q.id),
    }
    if detail:
        data.update(
            {
                "notes": q.notes or None,
                "colonies": [
                    {
                        "colonyId": r["colony"].id,
                        "colonyName": r["colony"].colonyID,
                        "apiaryName": r["colony"].apiary.apiaryID,
                        "from": _iso(r["start"]),
                        "to": _iso(r["end"]),
                        "inspectionCount": r["inspections"],
                        "averageHealthScore": r["health"],
                        "apiUrl": _link(request, "api-colony-detail", r["colony"].id),
                    }
                    for r in queenReigns(q)
                ],
                "daughters": [
                    {
                        "id": d.id,
                        "name": d.ref,
                        "apiUrl": _link(request, "api-queen-detail", d.id),
                    }
                    for d in q.daughters.order_by("year", "ref")
                ],
            }
        )
    return data


def colonyQueenData(request, col):
    """The colony's current queen, in brief, or None."""
    from .queens import currentQueen

    q = currentQueen(col)
    if q is None:
        return None
    return {
        "id": q.id,
        "name": q.ref,
        "status": q.status,
        "statusText": q.get_status_display(),
        "year": q.year,
        "markColour": q.markColour or None,
        "introduced": _iso(q.introducedDt),
        "apiUrl": _link(request, "api-queen-detail", q.id),
    }


def colonyData(request, col, cycleDays, detail=False):
    """A colony; detail=True adds history, reminders, treatments and photos."""
    now = timezone.now()
    last = col.inspection_set.order_by("-dt").first()
    daysSince = (now - last.dt).days if last and last.dt else None
    current = col.status == "C"
    data = {
        "id": col.id,
        "name": col.colonyID,
        "description": col.descr,
        "status": col.status,
        "statusText": _text(STATUS_CHOICES, col.status),
        "statusDate": _iso(col.status_dt),
        "size": col.size,
        "sizeText": _text(Colony.SIZE_CHOICES, col.size),
        "queenRight": col.queenRight,
        "queen": colonyQueenData(request, col),
        "apiaryId": col.apiary_id,
        "apiaryName": col.apiary.apiaryID,
        "lastInspectionDate": _iso(last.dt) if last else None,
        "daysSinceInspection": daysSince,
        "inspectionCycleDays": cycleDays,
        # Same rule as the weekly summary email; only for current colonies.
        "inspectionOverdue": current and (daysSince is None or daysSince > cycleDays),
        "healthScore": _health(last) if last else None,
        "openReminderCount": col.diary_set.filter(completed=False).count(),
        "url": _link(request, "colDetail", col.id),
        "apiUrl": _link(request, "api-colony-detail", col.id),
    }
    if detail:
        yearAgo = now - datetime.timedelta(weeks=52)
        data.update(
            {
                "notes": col.notes,
                "lastAction": _iso(col.lastAction),
                "lastInspection": inspectionData(request, last) if last else None,
                "inspectionsLastYear": [
                    {
                        "id": i.id,
                        "date": _iso(i.dt),
                        "healthScore": _health(i),
                        "notes": i.notes,
                        "url": _link(request, "inspectDetail", i.id),
                    }
                    for i in col.inspection_set.filter(dt__gte=yearAgo).order_by("-dt")
                ],
                "reminders": [
                    reminderData(request, d)
                    for d in col.diary_set.filter(completed=False).order_by("dueDt")
                ],
                "treatmentsInPlace": [
                    treatmentData(request, t)
                    for t in col.treatment_set.filter(completed=False).order_by(
                        "removeDt"
                    )
                ],
                "photos": [
                    pictureData(request, p)
                    for p in col.picture_set.filter(inspection__isnull=True)
                ],
                "honeyThisSeason": colonyHoneyData(request, col),
            }
        )
    return data


def apiaryData(request, ap, cycleDays, detail=False):
    """An apiary with its current colonies; detail=True adds past colonies,
    open reminders and photos."""
    current = ap.colony_set.filter(status="C").order_by("colonyID")
    data = {
        "id": ap.id,
        "name": ap.apiaryID,
        "description": ap.descr,
        "status": ap.status,
        "statusText": _text(APIARY_STATUS_CHOICES, ap.status),
        "statusDate": _iso(ap.status_dt),
        "latitude": float(ap.latitude),
        "longitude": float(ap.longitude),
        "season": seasons.SEASON_NAMES[
            seasons.seasonCheck(ap.latitude, timezone.now())
        ],
        "ownerResident": ap.ownerResident,
        "residentPhone": ap.residentPhone,
        "address": ap.address,
        "location": ap.location,
        "hazards": ap.hazards,
        "currentColonyCount": current.count(),
        "openReminderCount": ap.openReminders().count(),
        "url": _link(request, "apDetail", ap.id),
        "apiUrl": _link(request, "api-apiary-detail", ap.id),
        "colonies": [colonyData(request, c, cycleDays) for c in current],
    }
    if detail:
        data.update(
            {
                "pastColonies": [
                    colonyData(request, c, cycleDays)
                    for c in ap.colony_set.exclude(status="C").order_by("-status_dt")
                ],
                "reminders": [reminderData(request, d) for d in ap.openReminders()],
                "photos": [
                    pictureData(request, p)
                    for p in ap.picture_set.filter(colony__isnull=True)
                ],
                "honeyThisSeason": apiaryHoneyData(request, ap),
            }
        )
    return data
