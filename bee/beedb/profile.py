from django.contrib.auth.models import User
from django.core import signing
from django.db.models import Q
from django.shortcuts import redirect, render
from django.http import HttpResponseRedirect
from django.template.loader import render_to_string
from django.contrib import messages
from django.contrib.auth.decorators import login_required

# from django.contrib.auth.forms import UserCreationForm
# from django.contrib.auth.tokens import default_token_generator
# from django.contrib import auth, messages
# from django.views import generic
from django.urls import reverse
from rest_framework.authtoken.models import Token
# from django.utils.encoding import force_bytes, force_text


from .models import Config, Message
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
        nf = ProfileForm(request.POST, user=request.user)
        if nf.is_valid():
            request.user.first_name = nf.cleaned_data["firstName"]
            request.user.last_name = nf.cleaned_data["surName"]
            request.user.profile.phoneNumber = nf.cleaned_data["phoneNumber"]
            request.user.profile.bkRegistration = nf.cleaned_data["bkRegistration"]
            request.user.profile.address = nf.cleaned_data["address"]
            request.user.save()
            request.user.profile.save()
            newEmail = nf.cleaned_data["email"]
            follows = signInFollowsEmail(request.user)
            # Also when only an email-style sign-in name differs (an email
            # changed before card 778): confirming brings the two into line.
            if newEmail != request.user.email or (
                follows and newEmail != request.user.username
            ):
                _askToConfirmEmail(request, newEmail)
                what = (
                    "Your email address and sign-in name change"
                    if follows
                    else "Your email address changes"
                )
                messages.info(
                    request,
                    f"We've emailed a link to {newEmail}. {what} to it when you "
                    f"click the link (within {EMAIL_CHANGE_DAYS} days). Until "
                    "then, nothing changes.",
                )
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


# Changing the email address (card 778). The username is the sign-in name,
# set to the email address at sign-up, so the two change together, and only
# once the beekeeper clicks a link sent to the new address. The link is a
# signed token: nothing is stored until then.
EMAIL_CHANGE_SALT = "beedb.profile.emailChange"
EMAIL_CHANGE_DAYS = 3


def signInFollowsEmail(user):
    """True when the sign-in name is an email address, as every sign-up
    makes it, so it changes with the email. A name like "jim" (an admin
    made with createsuperuser) is left alone."""
    return "@" in user.username


def _askToConfirmEmail(request, newEmail):
    """Email a confirmation link to newEmail, and tell the current address."""
    user = request.user
    token = signing.dumps(
        {"u": user.pk, "old": user.email, "new": newEmail}, salt=EMAIL_CHANGE_SALT
    )
    context = {
        "beek": user,
        "newEmail": newEmail,
        "link": request.build_absolute_uri(reverse("beedb:confirmEmail", args=[token])),
        "days": EMAIL_CHANGE_DAYS,
        "signInFollows": signInFollowsEmail(user),
    }
    Message.objects.create(
        beek=user,
        toEmail=newEmail,
        subject="Confirm your new email address for the Bee database",
        body=render_to_string("accounts/email/email_change_confirm.txt", context),
        html=render_to_string("accounts/email/email_change_confirm.html", context),
    )
    if user.email and user.email != newEmail:
        Message.objects.create(
            beek=user,
            subject="Your Bee database email address is being changed",
            body=render_to_string("accounts/email/email_change_notice.txt", context),
            html=render_to_string("accounts/email/email_change_notice.html", context),
        )


def confirmEmail(request, token):
    """The link from _askToConfirmEmail: make the new address the email and
    sign-in name. Works signed out too (the link is often opened on a phone);
    the signed token is the proof. Refused if it has expired, the email has
    changed since, or the address is now someone else's."""
    expired = (
        "That link has expired or has already been used. Change your email "
        "address on your profile again to get a new one."
    )
    try:
        data = signing.loads(
            token, salt=EMAIL_CHANGE_SALT, max_age=EMAIL_CHANGE_DAYS * 24 * 3600
        )
        user = User.objects.get(pk=data["u"], is_active=True)
    except (signing.BadSignature, KeyError, TypeError, User.DoesNotExist):
        messages.error(request, expired)
        return redirect(
            "beedb:profileDetail" if request.user.is_authenticated else "beedb:login"
        )

    if request.user.is_authenticated and request.user != user:
        messages.error(request, "That link is for another account.")
        return redirect("beedb:profileDetail")
    if user.email != data["old"]:
        messages.error(request, expired)
    elif (
        User.objects.exclude(pk=user.pk)
        .filter(Q(username__iexact=data["new"]) | Q(email__iexact=data["new"]))
        .exists()
    ):
        messages.error(
            request,
            f"{data['new']} is now used by another account, so it can't be yours.",
        )
    else:
        user.email = data["new"]
        if signInFollowsEmail(user):
            user.username = data["new"]
            note = "Sign in with it from now on."
        else:
            note = f"You still sign in as {user.username}."
        user.save(update_fields=["email", "username"])
        messages.success(request, f"Your email address is now {user.email}. {note}")
    return redirect(
        "beedb:profileDetail" if request.user.is_authenticated else "beedb:login"
    )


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
