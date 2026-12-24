"""Cards 952 and 953: the user guide served at /docs/, Help links to it,
and the GitHub Pages copy."""

import shutil
import tempfile
from pathlib import Path

import yaml  # type: ignore
from django.conf import settings  # type: ignore
from django.contrib.auth.models import User  # type: ignore
from django.test import (  # type: ignore
    RequestFactory,
    SimpleTestCase,
    TestCase,
    override_settings,
)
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


class DocsConfigTests(SimpleTestCase):
    """Card 953: the app's /docs/ is the user guide only; GitHub Pages has
    everything, with a banner pointing to the main copy."""

    REPO = Path(settings.BASE_DIR).parent

    def _config(self, name):
        class Loader(yaml.SafeLoader):
            pass

        # mkdocs.yml has tags (!ENV, !!python/name) that don't matter here.
        Loader.add_multi_constructor("", lambda loader, suffix, node: None)
        return yaml.load((self.REPO / name).read_text(), Loader=Loader)

    def test_app_copy_has_the_same_user_guide(self):
        full = self._config("mkdocs.yml")["nav"]
        app = self._config("mkdocs-app.yml")["nav"]
        userParts = [part for part in full if "Developer guide" not in part]
        self.assertEqual(app, userParts)

    def test_app_copy_leaves_out_the_developer_notes(self):
        app = self._config("mkdocs-app.yml")
        self.assertEqual(app["INHERIT"], "mkdocs.yml")
        self.assertEqual(app["exclude_docs"].split(), ["dev/", "erd.md"])

    def test_web_image_builds_the_app_copy(self):
        dockerfile = (self.REPO / "Dockerfile").read_text()
        self.assertIn("--config-file mkdocs-app.yml", dockerfile)
        self.assertIn("COPY overrides/ overrides/", dockerfile)

    def test_user_pages_dont_link_to_left_out_pages(self):
        # The app's copy has no developer pages: link to them on GitHub Pages.
        docs = self.REPO / "docs"
        for page in [docs / "index.md", *(docs / "user").glob("*.md")]:
            text = page.read_text()
            for bad in ("](dev/", "](../dev/", "](erd.md", "](../erd.md"):
                with self.subTest(page=page.name, link=bad):
                    self.assertNotIn(bad, text)

    def test_github_copy_shows_the_banner(self):
        workflow = (self.REPO / ".github/workflows/deploy-mkdocs.yml").read_text()
        self.assertIn('DOCS_SECONDARY_COPY: "true"', workflow)
        banner = (self.REPO / "overrides/main.html").read_text()
        self.assertIn("config.extra.secondary_copy", banner)

    def test_canonical_address_is_the_main_copy(self):
        site = self._config("mkdocs.yml")["site_url"]
        self.assertEqual(site, "https://beedb.west.net.nz/docs/")
