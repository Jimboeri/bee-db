"""Card 941: native date inputs replace Fengyuan Chen's jQuery date picker.

A browser's date box only takes a YYYY-MM-DD value, so every date field must
render as type="date" with that format, whatever the locale (LANGUAGE_CODE
is en-us, whose own date format is month first).
"""

import datetime
from unittest import mock

from django.test import SimpleTestCase  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import forms, models
from beedb.widgets import NativeDateInput

DAY = datetime.date(2026, 3, 9)  # day and month differ, so the order shows


class NativeDateInputTests(SimpleTestCase):
    def test_renders_a_date_box_in_iso_format(self):
        html = NativeDateInput().render("dt", DAY)
        self.assertIn('type="date"', html)
        self.assertIn('value="2026-03-09"', html)

    def test_keeps_other_attributes(self):
        html = NativeDateInput(attrs={"onchange": "f()"}).render("dt", DAY)
        self.assertIn('onchange="f()"', html)
        self.assertIn('type="date"', html)


class DateFieldsTests(SimpleTestCase):
    def test_every_date_field_uses_the_date_box(self):
        cases = [
            (forms.InspectionForm, "dt"),
            (forms.TransferForm, "dt"),
            (forms.SwarmForm, "dt"),
            (forms.PurchaseForm, "dt"),
            (forms.DiaryModelForm, "dueDt"),
            (forms.DiaryForm, "dueDt"),
            (forms.NewTreatmentForm, "insertDt"),
            (forms.NewTreatmentForm, "removeDt"),
            (forms.ModTreatmentForm, "insertDt"),
            (forms.ModTreatmentForm, "removeDt"),
            (forms.RemoveTreatmentForm, "removeDt"),
            (forms.QueenForm, "emergedDt"),
            (forms.QueenIntroduceForm, "introducedDt"),
            (forms.ExtractionForm, "dt"),
        ]
        for form, name in cases:
            with self.subTest(form=form.__name__, field=name):
                widget = form.base_fields[name].widget
                self.assertIsInstance(widget, NativeDateInput)

    def test_treatment_dates_keep_their_onchange(self):
        # Changing the insert date fills in the removal date (basic.js).
        for form in (forms.NewTreatmentForm, forms.ModTreatmentForm):
            with self.subTest(form=form.__name__):
                attrs = form.base_fields["insertDt"].widget.attrs
                self.assertEqual(attrs["onchange"], "TreatRemoveDt('id_insertDt')")

    def test_inspection_date_has_no_treatment_script(self):
        # Card 962: the inspection page has no treatment type, so the
        # treatment script only raised an error there.
        attrs = forms.InspectionForm.base_fields["dt"].widget.attrs
        self.assertNotIn("onchange", attrs)

    def test_no_stray_input_formats_attribute(self):
        html = str(forms.RemoveTreatmentForm()["removeDt"])
        self.assertNotIn("input_formats", html)

    def test_a_saved_date_shows_when_editing(self):
        form = forms.DiaryModelForm(instance=models.Diary(dueDt=DAY))
        self.assertIn('value="2026-03-09"', str(form["dueDt"]))

    def test_a_date_from_the_browser_is_read(self):
        form = forms.DiaryForm(data={"dueDt": "2026-03-09"})
        form.is_valid()
        self.assertEqual(form.cleaned_data["dueDt"], DAY)

    def test_swarm_and_purchase_start_on_the_local_date(self):
        # In New Zealand the UTC date is still yesterday until midday.
        # Midnight UTC on 9 March is 1 pm on the 9th in Auckland (NZDT).
        late_utc = datetime.datetime(2026, 3, 8, 23, 0, tzinfo=datetime.UTC)
        with mock.patch.object(timezone, "now", return_value=late_utc):
            for form in (forms.SwarmForm, forms.PurchaseForm):
                with self.subTest(form=form.__name__):
                    html = str(form()["dt"])
                    self.assertIn('value="2026-03-09"', html)
