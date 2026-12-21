"""Queen register pages (card 915, part of card 18): list, add, change and
view a beekeeper's queens.

Queen pages are the owner's own: another beekeeper is not authorised, and
an owner with queen tracking off is sent to their Queen preferences."""

from django.contrib.auth.decorators import login_required  # type: ignore
from django.http import HttpResponseRedirect  # type: ignore
from django.shortcuts import get_object_or_404, render  # type: ignore
from django.urls import reverse  # type: ignore

from .forms import QueenForm, QueenIntroduceForm
from .models import Colony, Queen
from .queens import (
    REMINDERS,
    addQueenReminder,
    currentQueen,
    introduceQueen,
    queensEnabled,
    queenReigns,
    queensOffRedirect,
    reminderDays,
    setQueenStatus,
)

NOT_AUTHORISED = "beedb/not_authorised.html"


@login_required
def queenList(request):
    """The beekeeper's queens: current ones, or all with ?show=all."""
    if not queensEnabled(request.user):
        return queensOffRedirect(request)
    showAll = request.GET.get("show") == "all"
    queens = Queen.objects.filter(beek=request.user).select_related(
        "colony", "colony__apiary"
    )
    if not showAll:
        queens = queens.filter(status__in=Queen.CURRENT_STATUSES)
    context = {"queens": queens, "showAll": showAll, "queenactive": "Y"}
    return render(request, "beedb/queenList.html", context)


@login_required
def queenAdd(request):
    if not queensEnabled(request.user):
        return queensOffRedirect(request)
    if request.method == "POST":
        form = QueenForm(request.POST, beek=request.user)
        form.instance.beek = request.user
        if form.is_valid():
            queen = form.save()
            return HttpResponseRedirect(reverse("beedb:queenDetail", args=[queen.id]))  # type: ignore
    else:
        form = QueenForm(beek=request.user)
    context = {
        "form": form,
        "heading": "Add a queen",
        "actionUrl": reverse("beedb:queenAdd"),
        "returnUrl": reverse("beedb:queenList"),
        "queenactive": "Y",
    }
    return render(request, "beedb/queenForm.html", context)


@login_required
def queenDetail(request, queen_ref):
    queen = get_object_or_404(Queen, pk=queen_ref)
    if queen.beek != request.user:
        return render(request, NOT_AUTHORISED)
    if not queensEnabled(request.user):
        return queensOffRedirect(request)
    context = {
        "queen": queen,
        "daughters": queen.daughters.all(),  # type: ignore
        "reigns": queenReigns(queen),
        "queenactive": "Y",
    }
    return render(request, "beedb/queenDetail.html", context)


@login_required
def queenMod(request, queen_ref):
    queen = get_object_or_404(Queen, pk=queen_ref)
    if queen.beek != request.user:
        return render(request, NOT_AUTHORISED)
    if not queensEnabled(request.user):
        return queensOffRedirect(request)
    oldStatus = queen.status
    if request.method == "POST":
        form = QueenForm(request.POST, instance=queen, beek=request.user)
        if form.is_valid():
            queen = form.save(commit=False)
            # The status goes through setQueenStatus so her colony and the
            # history follow it.
            newStatus = queen.status
            queen.status = oldStatus
            setQueenStatus(request.user, queen, newStatus)
            return HttpResponseRedirect(reverse("beedb:queenDetail", args=[queen.id]))  # type: ignore
    else:
        form = QueenForm(instance=queen, beek=request.user)
    context = {
        "form": form,
        "queen": queen,
        "heading": f"Change queen {queen.ref}",
        "actionUrl": reverse("beedb:queenMod", args=[queen.id]),  # type: ignore
        "returnUrl": reverse("beedb:queenDetail", args=[queen.id]),  # type: ignore
        "queenactive": "Y",
    }
    return render(request, "beedb/queenForm.html", context)


@login_required
def colQueen(request, col_ref):
    """Introduce a queen to a colony, or replace its queen (card 916)."""
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != request.user:
        return render(request, NOT_AUTHORISED)
    if not queensEnabled(request.user):
        return queensOffRedirect(request)
    colUrl = reverse("beedb:colDetail", args=[col.id])  # type: ignore
    if col.status != "C":
        # Only current colonies get a new queen.
        return HttpResponseRedirect(colUrl)
    current = currentQueen(col)
    if request.method == "POST":
        form = QueenIntroduceForm(request.POST, beek=request.user, current=current)
        if form.is_valid():
            queen = form.queen()
            arrival = form.cleaned_data["arrival"]
            when = form.introducedAt()
            introduceQueen(
                request.user,
                col,
                queen,
                arrival,
                when,
                form.cleaned_data.get("oldStatus") or "R",
            )
            if form.cleaned_data["addReminder"]:
                # Shown in the colony page's reminders.
                addQueenReminder(request.user, col, queen, arrival, when)
            return HttpResponseRedirect(colUrl)
    else:
        form = QueenIntroduceForm(beek=request.user, current=current)
    context = {
        "form": form,
        "col": col,
        "current": current,
        "heading": "Replace queen" if current else "Introduce a queen",
        "returnUrl": colUrl,
        "reminderDays": {k: reminderDays(k) for k in REMINDERS},
    }
    return render(request, "beedb/colQueen.html", context)
