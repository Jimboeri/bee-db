"""Card 955: links are dark brown, readable on the cream background.

Links used to be amber (class="text-warning"), about 1.6:1 against the
cream background. The colour is set once in theme.css (card 961).
"""

import re
from pathlib import Path

from django.contrib.staticfiles import finders  # type: ignore
from django.test import SimpleTestCase  # type: ignore

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
LINK_TAG = re.compile(r"<a\s[^>]*>", re.IGNORECASE)


class LinkColourTests(SimpleTestCase):
    def test_no_amber_links(self):
        amber = []
        for path in TEMPLATES.rglob("*.html"):
            for tag in LINK_TAG.findall(path.read_text()):
                if re.search(r'class="[^"]*\btext-warning\b', tag):
                    amber.append(f"{path.relative_to(TEMPLATES)}: {tag}")
        self.assertEqual(amber, [], "links should take the site's link colour")

    def test_links_are_dark_brown(self):
        css = Path(finders.find("beedb/theme.css")).read_text()
        self.assertIn("--bd-brown: #795813;", css)
        self.assertIn("--bs-link-color: var(--bd-brown);", css)
        # Bootstrap colours links from the -rgb variable.
        self.assertIn("--bs-link-color-rgb: 121, 88, 19;", css)

    def test_links_on_amber_keep_the_text_colour(self):
        css = Path(finders.find("beedb/theme.css")).read_text()
        self.assertRegex(css, r"\.bg-warning a,[^{]*\{\s*color: inherit;")

    def test_theme_loads_after_bootstrap(self):
        base = (TEMPLATES / "beedb" / "webbase.html").read_text()
        self.assertLess(base.index("bootstrap.min.css"), base.index("theme.css"))
        self.assertNotIn("bs5-compat.css", base)

    def test_no_w3css(self):
        # Card 962: W3.CSS is gone, and nothing uses its classes.
        base = (TEMPLATES / "beedb" / "webbase.html").read_text()
        self.assertNotIn("w3.css", base)
        self.assertIsNone(finders.find("beedb/w3.css"))
        used = [
            str(path.relative_to(TEMPLATES))
            for path in TEMPLATES.rglob("*.html")
            if re.search(r'class="[^"]*\bw3-', path.read_text())
        ]
        self.assertEqual(used, [])

    def test_no_teal_links(self):
        # Bootstrap 5's info colour is a pale cyan, unreadable on cream.
        teal = []
        for path in TEMPLATES.rglob("*.html"):
            for tag in LINK_TAG.findall(path.read_text()):
                if re.search(r'class="[^"]*\btext-info\b', tag):
                    teal.append(f"{path.relative_to(TEMPLATES)}: {tag}")
        self.assertEqual(teal, [])
