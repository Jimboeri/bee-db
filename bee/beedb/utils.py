from .models import SizeChoice
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render

import functools

import logging


def sizeChoices(inSize, inType):
    """
    Function to return a tuple to a size choice field
    """
    choices = SizeChoice.objects.filter(size=inSize).filter(type__iexact=inType)
    lChoice = []
    for ch in choices:
        lChoice.append((ch.value, ch.text))
    # logging.info(f"Choice is {lChoice}")
    return lChoice


def isAppAdmin(user):
    """Staff (and superusers) may use the app's admin pages and view others read-only."""
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def usrCheck(request):
    """
    Function to assist with visitors/super users seeing other beeks info
    """
    usrInfo = {"procBeek": request.user, "getParams": "", "isOwner": True}
    procBeek = request.user
    if isAppAdmin(request.user):  # only staff can view other beekeepers
        if "beek" in request.GET:  # if there ws a beek param in the url
            beekID = request.GET["beek"]
            beeks = User.objects.filter(id=beekID)
            if beeks:  # Does the beek exist
                usrInfo["procBeek"] = beeks[0]
                usrInfo["getParams"] = f"?beek={usrInfo['procBeek'].id}"
                usrInfo["isOwner"] = False
                logging.debug(f"Beek {procBeek.username} selected")

    return usrInfo


def staff_required(view):
    """App-admin page (see isAppAdmin): anonymous users go to login, other users are refused (403)."""

    @functools.wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not isAppAdmin(request.user):
            return render(request, "beedb/not_authorised.html", status=403)
        return view(request, *args, **kwargs)

    return wrapper
