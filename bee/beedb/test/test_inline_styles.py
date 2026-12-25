"""Pages carry no CSS of their own (card 963).

Every rule for the web pages lives in style.css or theme.css. Only the
standalone QR label page (printed, without webbase.html) and the emails
(mail programs ignore linked style sheets) keep a <style> block.
"""

from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "beedb"

# Pages allowed their own <style> block, relative to templates/beedb.
OWN_STYLES = {"colQR.html"}


class InlineStyleTests(SimpleTestCase):
    def test_no_style_blocks_in_pages(self):
        offenders = []
        for path in sorted(TEMPLATES.rglob("*.html")):
            rel = path.relative_to(TEMPLATES)
            if rel.parts[0] == "email" or str(rel) in OWN_STYLES:
                continue
            if "<style" in path.read_text():
                offenders.append(str(rel))
        self.assertEqual(offenders, [], "Move these pages' CSS into style.css")

    def test_moved_rules_are_in_style_css(self):
        css = Path(finders.find("beedb/style.css")).read_text()
        for selector in (
            ".extraction-form .ex-colony input[type=number]",
            ".queen-dot",
            ".map-apiary-link:hover",
        ):
            self.assertIn(selector, css)

    def test_forms_share_one_width(self):
        # One .bd-form rule sets the width, not a style="max-width" per page.
        css = Path(finders.find("beedb/style.css")).read_text()
        self.assertIn(".bd-form {\n  max-width: 48rem;", css)
        for name in (
            "colDiaryAdd",
            "diaryMod",
            "diaryComplete",
            "treatmentAdd",
            "treatMod",
            "treatRemove",
            "exForm",
            "inspectPhotoAdd",
            "queenForm",
            "colQueen",
        ):
            html = (TEMPLATES / f"{name}.html").read_text()
            self.assertIn('class="bd-form', html, name)
            self.assertNotIn("max-width: 32rem", html, name)

    def test_form_fields_take_bootstrap_classes(self):
        # Full width under the label, on a phone and a laptop (card 963).
        from beedb import forms

        for form in (
            forms.DiaryForm(),
            forms.DiaryModelForm(),
            forms.NewTreatmentForm(),
            forms.ModTreatmentForm(),
            forms.RemoveTreatmentForm(),
            forms.InspectionPhotosForm(),
            forms.ExtractionForm(colonies=[]),
        ):
            for name, field in form.fields.items():
                with self.subTest(form=type(form).__name__, field=name):
                    self.assertEqual(
                        field.widget.attrs.get("class"),
                        forms.bootstrapClass(field.widget),
                    )
        treat = forms.NewTreatmentForm()
        self.assertEqual(
            treat.fields["treatmentType"].widget.attrs["class"], "form-select"
        )
        self.assertEqual(treat.fields["preVarroa"].widget.attrs["class"], "form-select")
        self.assertEqual(
            treat.fields["completed"].widget.attrs["class"], "form-check-input"
        )

    def test_old_rules_removed(self):
        # .active gave every active nav link a brown background (a W3-era
        # collapsible rule); .footer and .bd_menu matched nothing.
        css = Path(finders.find("beedb/style.css")).read_text()
        for gone in (".active,", ".footer ", "bd_menu", "bd_collapsible", ".inset"):
            self.assertNotIn(gone, css)
        self.assertNotIn("/*width", css)
