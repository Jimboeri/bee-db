"""Small helpers shared by the views and forms.

See docs/dev/utilities.md for how and when to use each one.
"""

import datetime
import functools
import logging

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import render
from django.utils import timezone

from .models import SizeChoice


def localMidnight(day):
    """The start of day in the project's time zone (Pacific/Auckland), as an
    aware datetime, for a form date saved in a DateTimeField (card 948).

    Saving a plain date there stores the same value, but Django logs a
    "received a naive datetime" warning each time.
    """
    return timezone.make_aware(datetime.datetime.combine(day, datetime.time.min))


def sizeChoices(inSize, inType):
    """Choices for an inspection's numbers or weight field, from the SizeChoice table.

    inSize: the colony's size (Colony.size).
    inType: "Number" or "Weight" (any letter case).

    Returns a list of (value, text) pairs, ordered by value, ready for a
    ChoiceField. The rows come from beedb/sizeChoice.json, which the
    background process loads on start-up. An empty list means no rows match.
    """
    choices = SizeChoice.objects.filter(size=inSize, type__iexact=inType).order_by(
        "value"
    )
    return [(ch.value, ch.text) for ch in choices]


def isAppAdmin(user):
    """True if the user may use the app's admin pages: staff or superusers.

    App admins can also open other beekeepers' pages read-only with
    ?beek=<user id> (see usrCheck). Safe to call with an anonymous user.
    """
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def usrCheck(request):
    """Work out whose data a read-only page should show.

    Normally that is the logged-in user. An app admin (see isAppAdmin) can
    add ?beek=<user id> to a page's address to view that beekeeper's data
    instead, read-only.

    Returns a dict:

    procBeek
        The User whose data to show. Views compare the record's owner with
        this, e.g. ``if ap.beek != usrInfo["procBeek"]: not authorised``.
    getParams
        "?beek=<id>" while viewing someone else, otherwise "". Templates add
        it to links so the admin stays on the same beekeeper.
    isOwner
        True when the page shows the logged-in user's own data. Templates
        use it to hide Add / Edit / Delete buttons from an admin who is only
        looking.

    ?beek= is ignored for normal users, and when it is not a whole number
    or names no user.

    Only use procBeek in pages that *show* data. Pages that change data
    must compare the owner with request.user, so ?beek= can never be used
    to change another beekeeper's records.
    """
    usrInfo = {"procBeek": request.user, "getParams": "", "isOwner": True}
    beekID = request.GET.get("beek", "")
    if not (isAppAdmin(request.user) and beekID.isdigit()):
        return usrInfo

    beek = User.objects.filter(id=int(beekID)).first()
    if beek and beek != request.user:
        usrInfo["procBeek"] = beek
        usrInfo["getParams"] = f"?beek={beek.id}"
        usrInfo["isOwner"] = False
        logging.debug(f"{request.user.username} viewing beekeeper {beek.username}")
    return usrInfo


def staff_required(view):
    """Decorator for app admin pages.

    Anonymous users are sent to the login page. Logged-in users who are not
    app admins (see isAppAdmin) get beedb/not_authorised.html with HTTP 403.
    """

    @functools.wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not isAppAdmin(request.user):
            return render(request, "beedb/not_authorised.html", status=403)
        return view(request, *args, **kwargs)

    return wrapper
