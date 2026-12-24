"""Card 952: the user guide served at /docs/, and Help links to it."""

import shutil
import tempfile
from pathlib import Path

from django.contrib.auth.models import User  # type: ignore
from django.test import RequestFactory, TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from whitenoise.middleware import WhiteNoiseMiddleware  # type: ignore

FALLBACK = "https://jimboeri.github.io/bee-db/"
MISSING = "/nonexistent/bee-db-docs"


class DocsTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("docs_beek@example.com")

    def setUp(self):
        # A small built guide, as the web image has in bee/public/docs/.
        self.public = Path(tempfile.mkdtemp())
        guide = self.public / "docs"
        (guide / "user" / "register").mkdir(parents=True)
        (guide / "index.html").write_text("<h1>Guide home</h1>")
        (guide / "user" / "register" / "index.html").write_text("<h1>Registering</h1>")
        self.addCleanup(shutil.rmtree, self.public, ignore_errors=True)

    def _whitenoise(self, path):
        """What the site's WhiteNoise set-up does with path."""
        with override_settings(
            WHITENOISE_ROOT=str(self.public), WHITENOISE_AUTOREFRESH=False
        ):
            wn = WhiteNoiseMiddleware(lambda request: None)
            return wn(RequestFactory().get(path))

    def test_urls(self):
        self.assertEqual(reverse("docs"), "/docs/")
        self.assertEqual(
            reverse("docsPage", args=["user/register/"]), "/docs/user/register/"
        )

    def test_guide_home_is_served(self):
        resp = self._whitenoise("/docs/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Guide home", b"".join(resp.streaming_content))

    def test_guide_page_is_served(self):
        resp = self._whitenoise("/docs/user/register/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Registering", b"".join(resp.streaming_content))

    def test_folder_without_slash_redirects(self):
        resp = self._whitenoise("/docs/user/register")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], "register/")  # relative: any host

    def test_app_pages_are_not_taken(self):
        self.assertIsNone(self._whitenoise("/beedb/"))

    @override_settings(DOCS_ROOT=MISSING, DOCS_FALLBACK_URL=FALLBACK)
    def test_unbuilt_guide_sends_you_to_github_pages(self):
        resp = self.client.get("/docs/")
        self.assertRedirects(resp, FALLBACK, fetch_redirect_response=False)
        resp = self.client.get("/docs/user/register/")
        self.assertRedirects(
            resp, FALLBACK + "user/register/", fetch_redirect_response=False
        )

    def test_missing_page_in_a_built_guide_is_404(self):
        with override_settings(DOCS_ROOT=str(self.public / "docs")):
            resp = self.client.get("/docs/no-such-page/")
        self.assertEqual(resp.status_code, 404)

    def test_help_in_the_menu_signed_in(self):
        self.client.force_login(self.beek)
        resp = self.client.get(reverse("beedb:index"))
        self.assertContains(resp, 'href="/docs/" id="nav_help">Help</a>')

    def test_help_in_the_menu_signed_out(self):
        resp = self.client.get(reverse("beedb:login"))
        self.assertContains(resp, 'href="/docs/" id="nav_help">Help</a>')
        self.assertContains(resp, 'href="/docs/user/register/">Help with signing in')

    def test_landing_guide_button(self):
        self.assertContains(self.client.get("/"), 'href="/docs/" id="landing_guide"')

    def test_docs_are_public(self):
        # The guide needs no sign-in: it's for people deciding to join.
        with override_settings(DOCS_ROOT=MISSING):
            resp = self.client.get("/docs/")
        self.assertNotIn("/login", resp["Location"])
