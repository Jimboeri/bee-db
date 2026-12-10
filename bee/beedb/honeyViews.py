"""Honey extraction pages (card 337): record from an apiary or a colony,
view, change and delete, and the honey report."""

from django.contrib.auth.decorators import login_required  # type: ignore
from django.http import Http404, HttpResponseRedirect  # type: ignore
from django.shortcuts import get_object_or_404, render  # type: ignore
from django.urls import reverse  # type: ignore

from . import honey
from .forms import ExtractionForm
from .models import Apiary, Colony, Extraction
from .utils import usrCheck

NOT_AUTHORISED = "beedb/not_authorised.html"


def _currentColonies(ap):
    return ap.colony_set.filter(status="C").order_by("colonyID")  # type: ignore


@login_required
def exAdd(request, ap_ref):
    """Record honey extracted from some or all of an apiary's colonies."""
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != request.user:
        return render(request, NOT_AUTHORISED)
    returnUrl = reverse("beedb:apDetail", args=[ap.id])  # type: ignore
    colonies = _currentColonies(ap)
    if request.method == "POST":
        form = ExtractionForm(request.POST, colonies=colonies)
        form.instance.apiary = ap
        if form.is_valid():
            form.save()
            return HttpResponseRedirect(returnUrl)
    else:
        form = ExtractionForm(colonies=colonies)
    context = {
        "form": form,
        "ap": ap,
        "heading": "Record honey extraction",
        "actionUrl": reverse("beedb:exAdd", args=[ap.id]),  # type: ignore
        "returnUrl": returnUrl,
        "noColonies": not colonies,
    }
    return render(request, "beedb/exForm.html", context)


@login_required
def colExAdd(request, col_ref):
    """Record honey extracted from one colony, weighed on its own."""
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, NOT_AUTHORISED)
    returnUrl = reverse("beedb:colDetail", args=[col.id])  # type: ignore
    if request.method == "POST":
        form = ExtractionForm(request.POST, colonies=[col], single=True)
        form.instance.apiary = col.apiary
        if form.is_valid():
            form.save()
            return HttpResponseRedirect(returnUrl)
    else:
        form = ExtractionForm(colonies=[col], single=True)
    context = {
        "form": form,
        "ap": col.apiary,
        "col": col,
        "heading": "Record honey extraction",
        "actionUrl": reverse("beedb:colExAdd", args=[col.id]),  # type: ignore
        "returnUrl": returnUrl,
    }
    return render(request, "beedb/exForm.html", context)


@login_required
def exDetail(request, ex_ref):
    usrInfo = usrCheck(request)
    ex = get_object_or_404(Extraction, pk=ex_ref)
    if ex.apiary.beek != usrInfo["procBeek"]:
        return render(request, NOT_AUTHORISED)
    context = {
        "ex": ex,
        "lines": ex.lines.select_related("colony"),  # type: ignore
        "usrInfo": usrInfo,
    }
    return render(request, "beedb/exDetail.html", context)


@login_required
def exMod(request, ex_ref):
    ex = get_object_or_404(Extraction, pk=ex_ref)
    ap = ex.apiary
    if ap.beek != request.user:
        return render(request, NOT_AUTHORISED)
    # The apiary's current colonies, plus any colony already in the
    # extraction that has since died, moved or been sold.
    colonies = list(_currentColonies(ap))
    for col in ex.colonies():
        if col not in colonies:
            colonies.append(col)
    colonies.sort(key=lambda c: c.colonyID)
    returnUrl = reverse("beedb:exDetail", args=[ex.id])  # type: ignore
    if request.method == "POST":
        form = ExtractionForm(request.POST, instance=ex, colonies=colonies)
        if form.is_valid():
            form.save()
            return HttpResponseRedirect(returnUrl)
    else:
        form = ExtractionForm(instance=ex, colonies=colonies)
    context = {
        "form": form,
        "ap": ap,
        "ex": ex,
        "heading": "Change honey extraction",
        "actionUrl": reverse("beedb:exMod", args=[ex.id]),  # type: ignore
        "returnUrl": returnUrl,
    }
    return render(request, "beedb/exForm.html", context)


@login_required
def exDel(request, ex_ref):
    ex = get_object_or_404(Extraction, pk=ex_ref)
    if ex.apiary.beek != request.user:
        return render(request, NOT_AUTHORISED)
    if request.method == "POST":
        ap = ex.apiary
        ex.delete()
        return HttpResponseRedirect(reverse("beedb:apDetail", args=[ap.id]))  # type: ignore
    return render(request, "beedb/exDelete.html", {"ex": ex})


@login_required
def honeyReport(request):
    """Honey from all the beekeeper's apiaries over the last 5 seasons
    (card 337c)."""
    usrInfo = usrCheck(request)
    report = honey.honeyReport(usrInfo["procBeek"])
    chart = [{"label": s["label"], "kg": float(s["kg"])} for s in report["seasons"]]
    context = {
        "report": report,
        "chart": chart,
        "hasHoney": report["kg"] > 0,
        "usrInfo": usrInfo,
        "reportactive": "Y",
    }
    return render(request, "beedb/honeyReport.html", context)


@login_required
def honeyApSeason(request, ap_ref, year):
    """One apiary's extractions in one season, from the honey report."""
    usrInfo = usrCheck(request)
    ap = get_object_or_404(Apiary, pk=ap_ref)
    if ap.beek != usrInfo["procBeek"]:
        return render(request, NOT_AUTHORISED)
    if not 1900 <= year <= 2999:
        raise Http404("No such season")
    context = {
        "ap": ap,
        "season": honey.apiaryHoneySeason(ap, year),
        "usrInfo": usrInfo,
        "reportactive": "Y",
    }
    return render(request, "beedb/honeyApSeason.html", context)
