"""Card 965: the background image must install what the web code imports.

The background container runs `manage.py migrate` on startup, and Django's
system checks import the URL conf and so every view. A package added to
requirements.txt but not background-requirements.txt crashes it (segno,
card 949)."""

import re
from pathlib import Path

from django.conf import settings  # type: ignore
from django.test import SimpleTestCase  # type: ignore

REPO = Path(settings.BASE_DIR).parent

# Only the web image needs these: the server, static files served by the web
# process, and dev tools.
WEB_ONLY = {"gunicorn", "whitenoise", "ruff", "coverage"}


def packages(name):
    """The package names in a requirements file, lower case, without
    versions, extras or comments."""
    names = set()
    for line in (REPO / name).read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.add(re.match(r"[A-Za-z0-9_.-]+", line).group(0).lower())
    return names


class RequirementsTests(SimpleTestCase):
    def test_background_installs_every_runtime_package(self):
        missing = (
            packages("requirements.txt")
            - WEB_ONLY
            - packages("background-requirements.txt")
        )
        self.assertEqual(
            missing,
            set(),
            "add these to background-requirements.txt, or to WEB_ONLY if "
            "nothing manage.py loads imports them",
        )

    def test_web_only_packages_are_really_in_requirements(self):
        self.assertLessEqual(WEB_ONLY, packages("requirements.txt"))
