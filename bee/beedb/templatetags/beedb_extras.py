import re

from django import template

register = template.Library()


def _nameParts(user):
    """Words to build a short name and initials from: the first and last
    names if set, otherwise the username (before any @, split on . _ - and
    spaces)."""
    names = [n for n in (user.first_name, user.last_name) if n and n.strip()]
    if names:
        return [n.strip() for n in names]
    local = (user.username or "").split("@")[0]
    return [p for p in re.split(r"[._\-\s]+", local) if p] or ["?"]


@register.filter
def initials(user):
    """One or two capital letters for the account badge (card 783),
    e.g. "SD" for Sam Demo, "J" for jim@example.com."""
    parts = _nameParts(user)
    letters = parts[0][:1] + (parts[-1][:1] if len(parts) > 1 else "")
    return letters.upper()


@register.filter
def shortName(user):
    """The name shown next to the account badge: the first name if set,
    otherwise the username before any @."""
    if user.first_name and user.first_name.strip():
        return user.first_name.strip()
    return (user.username or "").split("@")[0]
