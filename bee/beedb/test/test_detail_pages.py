"""Detail pages in one style (card 964).

Inspection, treatment, reminder, queen, honey extraction, colony and apiary
detail all use the same layout (see style.css): a .bd-detail-page column,
the title with its action buttons in .bd-detail-header, the facts as a
.bd-facts description list in a beige panel, and sections as .bd-rows.
The old two-column tables (tr.d-flex, wrap_cell) are gone.
"""

from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "beedb"

DETAIL_PAGES = [
    "inspectDetail",
    "treatDetail",
    "diaryDetail",
    "queenDetail",
    "exDetail",
    "colDetail",
    "apDetail",
]


class DetailPageTemplateTests(SimpleTestCase):
    def test_pages_use_the_one_layout(self):
        for name in DETAIL_PAGES:
            html = (TEMPLATES / f"{name}.html").read_text()
            with self.subTest(page=name):
                self.assertIn('class="bd-detail-page"', html)
                self.assertIn('class="bd-detail-header"', html)
                self.assertIn('<dl class="bd-facts"', html)
                self.assertIn("bd_content_block", html)

    def test_old_table_layout_gone(self):
        for name in DETAIL_PAGES:
            html = (TEMPLATES / f"{name}.html").read_text()
            with self.subTest(page=name):
                self.assertNotIn('tr class="d-flex"', html)
                self.assertNotIn("wrap_cell", html)
                self.assertNotIn(" : </t", html)  # "Label : " cells
                self.assertNotIn("<H3>", html)

    def test_css(self):
        css = Path(finders.find("beedb/style.css")).read_text()
        for selector in (
            ".bd-detail-page {",
            ".bd-detail-header {",
            ".bd-facts {",
            ".bd-facts > div {",
            ".bd-rows > li {",
        ):
            self.assertIn(selector, css)
        theme = Path(finders.find("beedb/theme.css")).read_text()
        self.assertNotIn("tr.d-flex", theme)
