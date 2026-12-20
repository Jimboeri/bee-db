"""Queen tracking (card 18).

Queen tracking is an option each beekeeper turns on in their Queen
preferences. Views use queensEnabled() to decide whether to show queen pages;
templates get the same answer as trackQueens from
context_processors.queen_settings.
"""


def queensEnabled(user):
    """True when this signed-in user has turned queen tracking on."""
    if not getattr(user, "is_authenticated", False):
        return False
    profile = getattr(user, "profile", None)
    return bool(profile and profile.trackQueens)


def queensOffRedirect(request):
    """Send a beekeeper who has queen tracking off to the page that turns
    it on, saying why."""
    from django.contrib import messages
    from django.http import HttpResponseRedirect
    from django.urls import reverse

    messages.info(request, "Queen tracking is off. Turn it on to see your queens.")
    return HttpResponseRedirect(reverse("beedb:queenPrefDetail"))
