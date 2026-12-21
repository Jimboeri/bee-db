from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import honey, seasons
from .models import Apiary, Colony, Diary, Extraction, Queen, TreatmentType
from .serializers import (
    TreatmentTypeDetail,
    TreatmentTypeView,
    apiaryData,
    colonyData,
    extractionData,
    honeyReportData,
    queenData,
)


@api_view(["GET"])
def treatmentType_list(request):
    """
    List all TreatmentTypes
    """
    if request.user.is_authenticated:
        if request.method == "GET":
            treatmentTypes = TreatmentType.objects.all()
            serializer = TreatmentTypeView(treatmentTypes, many=True)
            return Response(serializer.data)

    return HttpResponseRedirect(reverse("beedb:login"))


@api_view(["GET"])
def treatmentType_view(request, treatType_ref):
    """
    view a TreatmentType details
    """
    if request.user.is_authenticated:
        if request.method == "GET":
            treatmentType = TreatmentType.objects.filter(id=treatType_ref)
            serializer = TreatmentTypeDetail(treatmentType, many=True)
            if treatmentType:
                # It exists
                return Response(serializer.data)
            else:
                # (serializer.errors here raised an error: a server error.)
                return Response(
                    {"detail": "No treatment type with that id."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

    return HttpResponseRedirect(reverse("beedb:login"))


@api_view(["GET"])
def treatmentType_byName(request):
    """
    view a TreatmentType details
    """
    if request.user.is_authenticated:
        if request.method == "GET":
            params = request.GET
            if "name" in params:
                treatmentType = TreatmentType.objects.filter(name=params["name"])
                serializer = TreatmentTypeDetail(treatmentType, many=True)
                return Response(serializer.data)
            # Logged in but no name given: say so, don't send them to login.
            return Response(
                {"detail": "The 'name' query parameter is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
            # if treatmentType:
            # It exists
            #    return Response(serializer.data)
            # else:
            #    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    return HttpResponseRedirect(reverse("beedb:login"))


# ----------------------------------------------------------------------
# Card 141: read-only API for the signed-in beekeeper's own data.
#
# Sign in with an API key ("Authorization: Token <key>", made on the
# profile's API access page) or a browser session. Only GET is allowed,
# and only the caller's own records are ever returned: anyone else's id
# answers 404, the same as an id that doesn't exist.
# ----------------------------------------------------------------------

_API_AUTH = [TokenAuthentication, SessionAuthentication]


def _ownApiaries(user):
    return Apiary.objects.filter(beek=user).order_by("status", "apiaryID")


def _ownColonies(user):
    return Colony.objects.filter(apiary__beek=user).select_related("apiary")


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiSummary(request):
    """Who the key belongs to, today's season and inspection cycle, and
    counts, with links to the other endpoints."""
    user = request.user
    first = _ownApiaries(user).first()
    season = seasons.seasonCheck(first.latitude if first else -1, timezone.now())
    colonies = _ownColonies(user).filter(status="C")
    thisSeason = honey.honeyReport(user, count=1)["seasons"][0]
    return Response(
        {
            "username": user.username,
            "firstName": user.first_name,
            "lastName": user.last_name,
            "email": user.email,
            "season": seasons.SEASON_NAMES[season],
            "inspectionCycleDays": seasons.currentInspectionCycle(user),
            "weeklySummaryEmail": user.profile.commsWeeklySummary,
            "currentApiaryCount": _ownApiaries(user).filter(status="C").count(),
            "currentColonyCount": colonies.count(),
            "openReminderCount": Diary.objects.filter(
                beek=user, completed=False
            ).count(),
            "apiariesUrl": request.build_absolute_uri(reverse("beedb:api-apiary-list")),
            "coloniesUrl": request.build_absolute_uri(reverse("beedb:api-colony-list")),
            # Honey from all apiaries this season (card 782).
            "honeyThisSeason": {
                "season": thisSeason["label"],
                "seasonStart": thisSeason["start"].isoformat(),
                "seasonEnd": thisSeason["last"].isoformat(),
                "kg": float(thisSeason["kg"]),
            },
            "extractionsUrl": request.build_absolute_uri(
                reverse("beedb:api-extraction-list")
            ),
            "honeyUrl": request.build_absolute_uri(reverse("beedb:api-honey")),
            # Queens (card 923): returned whatever the tracking setting.
            "trackQueens": user.profile.trackQueens,
            "queenReplaceYears": user.profile.queenReplaceYears,
            "currentQueenCount": _ownQueens(user)
            .filter(status__in=Queen.CURRENT_STATUSES)
            .count(),
            "queensUrl": request.build_absolute_uri(reverse("beedb:api-queen-list")),
            "generated": timezone.now().isoformat(),
        }
    )


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiApiaryList(request):
    """All the beekeeper's apiaries, current first, with current colonies."""
    cycle = seasons.currentInspectionCycle(request.user)
    return Response(
        [apiaryData(request, ap, cycle) for ap in _ownApiaries(request.user)]
    )


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiApiaryDetail(request, ap_ref):
    """One apiary with past colonies, open reminders and photos."""
    ap = get_object_or_404(_ownApiaries(request.user), pk=ap_ref)
    cycle = seasons.currentInspectionCycle(request.user)
    return Response(apiaryData(request, ap, cycle, detail=True))


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiColonyList(request):
    """Current colonies; ?status=all includes dead, sold and combined ones."""
    cols = _ownColonies(request.user).order_by("apiary__apiaryID", "colonyID")
    if request.GET.get("status") != "all":
        cols = cols.filter(status="C")
    cycle = seasons.currentInspectionCycle(request.user)
    return Response([colonyData(request, c, cycle) for c in cols])


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiColonyDetail(request, col_ref):
    """One colony with its last inspection, a year of inspections, open
    reminders, treatments in place and photos."""
    col = get_object_or_404(_ownColonies(request.user), pk=col_ref)
    cycle = seasons.currentInspectionCycle(request.user)
    return Response(colonyData(request, col, cycle, detail=True))


# --- Honey extraction (card 782) ----------------------------------------


def _ownExtractions(user):
    return (
        Extraction.objects.filter(apiary__beek=user)
        .select_related("apiary")
        .prefetch_related("lines__colony")
    )


def _intParam(request, name):
    """An optional whole-number query parameter. Raises ValueError if it
    is there but isn't a whole number."""
    value = request.GET.get(name)
    return None if value in (None, "") else int(value)


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiExtractionList(request):
    """Honey extractions, newest first. Filters: ?apiary=<id>,
    ?colony=<id>, ?season=<year the season starts>."""
    try:
        apiaryId = _intParam(request, "apiary")
        colonyId = _intParam(request, "colony")
        seasonYear = _intParam(request, "season")
        if seasonYear is not None and not 1900 <= seasonYear <= 2999:
            raise ValueError
    except ValueError:
        return Response(
            {"detail": "apiary, colony and season must be whole numbers."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    exs = _ownExtractions(request.user)
    if apiaryId is not None:
        exs = exs.filter(apiary_id=apiaryId)
    if colonyId is not None:
        exs = exs.filter(lines__colony_id=colonyId)
    if seasonYear is not None:
        # Split the same way as the honey report: the first apiary's season.
        season = seasons.honeySeasonFor(seasons.homeLatitude(request.user), seasonYear)
        exs = exs.filter(dt__gte=season["start"], dt__lt=season["end"])
    return Response([extractionData(request, ex) for ex in exs])


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiExtractionDetail(request, ex_ref):
    """One honey extraction."""
    ex = get_object_or_404(_ownExtractions(request.user), pk=ex_ref)
    return Response(extractionData(request, ex))


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiHoney(request):
    """The honey report: kg per season by apiary and by honey type, for the
    last ?seasons=N seasons (default 5, at most 20)."""
    try:
        count = _intParam(request, "seasons")
        count = 5 if count is None else count
        if not 1 <= count <= 20:
            raise ValueError
    except ValueError:
        return Response(
            {"detail": "seasons must be a whole number from 1 to 20."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response(
        honeyReportData(request, honey.honeyReport(request.user, count=count))
    )


# --- Queens (card 923) --------------------------------------------------
# Returned whatever the beekeeper's queen tracking setting (decided on
# card 923): the data is theirs, and an API user may track queens
# elsewhere.


def _ownQueens(user):
    return Queen.objects.filter(beek=user).select_related(
        "beek__profile", "colony", "mother"
    )


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiQueenList(request):
    """Current queens (laying, virgin or caged); ?status=all includes dead,
    missing, replaced, superseded and sold ones. Newest first."""
    queens = _ownQueens(request.user).order_by("-year", "ref")
    if request.GET.get("status") != "all":
        queens = queens.filter(status__in=Queen.CURRENT_STATUSES)
    return Response([queenData(request, q) for q in queens])


@api_view(["GET"])
@authentication_classes(_API_AUTH)
@permission_classes([IsAuthenticated])
def apiQueenDetail(request, queen_ref):
    """One queen, with the colonies she has headed and her daughters."""
    q = get_object_or_404(_ownQueens(request.user), pk=queen_ref)
    return Response(queenData(request, q, detail=True))
