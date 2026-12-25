"""Cards 952, 953 and 954: the user guide served at /docs/, Help links to it,
the GitHub Pages copy, and the Zensical build."""

import re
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
REPO = Path(settings.BASE_DIR).parent


def mkdocsConfig(name):
    """A docs config file, read as plain YAML."""

    class Loader(yaml.SafeLoader):
        pass

    # mkdocs.yml has tags (!ENV, !!python/name) that don't matter here.
    Loader.add_multi_constructor("", lambda loader, suffix, node: None)
    return yaml.load((REPO / name).read_text(), Loader=Loader)


MISSING = "/nonexistent/bee-db-docs"
# The menu's Help link opens the guide in a new tab (card 966).
NAV_HELP = 'href="/docs/" id="nav_help" target="_blank" rel="noopener">Help'
TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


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
        # The test client's WhiteNoise serves an empty folder, so a guide
        # built in dev's bee/public/docs/ doesn't answer for the view.
        empty = self.public / "empty"
        empty.mkdir()
        self.enterContext(override_settings(WHITENOISE_ROOT=str(empty)))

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
        self.assertContains(resp, NAV_HELP)

    def test_help_in_the_menu_signed_out(self):
        resp = self.client.get(reverse("beedb:login"))
        self.assertContains(resp, NAV_HELP)
        self.assertContains(
            resp, 'href="/docs/user/register/" target="_blank" rel="noopener">'
        )

    def test_landing_guide_button(self):
        self.assertContains(
            self.client.get("/"),
            'href="/docs/" id="landing_guide" target="_blank" rel="noopener"',
        )

    def test_docs_are_public(self):
        # The guide needs no sign-in: it's for people deciding to join.
        with override_settings(DOCS_ROOT=MISSING):
            resp = self.client.get("/docs/")
        self.assertNotIn("/login", resp["Location"])


class GuideLinkTests(SimpleTestCase):
    def test_every_guide_link_opens_a_new_tab(self):
        # A link from the app into the guide keeps the page (and any
        # half-filled form) open (card 966).
        links = []
        for path in TEMPLATES.rglob("*.html"):
            for tag in re.findall(r"<a [^>]*>", path.read_text()):
                if re.search(r"url '(docs|docsPage)'|guideUrl", tag):
                    links.append((path.name, tag))
        self.assertGreaterEqual(len(links), 7)
        for name, tag in links:
            with self.subTest(template=name, tag=tag):
                self.assertIn('target="_blank" rel="noopener"', tag)


class DocsConfigTests(SimpleTestCase):
    """Card 953: the app's /docs/ is the user guide only; GitHub Pages has
    everything, with a banner pointing to the main copy."""

    REPO = Path(settings.BASE_DIR).parent

    def _config(self, name):
        return mkdocsConfig(name)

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


class ZensicalBuildTests(SimpleTestCase):
    """Card 954: the docs are built with Zensical, which reads mkdocs.yml."""

    REPO = Path(settings.BASE_DIR).parent

    def _nav_pages(self, nav):
        pages = []
        for item in nav:
            value = next(iter(item.values())) if isinstance(item, dict) else item
            if isinstance(value, list):
                pages += self._nav_pages(value)
            else:
                pages.append(value)
        return pages

    def _config(self, name):
        return mkdocsConfig(name)

    def test_every_page_is_in_the_nav(self):
        # MkDocs warned about pages left out of nav; Zensical doesn't.
        docs = self.REPO / "docs"
        pages = {p.relative_to(docs).as_posix() for p in docs.rglob("*.md")}
        self.assertEqual(set(self._nav_pages(self._config("mkdocs.yml")["nav"])), pages)

    def test_app_copy_nav_has_every_user_page(self):
        docs = self.REPO / "docs"
        user = {"index.md"} | {
            p.relative_to(docs).as_posix() for p in (docs / "user").glob("*.md")
        }
        self.assertEqual(
            set(self._nav_pages(self._config("mkdocs-app.yml")["nav"])), user
        )

    def test_image_and_workflow_use_the_same_zensical(self):
        dockerfile = (self.REPO / "Dockerfile").read_text()
        workflow = (self.REPO / ".github/workflows/deploy-mkdocs.yml").read_text()
        pin = re.compile(r'"zensical==([0-9.]+)"')
        inImage = pin.findall(dockerfile)
        self.assertEqual(len(inImage), 1, "the Dockerfile pins one Zensical version")
        self.assertEqual(pin.findall(workflow), inImage)
        self.assertNotIn("mkdocs-material", dockerfile + workflow)

    def test_logo_exists(self):
        theme = self._config("mkdocs.yml")["theme"]
        for key in ("logo", "favicon"):
            with self.subTest(key=key):
                self.assertTrue((self.REPO / "docs" / theme[key]).is_file())

    def test_build_output_is_not_committed(self):
        ignored = (self.REPO / ".gitignore").read_text().splitlines()
        self.assertIn("/site/", ignored)
        self.assertIn("/.cache/", ignored)
