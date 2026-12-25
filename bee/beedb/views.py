from django.shortcuts import render, get_object_or_404, redirect  # type: ignore
from django.http import Http404, HttpResponseRedirect  # type: ignore
from django.conf import settings  # type: ignore
from django.contrib.auth.decorators import login_required  # type: ignore
from django.contrib.auth.models import User  # type: ignore

# from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.tokens import default_token_generator  # type: ignore
from django.contrib import auth, messages  # type: ignore

# from django.views import generic
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore
from django.utils.encoding import force_str  # type: ignore
from django.utils.http import (  # type: ignore
    url_has_allowed_host_and_scheme,
    urlsafe_base64_decode,
)
from django import forms  # type: ignore
# from django.conf import settings # type: ignore

from .models import (
    Apiary,
    Colony,
    Inspection,
    Transfer,
    Audit,
    Diary,
    Feedback,
    Treatment,
    Picture,
    Queen,
)

from .forms import (
    DiaryModelForm,
    DiaryForm,
    CustomUserCreationForm,
    UserFeedbackModelForm,
    AdminFeedbackModelForm,
    NewTreatmentForm,
    ModTreatmentForm,
    RemoveTreatmentForm,
    # ColonyReportForm,
)

from . import emails, forms, honey  # noqa: F811

from .queens import (
    QUEEN_AUDIT_CODES,
    colonyReigns,
    colonyLeaves,
    combineQueens,
    currentQueen,
    queensEnabled,
    removeQueen,
    splitQueen,
)
from .utils import isAppAdmin, localMidnight, staff_required, usrCheck

import datetime
import logging
import os
from geopy.distance import distance  # type: ignore
import segno  # type: ignore
from django.utils.safestring import mark_safe  # type: ignore

# from PIL import Image # type: ignore

eWeb_Base_URL = os.getenv("BEEDB_WEB_BASE_URL", "http://beedb.west.net.nz")

# Create your views here.


# How many photos the apiary and colony pages show before "Show all photos".
GALLERY_SIZE = 3


@login_required
def index(request):
    usrInfo = usrCheck(request)

    beekAps = Apiary.objects.filter(beek=usrInfo["procBeek"])
    # Retired apiaries are kept off the list and the map; see apRetire.
    apList = beekAps.filter(status="C")
    retiredList = beekAps.filter(status="R")
    logging.info(f"Number of apiaries is {len(apList)}")
    mapCoord = {
        "minLat": 0,
        "maxLat": 0,
        "centreLat": 0,
        "minLong": 0,
        "maxLong": 0,
        "centreLong": 0,
    }
    for a in apList:
        if a.latitude and a.longitude:
            if mapCoord["minLat"] == 0:
                mapCoord["minLat"] = a.latitude
                mapCoord["maxLat"] = a.latitude
            if mapCoord["minLong"] == 0:
                mapCoord["minLong"] = a.longitude
                mapCoord["maxLong"] = a.longitude
            if a.latitude < mapCoord["minLat"]:
                mapCoord["minLat"] = a.latitude
            if a.latitude > mapCoord["maxLat"]:
                mapCoord["maxLat"] = a.latitude
            if a.longitude < mapCoord["minLong"]:
                mapCoord["minLong"] = a.longitude
            if a.longitude > mapCoord["maxLong"]:
                mapCoord["maxLong"] = a.longitude
    mapCoord["centreLat"] = (mapCoord["minLat"] + mapCoord["maxLat"]) / 2  # type: ignore
    mapCoord["centreLong"] = (mapCoord["minLong"] + mapCoord["maxLong"]) / 2  # type: ignore
    mapCoord["maxDist"] = distance(
        (mapCoord["minLat"], mapCoord["minLong"]),
        (mapCoord["maxLat"], mapCoord["maxLong"]),
    ).m
    if mapCoord["maxDist"] < 1000:
        mapCoord["zoom"] = 16
    elif mapCoord["maxDist"] < 3500:
        mapCoord["zoom"] = 15
    elif mapCoord["maxDist"] < 5000:
        mapCoord["zoom"] = 14
    elif mapCoord["maxDist"] < 8000:
        mapCoord["zoom"] = 13
    elif mapCoord["maxDist"] < 20000:
        mapCoord["zoom"] = 12
    elif mapCoord["maxDist"] < 100000:
        mapCoord["zoom"] = 11
    else:
        mapCoord["zoom"] = 10
    context = {
        "apList": apList,
        "retiredList": retiredList,
        "apiaryactive": "Y",
        "mapCoord": mapCoord,
    }
    context["usrInfo"] = usrInfo

    return render(request, "beedb/index.html", context)


@login_required
def apDetail(request, ap_ref):
    usrInfo = usrCheck(request)
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")

    context = {"ap": ap}
    deadCol = []
    liveCol = []
    for c in ap.colony_set.all().order_by("-status_dt"):  # type: ignore
        if c.status == "D" or c.status == "A":
            if c.status_dt > (timezone.now() - datetime.timedelta(weeks=104)):
                deadCol.append(c)
        if c.status == "C":
            badges = []
            if c.diary_set.filter(completed=False).filter(dueDt__lte=timezone.now()):
                badges.append("Overdue reminder")
            if c.treatment_set.filter(completed=False).filter(
                removeDt__lte=timezone.now()
            ):
                badges.append("Treatment needs removal")

            # Newest picture of the colony (incl. its inspections) as a thumbnail.
            cCol = {"colony": c, "badges": badges, "thumb": c.picture_set.first()}
            liveCol.append(cCol)
    context["deadCol"] = deadCol  # type: ignore
    context["liveCol"] = liveCol  # type: ignore
    # Up to 3 newest apiary-level pictures (not linked to a colony); the rest
    # are on the all-photos page.
    apPics = ap.picture_set.filter(colony__isnull=True)  # type: ignore
    context["apPics"] = apPics[:GALLERY_SIZE]
    context["apPicsCount"] = apPics.count()
    # Open reminders for the apiary and its current colonies (card 338).
    context["reminders"] = ap.openReminders()
    # Honey extracted this season (card 337).
    context["honey"] = honey.apiarySeason(ap)
    context["today"] = timezone.now()
    context["usrInfo"] = usrInfo  # type: ignore
    return render(request, "beedb/apDetail.html", context)


def landing(request):
    """The site's front page, at / (card 951).

    Signed-in beekeepers go straight to their apiaries. Everyone else gets
    a short page about bee-db that invites them to create an account.
    """
    if request.user.is_authenticated:
        return redirect("beedb:index")
    return render(request, "beedb/landing.html", {"guideUrl": reverse("docs")})


def docs(request, path=""):
    """/docs/ when WhiteNoise didn't find the page (card 952).

    WhiteNoise serves the built user guide before a request gets here, so
    this only runs for a page that isn't there. If the guide hasn't been
    built at all (dev, before you build it), send the visitor to the same
    page on the GitHub Pages copy; otherwise it's a missing page.
    """
    if os.path.isdir(settings.DOCS_ROOT):
        raise Http404("No such page in the user guide")
    return redirect(settings.DOCS_FALLBACK_URL + path)


# Where the apiary map starts when no location is set: New Zealand.
MAP_DEFAULT = {"lat": -41.0, "lng": 174.0, "zoom": 5, "pin": False}


def _mapStart(beek, form):
    """Where the location map on the add / change apiary form starts (card 946).

    On the form's own latitude and longitude, with a pin, if they are set
    (0, 0 means not set). Otherwise over the beekeeper's first apiary that
    has a location, without a pin, or over New Zealand.
    """
    try:
        lat = float(form["latitude"].value())
        lng = float(form["longitude"].value())
    except (TypeError, ValueError):
        lat = lng = 0
    if (lat or lng) and abs(lat) <= 90 and abs(lng) <= 180:
        return {"lat": lat, "lng": lng, "zoom": 17, "pin": True}
    other = (
        beek.apiary_set.exclude(latitude=0, longitude=0)
        .order_by("status", "apiaryID")
        .first()
    )
    if other:
        return {
            "lat": float(other.latitude),
            "lng": float(other.longitude),
            "zoom": 13,
            "pin": False,
        }
    return MAP_DEFAULT


@login_required
def apAdd(request):
    usrInfo = usrCheck(request)
    if request.user != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")

    if request.method == "POST":
        nf = forms.ApiaryAddForm(request.POST)
        if nf.is_valid():
            # Keep every field on the form (address, location, hazards...).
            ap = nf.save(commit=False)
            ap.beek = request.user
            ap.save()

            return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = forms.ApiaryAddForm()

    context = {"form": nf, "mapStart": _mapStart(request.user, nf)}
    return render(request, "beedb/apAdd.html", context)


@login_required
def apMod(request, ap_ref):
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if request.method == "POST":
        # print("Post message received")
        nf = forms.ApiaryAddForm(request.POST, instance=ap)
        if nf.is_valid():
            ap.save()

            return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
        # if a GET (or any other method) we'll create a blank form
    else:
        nf = forms.ApiaryAddForm(instance=ap)

    context = {"form": nf, "ap": ap, "mapStart": _mapStart(ap.beek, nf)}
    return render(request, "beedb/apMod.html", context)


@login_required
def apRetire(request, ap_ref):
    """Retire an apiary: hide it from the apiary list.

    GET shows a confirmation page. An apiary that still has current
    colonies can't be retired; the page lists them instead.
    """
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if ap.isRetired:
        return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore

    if request.method == "POST" and ap.canRetire():
        ap.status = "R"
        ap.status_dt = timezone.now()
        ap.save()
        Audit.objects.create(
            beek=request.user,
            apiary=ap,
            transaction_cd=9,
            detail=f"Apiary {ap.apiaryID} retired",
        )
        return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore

    context = {"ap": ap, "currentCols": ap.currentColonies()}
    return render(request, "beedb/apRetire.html", context)


@login_required
def apReinstate(request, ap_ref):
    """Make a retired apiary current again. Only changes on POST."""
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if request.method == "POST" and ap.isRetired:
        ap.status = "C"
        ap.status_dt = timezone.now()
        ap.save()
        Audit.objects.create(
            beek=request.user,
            apiary=ap,
            transaction_cd=10,
            detail=f"Apiary {ap.apiaryID} reinstated",
        )
    return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore


@login_required
def apPhotoAdd(request, ap_ref):
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    if request.method == "POST":
        # print("Post message received")
        pf = forms.PhotoForm2(request.POST, request.FILES)

        if pf.is_valid():
            title = pf.cleaned_data.get("title")
            img = pf.cleaned_data.get("img")
            obj = Picture(title=title)  # saved once, below, with its targets
            obj.beek = ap.beek
            obj.apiary = ap
            obj.img = img  # type: ignore
            obj.save()

            return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
        # if a GET (or any other method) we'll create a blank form
    else:
        pf = forms.PhotoForm2()

    context = {"form": pf, "apiary": ap}
    return render(request, "beedb/apPhotoAdd.html", context)


@login_required
def colAdd(request, ap_ref, col_add_type):
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if ap.isRetired:  # reinstate the apiary first
        return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
    if request.method == "POST":
        if col_add_type == 1:  # SWARM
            nf = forms.SwarmForm(request.POST)
            if nf.is_valid():
                col = Colony(
                    apiary=ap,
                    colonyID=nf.cleaned_data["colonyName"],
                    descr=nf.cleaned_data["descr"],
                    size=nf.cleaned_data["size"],
                    status="C",
                )

                col.save()
                tr = Transfer(colony=col, transaction=3)
                tr.size = nf.cleaned_data["size"]
                tr.location = nf.cleaned_data["location"]
                tr.dt = localMidnight(nf.cleaned_data["dt"])
                tr.notes = nf.cleaned_data["notes"]
                tr.save()
                audit = Audit(
                    dt=timezone.now(),
                    transaction_cd=3,  # collect swarm
                    beek=request.user,
                    colony=col,
                    apiary=col.apiary,
                )
                audit.detail = f"Swarm caught at {tr.location}"
                audit.transfer = tr
                audit.save()
                return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
        elif col_add_type == 2:  # Purchase
            nf = forms.PurchaseForm(request.POST)
            if nf.is_valid():
                col = Colony(
                    apiary=ap,
                    colonyID=nf.cleaned_data["colonyName"],
                    descr=nf.cleaned_data["descr"],
                    size=nf.cleaned_data["size"],
                    status="C",
                )
                col.save()
                tr = Transfer(colony=col, transaction=2)
                tr.size = nf.cleaned_data["size"]
                tr.beek_name = nf.cleaned_data["beekName"]
                tr.beek_registration = nf.cleaned_data["beekReg"]
                tr.beek_email = nf.cleaned_data["beekEmail"]
                tr.beek_phone = nf.cleaned_data["beekPhone"]
                tr.beek_address = nf.cleaned_data["beekAddress"]
                tr.cost = nf.cleaned_data["cost"]
                tr.dt = localMidnight(nf.cleaned_data["dt"])
                tr.notes = nf.cleaned_data["notes"]
                tr.save()
                audit = Audit(
                    dt=timezone.now(),
                    transaction_cd=4,
                    beek=request.user,
                    colony=col,
                    apiary=col.apiary,
                )
                audit.detail = f"Colony purchased from {tr.beek_name}"
                audit.transfer = tr
                audit.save()
                return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
        elif col_add_type == 3:
            nf = forms.ColonyAddForm(request.POST)
            if nf.is_valid():
                col = Colony(
                    apiary=ap,
                    colonyID=nf.cleaned_data["colonyName"],
                    descr=nf.cleaned_data["descr"],
                    size=nf.cleaned_data["size"],
                    status="C",
                )
                col.save()
                tr = Transfer(colony=col, transaction=4)
                tr.size = nf.cleaned_data["size"]
                tr.dt = timezone.now()
                tr.notes = nf.cleaned_data["notes"]
                tr.save()
                audit = Audit(
                    dt=timezone.now(),
                    transaction_cd=5,
                    beek=request.user,
                    colony=col,
                    apiary=col.apiary,
                )
                audit.detail = "New colony entered "
                audit.transfer = tr
                audit.save()
                return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
        else:
            # Type 0 is the page for choosing how the colony arrived; it has no
            # form, so a POST to it just shows the choice again.
            nf = forms.ColonyAddForm()
        # if a GET (or any other method) we'll create a blank form
    else:
        if col_add_type == 1:
            nf = forms.SwarmForm()
        elif col_add_type == 2:
            nf = forms.PurchaseForm()
        else:
            nf = forms.ColonyAddForm()

    context = {"form": nf, "ap": ap, "col_add_type": col_add_type}
    return render(request, "beedb/colAdd.html", context)


@login_required
def colDetail(request, col_ref):
    usrInfo = usrCheck(request)
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    lst_inspect = {}
    if col.inspection_set.all():  # type: ignore
        lst_inspect = col.inspection_set.all()[0]  # type: ignore
    diary = col.diary_set.filter(completed=False).order_by("dueDt")  # type: ignore
    treatments = col.treatment_set.filter(completed=False).order_by("removeDt")  # type: ignore
    yearAgo = timezone.now() - datetime.timedelta(weeks=52)
    pastTreatments = col.treatment_set.filter(insertDt__gte=yearAgo).order_by(  # type: ignore
        "-insertDt"
    )  # type: ignore
    pastInspections = list(col.inspection_set.filter(dt__gte=yearAgo).order_by("-dt"))  # type: ignore
    for ins in pastInspections:
        # Newest picture of the inspection as a thumbnail.
        ins.thumb = ins.picture_set.first()  # type: ignore
    context = {
        "col": col,
        "diary": diary,
        "lst_inspect": lst_inspect,
        "treatments": treatments,
    }
    context["usrInfo"] = usrInfo
    context["today"] = timezone.now()
    context["pastTreatments"] = pastTreatments
    context["pastInspections"] = pastInspections
    # Up to 3 newest colony-level pictures (not linked to an inspection); the
    # rest are on the all-photos page.
    colPics = col.picture_set.filter(inspection__isnull=True)  # type: ignore
    context["colPics"] = colPics[:GALLERY_SIZE]
    context["colPicsCount"] = colPics.count()
    # Honey extracted this season (card 337).
    context["honey"] = honey.colonySeason(col)
    # The colony's queen (card 916), for an owner who tracks queens.
    context["showQueen"] = usrInfo["isOwner"] and queensEnabled(request.user)
    if context["showQueen"]:
        context["queen"] = currentQueen(col)

    return render(request, "beedb/colDetail.html", context)


@login_required
def colMod(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if request.method == "POST":
        # print("Post message received")
        nf = forms.ColonyModelForm(request.POST, instance=col)
        if nf.is_valid():
            col.lastAction = timezone.now()
            col.save()

            return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = forms.ColonyModelForm(instance=col)

    context = {"form": nf, "col": col}
    return render(request, "beedb/colMod.html", context)


@login_required
def colPhotoAdd(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    if request.method == "POST":
        # print("Post message received")
        pf = forms.PhotoForm2(request.POST, request.FILES)

        if pf.is_valid():
            title = pf.cleaned_data.get("title")
            img = pf.cleaned_data.get("img")
            obj = Picture(title=title)  # saved once, below, with its targets
            obj.beek = col.apiary.beek
            obj.apiary = col.apiary
            obj.colony = col
            obj.img = img  # type: ignore
            obj.save()

            return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
        # if a GET (or any other method) we'll create a blank form
    else:
        pf = forms.PhotoForm2()

    context = {"form": pf, "colony": col}
    return render(request, "beedb/colPhotoAdd.html", context)


# =======
# =======
@login_required
def colMoveChoose(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    apList = (
        Apiary.objects.filter(beek=request.user, status="C").exclude(id=col.apiary.id)  # type: ignore
    )

    context = {"col": col, "apList": apList}
    return render(request, "beedb/colMoveChoose.html", context)


@login_required
def colMoveSelect(request, col_ref, ap_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    ap = get_object_or_404(Apiary, pk=ap_ref)
    # Both the colony and the apiary it moves to must be the user's.
    if col.apiary.beek != request.user or ap.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if ap.isRetired:  # not a move target
        return HttpResponseRedirect(reverse("beedb:colMoveChoose", args=[col.id]))  # type: ignore

    if request.method == "POST":
        audit = Audit(beek=request.user, transaction_cd=7)
        audit.colony = col
        audit.apiary = ap
        audit.detail = (
            f"Colony {col.colonyID} moved FROM {col.apiary.apiaryID} TO {ap.apiaryID}"
        )
        audit.save()
        col.apiary = ap
        col.lastAction = timezone.now()
        col.save()

        return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore

    context = {"col": col, "ap": ap}
    return render(request, "beedb/colMoveSelect.html", context)


def _queenToShow(request, col):
    """The colony's queen, to mention on a page, when the user tracks queens."""
    return currentQueen(col) if queensEnabled(request.user) else None


def _qrSvg(url):
    """An SVG QR code for url, sized by CSS (no width or height of its own).

    High error correction ("h"), so a label still scans when it is dirty or
    scratched out at the hive.
    """
    return segno.make(url, error="h").svg_inline(omitsize=True, border=4)


@login_required
def colQR(request, col_ref):
    """A printable QR label for a colony (card 949), to laminate and fix
    to the hive. The code opens the colony page; the beekeeper's
    registration number is the biggest thing on it. The label is 165 mm
    tall: 2 cm less than a 3/4 honey box (185 mm).
    """
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    url = request.build_absolute_uri(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
    context = {
        "col": col,
        "qrUrl": url,
        # segno writes only paths and numbers: nothing from the user.
        "qrSvg": mark_safe(_qrSvg(url)),
        "registration": (request.user.profile.bkRegistration or "").strip(),  # type: ignore
        "beekName": request.user.get_full_name(),
    }
    return render(request, "beedb/colQR.html", context)


@login_required
def colDead(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if request.method == "POST":
        # print("Post message received")
        nf = forms.ColonyDeadForm(request.POST, instance=col)
        if nf.is_valid():
            col.status_dt = timezone.now()
            col.lastAction = timezone.now()
            col.save()
            audit = Audit(
                dt=timezone.now(),
                transaction_cd=8,
                beek=request.user,
                colony=col,
            )
            if col.status == "D":
                audit.detail = f"Colony {col.colonyID} has died. Notes: {col.notes}"
            else:
                audit.detail = f"Colony {col.colonyID} appears to have absconded. Notes: {col.notes}"
            audit.save()
            # Its queen died with it, or went with the swarm (card 917).
            if col.status == "D":
                colonyLeaves(
                    request.user,
                    col,
                    "D",
                    f"died with colony {col.colonyID}",
                )
            else:
                colonyLeaves(
                    request.user,
                    col,
                    "M",
                    f"missing: colony {col.colonyID} absconded",
                )

            return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = forms.ColonyDeadForm(instance=col)

    context = {"form": nf, "col": col, "queen": _queenToShow(request, col)}
    return render(request, "beedb/colDead.html", context)


def _eventTime(day):
    """When to record an event entered with only a date: now if it is
    today, otherwise midday that day (local time), so it sorts sensibly
    among the day's other events."""
    if day == timezone.localdate():
        return timezone.now()
    return timezone.make_aware(datetime.datetime.combine(day, datetime.time(12)))


@login_required
def colSwarmed(request, col_ref):
    """Record that a colony swarmed (card 513).

    An audit event (code 15), shown on the colony report. The colony stays
    current. A beekeeper who tracks queens says what happened to the
    colony's queen: if she left with the swarm (the usual case, and the
    default) she is recorded as missing and the colony as not queen-right.
    """
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if col.status != "C":
        return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
    queen = _queenToShow(request, col)
    if request.method == "POST":
        form = forms.ColonySwarmedForm(request.POST, queen=queen)
        if form.is_valid():
            when = _eventTime(form.cleaned_data["dt"])
            notes = form.cleaned_data["notes"].strip()
            detail = f"Colony {col.colonyID} swarmed."
            if notes:
                detail += f" Notes: {notes}"
            Audit.objects.create(
                dt=when,
                transaction_cd=15,
                beek=request.user,
                apiary=col.apiary,
                colony=col,
                detail=detail,
            )
            col.lastAction = timezone.now()
            col.save(update_fields=["lastAction"])
            if queen and form.cleaned_data["queenFate"] == "left":
                removeQueen(
                    request.user,
                    queen,
                    "M",
                    f"Queen {queen.ref} left with a swarm from colony {col.colonyID}",
                    when,
                )
            return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
    else:
        form = forms.ColonySwarmedForm(queen=queen)

    context = {"form": form, "col": col, "queen": queen}
    return render(request, "beedb/colSwarmed.html", context)


@login_required
def colCombine(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    otherCol = Colony.objects.filter(apiary=col.apiary).filter(status__exact="C")
    otherCol = otherCol.exclude(colonyID__exact=col)
    context = {"col": col, "colonies": otherCol}
    return render(request, "beedb/colCombine.html", context)


def _canCombine(user, col1, col2):
    """Both colonies belong to the user, are different and share an apiary."""
    return (
        col1.apiary.beek == user
        and col1.apiary_id == col2.apiary_id
        and col1.id != col2.id
    )


@login_required
def colCombine1(request, col1_ref, col2_ref):
    col1 = get_object_or_404(Colony, pk=col1_ref)
    col2 = get_object_or_404(Colony, pk=col2_ref)
    if not _canCombine(request.user, col1, col2):
        return render(request, "beedb/not_authorised.html")
    context = {"col1": col1, "col2": col2}
    # The queens (card 918): when both colonies have one, ask which stays.
    if queensEnabled(request.user):
        context["queen1"] = currentQueen(col1)
        context["queen2"] = currentQueen(col2)
        context["oldChoices"] = forms.QueenIntroduceForm.OLD_CHOICES
    return render(request, "beedb/colCombine1.html", context)


@login_required
def colCombine2(request, col1_ref, col2_ref):
    col1 = get_object_or_404(Colony, pk=col1_ref)
    col2 = get_object_or_404(Colony, pk=col2_ref)
    if not _canCombine(request.user, col1, col2):
        return render(request, "beedb/not_authorised.html")
    if request.method != "POST":
        # Combining changes data, so only a POST from the confirm page does it.
        return HttpResponseRedirect(
            reverse("beedb:colCombine1", args=[col1.id, col2.id])  # type: ignore
        )
    audit = Audit(
        dt=timezone.now(),
        transaction_cd=6,
        beek=request.user,
        colony=col2,
        colony1=col1,
        apiary=col1.apiary,
    )
    audit.detail = f"Colony {col2.colonyID} has been combined with {col1.colonyID} "
    audit.save()
    # The queen that stays (card 918). Without a choice (or with queen
    # tracking off) col1's queen stays, or col2's moves in if col1 has none.
    keepId = request.POST.get("keepQueen", "")
    keep = (
        Queen.objects.filter(pk=int(keepId), colony__in=[col1, col2]).first()
        if keepId.isdigit()
        else None
    )
    otherStatus = request.POST.get("otherStatus")
    if otherStatus not in dict(forms.QueenIntroduceForm.OLD_CHOICES):
        otherStatus = "R"
    combineQueens(request.user, col1, col2, keep, otherStatus)
    col2.status = "M"
    col2.status_dt = timezone.now()
    col2.lastAction = timezone.now()
    col2.save()
    return HttpResponseRedirect(reverse("beedb:colDetail", args=[col1.id]))  # type: ignore


@login_required
def inspectDetail(request, ins_ref):
    usrInfo = usrCheck(request)
    ins = get_object_or_404(Inspection, pk=ins_ref)
    if ins.colony.apiary.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    context = {"ins": ins}
    context["usrInfo"] = usrInfo
    context["insPics"] = ins.picture_set.all()  # type: ignore
    return render(request, "beedb/inspectDetail.html", context)


@login_required
def inspectPhotoAdd(request, ins_ref):
    ins = get_object_or_404(Inspection, pk=ins_ref)
    if ins.colony.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    if request.method == "POST":
        pf = forms.InspectionPhotosForm(request.POST, request.FILES)

        if pf.is_valid():
            files = pf.cleaned_data["img"]
            title = pf.cleaned_data["title"] or (
                f"{ins.colony.colonyID} {timezone.localtime(ins.dt):%-d %b %Y}"
            )
            for n, img in enumerate(files, start=1):
                # Link all levels so the photo also shows on the colony/apiary
                # pages, matching apPhotoAdd/colPhotoAdd.
                # Number them when there are several; keep within 100 chars.
                name = title if len(files) == 1 else f"{title[:94]} ({n})"
                obj = Picture(title=name)
                obj.beek = ins.colony.apiary.beek
                obj.apiary = ins.colony.apiary
                obj.colony = ins.colony
                obj.inspection = ins
                obj.img = img  # type: ignore
                obj.save()

            return HttpResponseRedirect(_inspectReturn(request, ins))
    else:
        pf = forms.InspectionPhotosForm()

    context = {
        "form": pf,
        "ins": ins,
        "fromSummary": _fromSummary(request),
        "returnUrl": _inspectReturn(request, ins),
    }
    return render(request, "beedb/inspectPhotoAdd.html", context)


def _fromSummary(request):
    """True when a page was opened from the inspection summary (?from=summary)."""
    return (request.POST.get("from") or request.GET.get("from")) == "summary"


def _inspectReturn(request, ins):
    """Where inspectMod/inspectPhotoAdd go afterwards: summary or detail page."""
    name = "beedb:inspectSummary" if _fromSummary(request) else "beedb:inspectDetail"
    return reverse(name, args=[ins.id])


def _photoParentUrl(pic):
    """URL of the most specific page a picture belongs to."""
    if pic.inspection_id:
        return reverse("beedb:inspectDetail", args=[pic.inspection_id])
    if pic.colony_id:
        return reverse("beedb:colDetail", args=[pic.colony_id])
    if pic.apiary_id:
        return reverse("beedb:apDetail", args=[pic.apiary_id])
    return reverse("beedb:index")


def _photoNextUrl(request, pic):
    """Where to go after editing/deleting: a safe ?next=, else the parent page."""
    nextUrl = request.POST.get("next") or request.GET.get("next") or ""
    if url_has_allowed_host_and_scheme(
        nextUrl, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return nextUrl
    return _photoParentUrl(pic)


@login_required
def apPhotos(request, ap_ref):
    """Every apiary-level photo, newest first (the apiary page shows only 3)."""
    usrInfo = usrCheck(request)
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    context = {
        "usrInfo": usrInfo,
        "pics": ap.picture_set.filter(colony__isnull=True),  # type: ignore
        "heading": f"Photos of apiary {ap.apiaryID}",
        "backUrl": reverse("beedb:apDetail", args=[ap.id]),  # type: ignore
        "backText": "Return to Apiary",
    }
    return render(request, "beedb/photoList.html", context)


@login_required
def colPhotos(request, col_ref):
    """Every colony-level photo, newest first (the colony page shows only 3)."""
    usrInfo = usrCheck(request)
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    context = {
        "usrInfo": usrInfo,
        "pics": col.picture_set.filter(inspection__isnull=True),  # type: ignore
        "heading": f"Photos of colony {col.colonyID}",
        "backUrl": reverse("beedb:colDetail", args=[col.id]),  # type: ignore
        "backText": "Return to Colony",
    }
    return render(request, "beedb/photoList.html", context)


@login_required
def photoEdit(request, pic_ref):
    """Let the owner change a picture's title and optionally replace its file."""
    pic = get_object_or_404(Picture, pk=pic_ref)
    # Owner only: a superuser viewing another beek (?beek=) must not edit.
    if pic.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    nextUrl = _photoNextUrl(request, pic)

    if request.method == "POST":
        pf = forms.PhotoEditForm(request.POST, request.FILES)
        if pf.is_valid():
            newImg = pf.cleaned_data.get("img")
            oldName = pic.img.name
            pic.title = pf.cleaned_data["title"]
            if newImg:
                pic.img = newImg  # type: ignore
            try:
                pic.save()
            except Exception:
                # Keep the original file; drop any new file already written.
                if newImg and pic.img.name and pic.img.name != oldName:
                    pic.img.storage.delete(pic.img.name)
                raise
            # Remove the old file only once the new one is safely saved.
            if newImg and oldName and oldName != pic.img.name:
                pic.img.storage.delete(oldName)
            return HttpResponseRedirect(nextUrl)
    else:
        pf = forms.PhotoEditForm(initial={"title": pic.title})

    context = {"form": pf, "pic": pic, "next": nextUrl}
    return render(request, "beedb/photoEdit.html", context)


@login_required
def photoDelete(request, pic_ref):
    """Confirm (GET) then delete (POST) a picture; the file goes via a signal."""
    pic = get_object_or_404(Picture, pk=pic_ref)
    # Owner only: a superuser viewing another beek (?beek=) must not delete.
    if pic.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    nextUrl = _photoNextUrl(request, pic)
    if request.method == "POST":
        pic.delete()
        return HttpResponseRedirect(nextUrl)

    context = {"pic": pic, "next": nextUrl}
    return render(request, "beedb/photoDelete.html", context)


@login_required
def inspectMod(request, ins_ref):
    ins = get_object_or_404(Inspection, pk=ins_ref)
    if ins.colony.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if request.method == "POST":
        # print("Post message received")
        nf = forms.InspectionForm(
            request.POST,
            instance=ins,
            inColony=ins.colony,
            trackQueens=queensEnabled(request.user),
        )
        if nf.is_valid():
            ins.save()

            return HttpResponseRedirect(_inspectReturn(request, ins))
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = forms.InspectionForm(
            instance=ins, inColony=ins.colony, trackQueens=queensEnabled(request.user)
        )

    context = {
        "form": nf,
        "ins": ins,
        "fromSummary": _fromSummary(request),
        "returnUrl": _inspectReturn(request, ins),
    }
    return render(request, "beedb/inspectMod.html", context)


@login_required
def inspectAdd(request, col_ref):
    """Record an inspection, then go to its summary page (card 772).

    Treatments, reminders and photos are added from the summary page.
    """
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if col.status != "C":  # dead, absconded, sold or combined: nothing to inspect
        return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
    if request.method == "POST":
        nf = forms.InspectionForm(
            request.POST, inColony=col, trackQueens=queensEnabled(request.user)
        )
        if nf.is_valid():
            ins = nf.save(commit=False)
            ins.colony = col
            ins.size = col.size
            ins.save()
            return HttpResponseRedirect(
                reverse("beedb:inspectSummary", args=[ins.id])  # type: ignore
            )
    else:
        nf = forms.InspectionForm(inColony=col, trackQueens=queensEnabled(request.user))
    context = {"form": nf, "col": col}
    return render(request, "beedb/inspectAdd.html", context)


@login_required
def inspectSummary(request, ins_ref):
    """The page shown after saving an inspection: what was recorded and
    what to do next (treatment, reminder, photo). Built for a phone.
    A superuser viewing another beekeeper (?beek=) sees it without buttons.
    """
    usrInfo = usrCheck(request)
    ins = get_object_or_404(Inspection, pk=ins_ref)
    if ins.colony.apiary.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    col = ins.colony
    context = {
        "ins": ins,
        "usrInfo": usrInfo,
        "insPics": ins.picture_set.all(),  # type: ignore
        # Same rules as the colony page (colDetail).
        "treatments": col.treatment_set.filter(completed=False).order_by("removeDt"),  # type: ignore
        "reminders": col.diary_set.filter(completed=False).order_by("dueDt"),  # type: ignore
        "today": timezone.now(),
    }
    return render(request, "beedb/inspectSummary.html", context)


def _summaryInspection(request, col):
    """The inspection named by ?ins= (or a POSTed ins), if it is col's.

    The pages opened from the inspection summary (add treatment, add
    reminder, remove treatment, complete reminder) use it to return there.
    Anything else is ignored.
    """
    insId = request.POST.get("ins") or request.GET.get("ins") or ""
    if not insId.isdigit():
        return None
    return Inspection.objects.filter(pk=int(insId), colony=col).first()


@login_required
def inspectDel(request, ins_ref):
    ins = get_object_or_404(Inspection, pk=ins_ref)
    if ins.colony.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    col = ins.colony
    if request.method == "POST":
        ins.delete()  # also deletes its pictures (CASCADE) and their files
        return HttpResponseRedirect(reverse("beedb:colDetail", args=[col.id]))  # type: ignore
    else:
        context = {"ins": ins, "photoCount": ins.picture_set.count()}  # type: ignore
    return render(request, "beedb/inspectDelete.html", context)


@login_required
def colTransfer(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    if request.method == "POST":
        # print("Post message received")
        nf = forms.TransferForm(request.POST)
        if nf.is_valid():
            transRec = nf.save(commit=False)
            transRec.colony = col
            transRec.transaction = 1
            transRec.save()
            col.status = "S"
            col.status_dt = timezone.now()
            col.lastAction = timezone.now()
            col.save()
            audit = Audit(
                dt=timezone.now(), transaction_cd=1, beek=request.user, colony=col
            )
            audit.detail = f"Colony sold to {transRec.beek_name} "
            audit.save()
            # The queen goes with the colony (card 917).
            colonyLeaves(
                request.user,
                col,
                "X",
                f"went with colony {col.colonyID} to "
                f"{transRec.beek_name or 'another beekeeper'}",
            )

            return HttpResponseRedirect(reverse("beedb:apDetail", args=[col.apiary.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = forms.TransferForm()

    context = {"form": nf, "col": col, "queen": _queenToShow(request, col)}
    return render(request, "beedb/colTransfer.html", context)


@login_required
def colSplit(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    # The queen (card 918): asked only of a beekeeper who tracks queens.
    tracking = queensEnabled(request.user)
    queen = currentQueen(col) if tracking else None
    if request.method == "POST":
        # print("Post message received")
        nf = forms.ColonyAddForm(request.POST)
        qf = forms.QueenSplitForm(request.POST, hasQueen=bool(queen))
        if nf.is_valid() and (not tracking or qf.is_valid()):
            newCol = Colony(
                apiary=col.apiary,
                colonyID=nf.cleaned_data["colonyName"],
                descr=nf.cleaned_data["descr"],
                size=nf.cleaned_data["size"],
                status="C",
            )
            newCol.save()
            tr = Transfer(colony=newCol, transaction=5)
            tr.notes = nf.cleaned_data["notes"]
            tr.size = nf.cleaned_data["size"]
            tr.save()
            audit = Audit(
                dt=timezone.now(),
                transaction_cd=2,
                beek=request.user,
                colony=newCol,
                colony1=col,
                apiary=col.apiary,
            )
            audit.detail = f"Colony {newCol.colonyID} split from {col.colonyID} "
            audit.transfer = tr
            audit.save()

            if tracking:
                queenTo = qf.cleaned_data.get("queenTo", "original")
                splitQueen(request.user, col, newCol, queenTo)
                if qf.cleaned_data["queenless"] == "give":
                    # Straight on to give the queenless colony its queen.
                    queenless = col if queen and queenTo == "new" else newCol
                    return HttpResponseRedirect(
                        reverse("beedb:colQueen", args=[queenless.id])  # type: ignore
                    )
            return HttpResponseRedirect(reverse("beedb:apDetail", args=[col.apiary.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = forms.ColonyAddForm()
        qf = forms.QueenSplitForm(hasQueen=bool(queen))

    context = {"form": nf, "col": col, "queen": queen}
    if tracking:
        context["queenForm"] = qf
    return render(request, "beedb/colSplit.html", context)


# Diary / reminder views
@login_required
def diaryDetail(request, diary_ref):
    usrInfo = usrCheck(request)
    diary = get_object_or_404(Diary, pk=diary_ref)
    if _diaryOwner(diary) != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    context = {"diary": diary}
    context["usrInfo"] = usrInfo  # type: ignore
    return render(request, "beedb/diaryDetail.html", context)


@login_required
def diaryMod(request, diary_ref):
    diary = get_object_or_404(Diary, pk=diary_ref)
    if _diaryOwner(diary) != request.user:
        return render(request, "beedb/not_authorised.html")

    if request.method == "POST":
        # print("Post message received")
        nf = DiaryModelForm(request.POST, instance=diary)
        if nf.is_valid():
            diary.save()

            return HttpResponseRedirect(reverse("beedb:diaryDetail", args=[diary.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = DiaryModelForm(instance=diary)

    context = {"form": nf, "diary": diary}
    return render(request, "beedb/diaryMod.html", context)


@login_required
def colDiaryAdd(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    ins = _summaryInspection(request, col)
    if request.method == "POST":
        nf = DiaryForm(request.POST)
        if nf.is_valid():
            diary = Diary(
                apiary=col.apiary,
                colony=col,
                beek=request.user,
                # startDt=nf.cleaned_data["startDt"],
                dueDt=localMidnight(nf.cleaned_data["dueDt"]),
                subject=nf.cleaned_data["subject"],
                details=nf.cleaned_data["details"],
            )
            diary.save()

            return HttpResponseRedirect(_colReturn(col, ins))
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = DiaryForm()

    context = {
        "form": nf,
        "ap": col.apiary,
        "col": col,
        "ins": ins,
        "actionUrl": reverse("beedb:colDiaryAdd", args=[col.id])
        + (f"?ins={ins.id}" if ins else ""),
        "returnUrl": _colReturn(col, ins),
    }
    return render(request, "beedb/colDiaryAdd.html", context)


@login_required
def apDiaryAdd(request, ap_ref):
    """Add a reminder for the apiary itself, not for one colony (card 524)."""
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    returnUrl = reverse("beedb:apDetail", args=[ap.id])  # type: ignore
    if request.method == "POST":
        nf = DiaryForm(request.POST)
        if nf.is_valid():
            Diary.objects.create(
                apiary=ap,
                colony=None,
                beek=request.user,
                dueDt=localMidnight(nf.cleaned_data["dueDt"]),
                subject=nf.cleaned_data["subject"],
                details=nf.cleaned_data["details"],
            )
            return HttpResponseRedirect(returnUrl)
    else:
        nf = DiaryForm()

    context = {
        "form": nf,
        "ap": ap,
        "actionUrl": reverse("beedb:apDiaryAdd", args=[ap.id]),  # type: ignore
        "returnUrl": returnUrl,
    }
    return render(request, "beedb/colDiaryAdd.html", context)


def _colReturn(col, ins):
    """Back to the inspection summary if opened from one, else the colony."""
    if ins:
        return reverse("beedb:inspectSummary", args=[ins.id])
    return reverse("beedb:colDetail", args=[col.id])


def _diaryOwner(diary):
    """The beekeeper a reminder belongs to (same rule as diaryDetail)."""
    if diary.colony:
        return diary.colony.apiary.beek
    if diary.apiary:
        return diary.apiary.beek
    return diary.beek


@login_required
def colDiaryComplete(request, diary_ref):
    """Confirm (GET) then mark a reminder completed (POST). Owner only."""
    diary = get_object_or_404(Diary, pk=diary_ref)
    if _diaryOwner(diary) != request.user:
        return render(request, "beedb/not_authorised.html")

    ins = _summaryInspection(request, diary.colony) if diary.colony else None
    if request.method == "POST":
        diary.completed = True
        diary.save()
        if ins:
            return HttpResponseRedirect(reverse("beedb:inspectSummary", args=[ins.id]))
        if diary.colony:
            return HttpResponseRedirect(
                reverse("beedb:colDetail", args=[diary.colony.id])
            )
        if diary.apiary:
            return HttpResponseRedirect(
                reverse("beedb:apDetail", args=[diary.apiary.id])
            )
        return HttpResponseRedirect(reverse("beedb:index"))

    returnUrl = (
        reverse("beedb:inspectSummary", args=[ins.id])
        if ins
        else reverse("beedb:diaryDetail", args=[diary.id])
    )
    context = {"diary": diary, "ins": ins, "returnUrl": returnUrl}
    return render(request, "beedb/diaryComplete.html", context)


# Varroa treatment views
@login_required
def treatmentAdd(request, col_ref):
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    ins = _summaryInspection(request, col)
    if request.method == "POST":
        ntf = NewTreatmentForm(request.POST)
        # logging.debug(f"Form = {ntf}")
        # logging.debug(f"TreatmentType = {ntf.cleaned_data['treatmentType']}")
        if ntf.is_valid():
            treatment = ntf.save(commit=False)
            treatment.colony = col
            if ins:
                treatment.inspection = ins
            if not treatment.treatmentType.requireRemoval:
                treatment.completed = True
            treatment.save()

            return HttpResponseRedirect(_colReturn(col, ins))
        else:
            logging.debug(f"Invalid treatment form {ntf.non_field_errors}")
    # if a GET (or any other method) we'll create a blank form
    elif ins:
        # Started from an inspection: it is inserted on the inspection's
        # date, and the inspection's varroa count is the "before" count.
        ntf = NewTreatmentForm(initial={"insertDt": ins.dt, "preVarroa": ins.varroa})
    else:
        ntf = NewTreatmentForm()

    context = {"form": ntf, "col": col, "ins": ins, "returnUrl": _colReturn(col, ins)}
    return render(request, "beedb/treatmentAdd.html", context)


@login_required
def treatDetail(request, treat_ref):
    usrInfo = usrCheck(request)
    treat = get_object_or_404(Treatment, pk=treat_ref)
    if treat.colony.apiary.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    context = {"treat": treat}
    context["usrInfo"] = usrInfo  # type: ignore
    return render(request, "beedb/treatDetail.html", context)


@login_required
def treatMod(request, treat_ref):
    treat = get_object_or_404(Treatment, pk=treat_ref)
    if treat.colony.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")

    if request.method == "POST":
        # print("Post message received")
        tf = ModTreatmentForm(request.POST, instance=treat)
        if tf.is_valid():
            tf.save()

            return HttpResponseRedirect(reverse("beedb:treatDetail", args=[treat.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        tf = ModTreatmentForm(instance=treat)

    context = {"form": tf, "treat": treat}
    return render(request, "beedb/treatMod.html", context)


@login_required
def treatComplete(request, treat_ref):
    treat = get_object_or_404(Treatment, pk=treat_ref)
    if treat.colony.apiary.beek != request.user:
        return render(request, "beedb/not_authorised.html")
    ins = _summaryInspection(request, treat.colony)
    if ins:
        returnUrl = reverse("beedb:inspectSummary", args=[ins.id])
    else:
        returnUrl = reverse("beedb:treatDetail", args=[treat.id])  # type: ignore
    if request.method == "POST":
        tf = RemoveTreatmentForm(request.POST, instance=treat)
        if tf.is_valid():
            tf.save()

            return HttpResponseRedirect(returnUrl)
    # if a GET (or any other method) we'll create a blank form
    else:
        treat.completed = True
        if ins:
            # Removed at this inspection: its date and varroa count are the
            # removal date and the "after" count.
            treat.removeDt = ins.dt
            treat.postVarroa = ins.varroa
        tf = RemoveTreatmentForm(instance=treat)

    context = {"form": tf, "treat": treat, "ins": ins, "returnUrl": returnUrl}
    return render(request, "beedb/treatRemove.html", context)


@login_required
def reports(request):
    """
    View that displays available reports.
    """
    context = {"reportactive": "Y"}
    return render(request, "beedb/reports.html", context)


@login_required
def purchSales(request):
    aList = request.user.apiary_set.all()
    # print(f"Number of apiaries is {len(aList)}")
    pList = []
    sList = []
    for a in aList:
        for c in a.colony_set.all():
            for t in c.transfer_set.filter(transaction__lte=2):
                if t.transaction == 1:
                    sList.append(t)
                else:
                    pList.append(t)

    def newestFirst(transfers):
        # A transfer with no date goes last.
        return sorted(
            transfers,
            key=lambda t: (t.dt is not None, t.dt or timezone.now()),
            reverse=True,
        )

    context = {
        "pList": newestFirst(pList),
        "sList": newestFirst(sList),
        "reportactive": "Y",
    }
    return render(request, "beedb/purchSales.html", context)


@login_required
def colReportChoose(request):
    """This function allows users to create a report by colony

    More data here in the future
    """
    usrInfo = usrCheck(request)
    # logging.debug("Entered colReportChoose")
    apList = Apiary.objects.forReports(usrInfo["procBeek"])

    aps = []
    for ap in apList:
        cols = []
        currCols = ap.colony_set.filter(status="C")  # type: ignore
        otherCols = ap.colony_set.exclude(status="C").filter(  # type: ignore
            lastAction__gte=(timezone.now() - datetime.timedelta(weeks=27))
        )  # type: ignore
        for cc in currCols:
            cols.append(cc)
        for oc in otherCols:
            cols.append(oc)
        aps.append({"apiary": ap, "colonies": cols})

    if request.method == "POST":
        # print("Post message received")
        rf = forms.ColonyReportForm(request.POST)
        if rf.is_valid():
            logging.debug(f"Form keys = {rf.cleaned_data}")

            return HttpResponseRedirect(
                reverse(
                    "beedb:colReport",
                    args=[rf.cleaned_data["colID"], rf.cleaned_data["duration"]],
                )
            )
    # if a GET (or any other method) we'll create a blank form
    else:
        rf = forms.ColonyReportForm()

    context = {"apList": aps, "reportactive": "Y", "usrInfo": usrInfo, "form": rf}
    return render(request, "beedb/colReportChoose.html", context)


# How far back each report time frame reaches (forms.REPORT_DURATIONS).
REPORT_SPANS = {
    1: datetime.timedelta(days=30),
    2: datetime.timedelta(weeks=27),
    3: datetime.timedelta(weeks=52),
    4: datetime.timedelta(weeks=260),
}


def reportPeriod(duration):
    """The start of a report's time frame, and how the report's subtitle
    describes it (card 958): "Last 6 months, since 14 Jun 2026"."""
    span = REPORT_SPANS.get(duration)
    if span is None:  # All information
        return timezone.now() - datetime.timedelta(weeks=1000), "All records"
    startDt = timezone.now() - span
    label = dict(forms.REPORT_DURATIONS)[duration]
    since = timezone.localtime(startDt).strftime("%-d %b %Y")
    return startDt, f"Last {label}, since {since}"


@login_required
def colReport(request, col_ref, duration):
    """This function allows users to create a report by colony

    More data here in the future
    """

    def sortFunc(inp):
        """Used to sort the events array"""
        return inp["dt"]

    usrInfo = usrCheck(request)
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")

    startDt, period = reportPeriod(duration)

    pastTreatments = col.treatment_set.filter(insertDt__gte=startDt)  # type: ignore
    # Inspection photos are shown as thumbnails in the timeline: fetch them
    # all at once rather than one query per inspection.
    pastInspections = col.inspection_set.filter(  # type: ignore
        dt__gte=startDt
    ).prefetch_related("picture_set")
    pastAudits = col.audit_set.filter(dt__gte=startDt)  # type: ignore
    otherAudits = Audit.objects.filter(colony1=col).filter(dt__gte=startDt)
    # Queens (card 922): only for the owner, with queen tracking on.
    showQueen = usrInfo["isOwner"] and queensEnabled(request.user)
    if not showQueen:
        pastAudits = pastAudits.exclude(transaction_cd__in=QUEEN_AUDIT_CODES)
        otherAudits = otherAudits.exclude(transaction_cd__in=QUEEN_AUDIT_CODES)

    events = []
    for tr in pastTreatments:
        events.append({"type": "T", "dt": tr.insertDt, "obj": tr})
    for ins in pastInspections:
        events.append({"type": "I", "dt": ins.dt, "obj": ins})
    for aud in pastAudits:
        events.append({"type": "A", "dt": aud.dt, "obj": aud})
    for aud in otherAudits:
        events.append({"type": "A", "dt": aud.dt, "obj": aud})
    # Honey extractions (card 337b). They have a date, not a time: put them
    # at midday so they sort among the day's other events.
    honeyInfo = honey.colonyPeriod(col, timezone.localtime(startDt).date())
    for line in honeyInfo["lines"]:
        noon = datetime.datetime.combine(line.extraction.dt, datetime.time(12))
        events.append(
            {
                "type": "H",
                "dt": timezone.make_aware(noon),
                "obj": line.extraction,
                "line": line,
            }
        )

    events.sort(reverse=True, key=sortFunc)

    # Scored inspections, oldest first, for the health chart.
    healthPoints = []
    for ins in sorted(pastInspections, key=lambda i: i.dt):
        score = ins.scoredHealth()
        if score is not None:
            dt = timezone.localtime(ins.dt)
            healthPoints.append(
                {
                    "t": int(dt.timestamp() * 1000),
                    "date": dt.strftime("%a %d/%m/%y"),
                    "score": score,
                }
            )

    context = {
        "col": col,
        "reportactive": "Y",
        "usrInfo": usrInfo,
        "events": events,
        "healthPoints": healthPoints,
        "honey": honeyInfo,
        "showQueen": showQueen,
        "reigns": colonyReigns(col, since=startDt) if showQueen else [],
        "period": period,
    }
    return render(request, "beedb/colReport.html", context)


@login_required
def apReportChoose(request):
    """This function allows users to create a report by apiary

    More data here in the future
    """

    usrInfo = usrCheck(request)
    apList = Apiary.objects.forReports(usrInfo["procBeek"])
    logging.debug(f"Apiary List = {apList}")
    if request.method == "POST":
        logging.debug("Post message received")
        rf = forms.ApiaryReportForm(request.POST)
        if rf.is_valid():
            # logging.debug(rf.cleaned_data)
            # logging.debug(f"Form keys = {rf.cleaned_data}")

            return HttpResponseRedirect(
                reverse(
                    "beedb:apReport",
                    args=[rf.cleaned_data["apID"], rf.cleaned_data["duration"]],
                )
            )
    # if a GET (or any other method) we'll create a blank form
    else:
        rf = forms.ApiaryReportForm()

    context = {"apList": apList, "reportactive": "Y", "usrInfo": usrInfo, "form": rf}
    return render(request, "beedb/apReportChoose.html", context)


@login_required
def apReport(request, ap_ref, duration=4):
    """This function allows users to create a report by apiary

    More data here in the future
    """

    usrInfo = usrCheck(request)
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")

    startDt, period = reportPeriod(duration)

    currCol = ap.colony_set.filter(status="C")  # type: ignore
    logging.debug(f"Current colonies {currCol}")
    otherCol = ap.colony_set.filter(status__in=["D", "A"]).filter(  # type: ignore
        lastAction__gte=startDt
    )
    soldCol = ap.colony_set.filter(status__in=["S"]).filter(  # type: ignore
        lastAction__gte=startDt
    )

    context = {
        "ap": ap,
        "reportactive": "Y",
        "usrInfo": usrInfo,
        "duration": duration,
        "period": period,
        "currCol": currCol,
        "otherCol": otherCol,
        "soldCol": soldCol,
        # Honey extracted in the report's period (card 337b).
        "honey": honey.apiaryPeriod(ap, timezone.localtime(startDt).date()),
    }

    return render(request, "beedb/apReport.html", context)


def login(request):
    if request.user.is_authenticated:
        return redirect("beedb:index")

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = auth.authenticate(username=username, password=password)

        if user is not None:
            # correct username and password login the user
            auth.login(request, user)
            return redirect("beedb:index")

        else:
            messages.error(request, "Error wrong username/password")

    return render(request, "accounts/login.html")


def logout(request):
    auth.logout(request)
    return render(request, "accounts/logout.html")


def signup(request):
    if request.user.is_authenticated:
        return redirect("beedb:index")

    if request.method == "POST":
        f = CustomUserCreationForm(request.POST)
        if f.is_valid():
            f.save(request)
            messages.success(
                request, "Account created successfully, please check your email"
            )
            return redirect("beedb:login")

    else:
        f = CustomUserCreationForm()

    return render(request, "accounts/signup.html", {"form": f})


def activate_account(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.add_message(request, messages.INFO, "Account activated. Please login.")
    else:
        messages.add_message(
            request,
            messages.INFO,
            "Link Expired. Contact admin to activate your account.",
        )

    return redirect("beedb:login")


@login_required
def feedbackIndex(request):
    if isAppAdmin(request.user):
        feedbackList = Feedback.objects.all()
    else:
        feedbackList = Feedback.objects.filter(beek=request.user)
    feedbackList = feedbackList.order_by("-createdDt")
    context = {"fbList": feedbackList, "feedbackactive": "Y"}
    return render(request, "beedb/indexFeedback.html", context)


@login_required
def userFeedbackAdd(request):
    if request.method == "POST":
        # print("Post message received")
        nf = UserFeedbackModelForm(request.POST)
        if nf.is_valid():
            fb = Feedback(
                beek=request.user,
                subject=nf.cleaned_data["subject"],
                detail=nf.cleaned_data["detail"],
                feedbackType=nf.cleaned_data["feedbackType"],
            )
            fb.save()

            return HttpResponseRedirect(reverse("beedb:fbIndex"))
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = UserFeedbackModelForm()

    context = {"form": nf}
    return render(request, "beedb/userFeedbackAdd.html", context)


@login_required
def userFeedbackView(request, fb_ref):
    fb = get_object_or_404(Feedback, pk=fb_ref)
    if fb.beek != request.user and not isAppAdmin(request.user):
        return render(request, "beedb/not_authorised.html")
    context = {"fb": fb}
    return render(request, "beedb/userFeedbackView.html", context)


@staff_required
def adminFeedbackMod(request, fb_ref):
    fb = get_object_or_404(Feedback, pk=fb_ref)

    if request.method == "POST":
        # What the beekeeper sees now; the form changes fb as it validates.
        oldStatus, oldReply = fb.status, (fb.devComment or "").strip()
        nf = AdminFeedbackModelForm(request.POST, instance=fb)
        if nf.is_valid():
            if "devComment" in nf.changed_data:
                fb.lstCommentDt = timezone.now()
            if "status" in nf.changed_data:
                fb.lstStatusDt = timezone.now()
            nf.save()
            fb.save()
            # Tell the beekeeper about a new reply or status (card 777), but
            # not about a save that changes nothing they can see.
            if fb.status != oldStatus or (fb.devComment or "").strip() != oldReply:
                emails.queueFeedbackReply(fb)

            return HttpResponseRedirect(reverse("beedb:userfbView", args=[fb.id]))  # type: ignore
    # if a GET (or any other method) we'll create a blank form
    else:
        nf = AdminFeedbackModelForm(instance=fb)

    context = {"form": nf, "fb": fb}
    return render(request, "beedb/adminFeedbackMod.html", context)
