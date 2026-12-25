"""Card 960: every button follows one rule, written in docs/dev/overview.md.

- main action on the page (Save, Submit, Add, Done): btn-primary
- other actions (Edit, Update, Inspect, action menus): btn-warning
- Back, Cancel and going to the colony or apiary: btn-outline-secondary
- Delete and Remove: btn-outline-danger (Confirm deletion: btn-danger)
"""

import re
from pathlib import Path

from django.conf import settings  # type: ignore
from django.test import SimpleTestCase  # type: ignore

TEMPLATES = Path(settings.BASE_DIR) / "beedb" / "templates"

BUTTON = re.compile(
    r'<(a|button|input)\b(?P<attrs>[^>]*\bclass="(?P<cls>btn [^"]*)"[^>]*)>'
    r"(?P<text>.*?)(?:</a>|</button>|$)",
    re.S | re.M,
)

# Colours the rule doesn't use. An amber outline puts amber text on the
# cream background: about 1.5:1, unreadable.
RETIRED = (
    "btn-info",
    "btn-success",
    "btn-outline-info",
    "btn-outline-success",
    "btn-outline-warning",
)


def buttons():
    """(template, classes, text) for every button in the app's templates."""
    for path in sorted(TEMPLATES.rglob("*.html")):
        for m in BUTTON.finditer(path.read_text()):
            text = m.group("text")
            value = re.search(r'value="([^"]*)"', m.group("attrs"))
            if m.group(1) == "input" and value:
                text = value.group(1)
            text = re.sub(r"<[^>]+>|{%.*?%}|\s+", " ", text).strip()
            yield path.relative_to(TEMPLATES), m.group("cls").split(), text


class ButtonRuleTests(SimpleTestCase):
    def test_no_retired_colours(self):
        for name, cls, text in buttons():
            with self.subTest(template=str(name), button=text):
                self.assertFalse(set(cls) & set(RETIRED))

    def test_no_link_in_an_outline(self):
        # The old Cancel style: a blue link in a yellow outline.
        for name, cls, text in buttons():
            with self.subTest(template=str(name), button=text):
                self.assertFalse("btn-link" in cls and "btn-outline-warning" in cls)

    def test_back_and_cancel_are_grey_outlines(self):
        back = re.compile(r"^(Cancel|Back\b|Return\b|Colony$|Apiary$)")
        found = 0
        for name, cls, text in buttons():
            if back.match(text):
                found += 1
                with self.subTest(template=str(name), button=text):
                    self.assertIn("btn-outline-secondary", cls)
        self.assertGreater(found, 30)

    def test_delete_buttons_are_red(self):
        for name, cls, text in buttons():
            if re.match(r"^(Delete|Remove|Confirm deletion)", text):
                with self.subTest(template=str(name), button=text):
                    self.assertTrue({"btn-outline-danger", "btn-danger"} & set(cls))
