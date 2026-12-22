"""Card 932: HTTPS security settings in production.

Settings are read once at start-up, so production mode is checked by
running manage.py in a new process with DEBUG off.
"""

import os
import secrets
import subprocess
import sys
from pathlib import Path

from django.conf import settings  # type: ignore
from django.test import SimpleTestCase  # type: ignore

MANAGE = Path(__file__).resolve().parents[2] / "manage.py"

SHOW = (
    "from django.conf import settings as s; "
    "print(s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE, "
    "s.SECURE_SSL_REDIRECT, s.SECURE_HSTS_SECONDS)"
)


def _run(*args, **env):
    full = {**os.environ, "DJANGO_SECRET_KEY": secrets.token_urlsafe(50), **env}
    return subprocess.run(
        [sys.executable, str(MANAGE), *args],
        capture_output=True,
        text=True,
        env=full,
        cwd=MANAGE.parent,
        timeout=60,
    )


class SecuritySettingsTests(SimpleTestCase):
    def test_deploy_check_is_clean_in_production(self):
        result = _run(
            "check", "--deploy", "--fail-level", "WARNING", DJANGO_DEBUG="false"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_production_values(self):
        result = _run("shell", "-c", SHOW, DJANGO_DEBUG="false")
        self.assertEqual(result.stdout.split()[-4:], ["True", "True", "True", "3600"])

    def test_debug_is_plain_http(self):
        result = _run("shell", "-c", SHOW, DJANGO_DEBUG="true")
        self.assertEqual(result.stdout.split()[-4:], ["False", "False", "False", "0"])

    def test_environment_overrides(self):
        result = _run(
            "shell",
            "-c",
            SHOW,
            DJANGO_DEBUG="false",
            DJANGO_SECURE_SSL_REDIRECT="false",
            DJANGO_HSTS_SECONDS="31536000",
        )
        self.assertEqual(
            result.stdout.split()[-4:], ["True", "True", "False", "31536000"]
        )

    def test_tests_run_over_plain_http(self):
        # This process is `manage.py test`: no redirect to HTTPS.
        self.assertTrue(settings.TESTING)
        self.assertFalse(settings.SECURE_SSL_REDIRECT)
        self.assertEqual(settings.SECURE_HSTS_SECONDS, 0)

    def test_traefik_https_header_is_trusted(self):
        self.assertEqual(
            settings.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https")
        )
