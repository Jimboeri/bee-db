from django.shortcuts import render
from django.http import HttpResponseRedirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required

# from django.contrib.auth.forms import UserCreationForm
# from django.contrib.auth.tokens import default_token_generator
# from django.contrib import auth, messages
# from django.views import generic
from django.urls import reverse
from rest_framework.authtoken.models import Token
# from django.utils.encoding import force_bytes, force_text


from .models import Config
from .forms import (
    ProfileForm,
    InspectPreferenceModelForm,
    CommsPreferenceModelForm,
    QueenPreferenceModelForm,
)


# Create your views here.


@login_required
def profileDetail(request):
    print("Profile View profile.profileDetail")
    print(request.user.first_name)
    print(f"Beek ref {request.user.profile.bkRegistration}")

    context = {"profileactive": "Y", "beek": request.user}
    # context["jim"] = "Hello Jim"
    return render(request, "beedb/profile/profile.html", context)


@login_required
def profileMod(request):
    if request.method == "POST":
        # print("Post message received")
        nf = ProfileForm(request.POST)
        if nf.is_valid():
            request.user.first_name = nf.cleaned_data["firstName"]
            request.user.last_name = nf.cleaned_data["surName"]
            request.user.profile.phoneNumber = nf.cleaned_data["phoneNumber"]
            request.user.profile.bkRegistration = nf.cleaned_data["bkRegistration"]
            request.user.profile.address = nf.cleaned_data["address"]
            request.user.email = nf.cleaned_data["email"]
            request.user.save()
            request.user.profile.save()
            return HttpResponseRedirect(reverse("beedb:profileDetail"))
    else:
        nf = ProfileForm(
            initial={
                "firstName": request.user.first_name,
                "surName": request.user.last_name,
                "phoneNumber": request.user.profile.phoneNumber,
                "bkRegistration": request.user.profile.bkRegistration,
                "address": request.user.profile.address,
                "email": request.user.email,
            }
        )
    context = {"form": nf}
    return render(request, "beedb/profile/profileMod.html", context)


@login_required
def inspectPrefDetail(request):
    """Inspection preferences: shown and changed on one page (card 511)."""
    if request.method == "POST":
        nf = InspectPreferenceModelForm(request.POST, instance=request.user.profile)
        if nf.is_valid():
            nf.save()
            messages.success(request, "Inspection preferences saved.")
            return HttpResponseRedirect(reverse("beedb:inspectPrefDetail"))
    else:
        nf = InspectPreferenceModelForm(instance=request.user.profile)

    context = {"form": nf, "beek": request.user}
    return render(request, "beedb/profile/inspectPref.html", context)


@login_required
def inspectPrefMod(request):
    """Old edit address: the preferences page is now the form itself."""
    return HttpResponseRedirect(reverse("beedb:inspectPrefDetail"))


WEEKDAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


def _weeklySchedule():
    """When the weekly summary goes out, from the background's Config rows
    (see background.check_config): day name and hour, e.g. ("Friday", 8)."""
    day = Config.objects.filter(key="commsWeeklyDay").first()
    hour = Config.objects.filter(key="lstWeekly").first()
    dayNo = int(day.configValue) if day and day.configValue is not None else 4
    hourNo = int(hour.configValue) if hour and hour.configValue is not None else 8
    return WEEKDAYS[dayNo % 7], hourNo


@login_required
def commsPrefDetail(request):
    """Communication preferences: shown and changed on one page (card 511)."""
    if request.method == "POST":
        nf = CommsPreferenceModelForm(request.POST, instance=request.user.profile)
        if nf.is_valid():
            nf.save()
            messages.success(request, "Communication preferences saved.")
            return HttpResponseRedirect(reverse("beedb:commsPrefDetail"))
    else:
        nf = CommsPreferenceModelForm(instance=request.user.profile)

    weeklyDay, weeklyHour = _weeklySchedule()
    context = {
        "form": nf,
        "beek": request.user,
        "weeklyDay": weeklyDay,
        "weeklyHour": weeklyHour,
    }
    return render(request, "beedb/profile/commsPref.html", context)


@login_required
def commsPrefMod(request):
    """Old edit address: the preferences page is now the form itself."""
    return HttpResponseRedirect(reverse("beedb:commsPrefDetail"))


@login_required
def queenPrefDetail(request):
    """Queen preferences (card 18): queen tracking is off until the
    beekeeper turns it on here. Turning it off keeps their queen records."""
    if request.method == "POST":
        nf = QueenPreferenceModelForm(request.POST, instance=request.user.profile)
        if nf.is_valid():
            nf.save()
            messages.success(request, "Queen preferences saved.")
            return HttpResponseRedirect(reverse("beedb:queenPrefDetail"))
    else:
        nf = QueenPreferenceModelForm(instance=request.user.profile)

    context = {"form": nf, "beek": request.user}
    return render(request, "beedb/profile/queenPref.html", context)


@login_required
def apiAccess(request):
    """Card 141: create, replace or remove the beekeeper's API key.

    POST action=create (also replaces an existing key) or action=remove.
    A replaced or removed key stops working at once."""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            Token.objects.filter(user=request.user).delete()
            Token.objects.create(user=request.user)
            messages.success(request, "New API key made. Any old key no longer works.")
        elif action == "remove":
            Token.objects.filter(user=request.user).delete()
            messages.success(request, "API key removed.")
        return HttpResponseRedirect(reverse("beedb:apiAccess"))

    context = {
        "beek": request.user,
        "token": Token.objects.filter(user=request.user).first(),
        "apiUrl": request.build_absolute_uri(reverse("beedb:api-summary")),
    }
    return render(request, "beedb/profile/apiAccess.html", context)
