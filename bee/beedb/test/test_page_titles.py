"""Card 956: every page starts with one title in the same style.

A page's title is <h1 class="bd-page-title">, with an optional grey line
under it (<p class="bd-page-subtitle">) naming what the page is about.
"""

import re
from pathlib import Path

from django.contrib.staticfiles import finders  # type: ignore
from django.test import SimpleTestCase  # type: ignore

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
TITLE = '<h1 class="bd-page-title">'

# Pages that don't follow the pattern, and why.
EXEMPT = {
    "beedb/landing.html",  # the front page has its own layout
    "beedb/colReportChooseW3.html",  # not used; removed by card 962
    "beedb/colTransfer2.html",  # not used; removed by card 962
    "beedb/profile/profileBase.html",  # the frame; each profile page has a title
}


def pages():
    """Templates that are whole pages: they extend the site's base page."""
    for path in sorted(TEMPLATES.rglob("*.html")):
        name = path.relative_to(TEMPLATES).as_posix()
        text = path.read_text()
        extends = re.search(r'{%\s*extends\s+"([^"]+)"', text)
        if not extends or name in EXEMPT:
            continue
        if extends.group(1) in ("beedb/webbase.html", "beedb/profile/profileBase.html"):
            yield name, text


class PageTitleTests(SimpleTestCase):
    def test_every_page_has_one_title(self):
        for name, text in pages():
            with self.subTest(page=name):
                self.assertEqual(text.count(TITLE), 1)

    def test_no_other_h1(self):
        for name, text in pages():
            with self.subTest(page=name):
                self.assertEqual(len(re.findall(r"<h1\b", text, re.IGNORECASE)), 1)

    def test_subtitle_follows_the_title(self):
        for name, text in pages():
            if "bd-page-subtitle" not in text:
                continue
            with self.subTest(page=name):
                self.assertRegex(
                    text,
                    r'</h1>\s*<p class="bd-page-subtitle">',
                    "subtitle right under the title",
                )

    def test_old_grey_line_style_is_gone(self):
        # The pattern used to be <h3 class="mb-1"> and a text-muted line with
        # teal (text-info) links.
        for name, text in pages():
            with self.subTest(page=name):
                self.assertNotIn('<h3 class="mb-1">', text)

    def test_styles_exist(self):
        css = Path(finders.find("beedb/style.css")).read_text()
        self.assertIn(".bd-page-title {", css)
        self.assertIn(".bd-page-subtitle {", css)

    def test_enough_pages_checked(self):
        self.assertGreater(len(list(pages())), 60)
