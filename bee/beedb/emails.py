"""Emails the web app queues for the background process to send.

The web app never sends email itself: it adds a Message row, and
background.py sends it (see CLAUDE.md). Rendering lives here so the views
and demo_data (for the user guide's screenshots) make the same email.
"""

import os

from django.template.loader import render_to_string  # type: ignore

from beedb.models import Message

WEB_BASE_URL = os.getenv("BEEDB_WEB_BASE_URL", "http://beedb.west.net.nz")


def _subject(text):
    """Prefix [ENVIRONMENT], as background.sendEmail does for its emails."""
    environment = os.getenv("ENVIRONMENT", "")
    return f"[{environment}] {text}" if environment else text


def feedbackReplyHtml(fb, baseUrl=WEB_BASE_URL):
    """The email telling a beekeeper their feedback has a reply or a new
    status (card 777)."""
    return render_to_string(
        "beedb/email/feedbackReply.html", {"fb": fb, "web_base_url": baseUrl}
    )


def queueFeedbackReply(fb):
    """Queue the feedback reply email to the beekeeper who sent fb."""
    return Message.objects.create(
        beek=fb.beek,
        subject=_subject("Reply to your feedback"),
        html=feedbackReplyHtml(fb),
    )
