"""Card 772: after saving an inspection the beekeeper lands on a summary page.

The Add inspection page no longer has treatment or reminder sections.
They are added from the summary page, using the existing treatment,
reminder and photo pages, which then return to the summary.
"""

import datetime
import io
import shutil
import tempfile

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore
from PIL import Image  # type: ignore

from beedb import models

TEMP_MEDIA = tempfile.mkdtemp()


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile("frame.png", buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class InspectionSummaryTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("ins_sum_owner")
        cls.other = User.objects.create_user("ins_sum_other")
        cls.superuser = User.objects.create_superuser("ins_sum_super")
        cls.apiary = models.Apiary.objects.create(apiaryID="SumAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="SumCol")
        cls.otherColony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="SumCol2"
        )
        cls.ins = models.Inspection.objects.create(
            colony=cls.colony,
            dt=timezone.now() - datetime.timedelta(days=2),
            varroa=2,
            notes="Brood looks good",
        )
        cls.otherIns = models.Inspection.objects.create(colony=cls.otherColony)
        cls.treatType = models.TreatmentType.objects.create(
            name="SumStrips",
            manufacturer="x",
            requireRemoval=True,
            daysInHive=42,
            description="d",
            instructions="i",
        )
        cls.summaryUrl = reverse("beedb:inspectSummary", args=[cls.ins.id])

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    # --- adding an inspection ----------------------------------------------

    def _inspectionData(self):
        return {
            "dt": timezone.localdate().strftime("%Y-%m-%d"),
            "numbers": 0,
            "eggs": 0,
            "varroa": 1,
            "disease": 0,
            "weight": 0,
            "temper": 1,
            "broodFrames": 5,
            "notes": "summary test",
        }

    def test_add_page_has_no_treatment_or_reminder_sections(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:inspectAdd", args=[self.colony.id]))
        self.assertEqual(resp.status_code, 200)
        for gone in ("addTreatment", "addReminder", "treatmentType", "Reminder"):
            self.assertNotContains(resp, gone)

    def test_saving_goes_to_the_summary(self):
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("beedb:inspectAdd", args=[self.colony.id]),
            self._inspectionData(),
        )
        ins = models.Inspection.objects.get(notes="summary test")
        self.assertRedirects(resp, reverse("beedb:inspectSummary", args=[ins.id]))
        self.assertEqual(ins.colony, self.colony)

    def test_saving_no_longer_creates_treatments_or_reminders(self):
        """Old checkbox fields posted by a stale page are ignored."""
        self.client.force_login(self.owner)
        data = self._inspectionData()
        data.update(
            addTreatment="on",
            treatmentType=self.treatType.id,
            addReminder="on",
            subject="old form",
        )
        before = (models.Treatment.objects.count(), models.Diary.objects.count())
        self.client.post(reverse("beedb:inspectAdd", args=[self.colony.id]), data)
        self.assertEqual(
            (models.Treatment.objects.count(), models.Diary.objects.count()), before
        )

    def test_invalid_inspection_redisplays_the_form(self):
        self.client.force_login(self.owner)
        data = self._inspectionData()
        data["varroa"] = 7
        resp = self.client.post(
            reverse("beedb:inspectAdd", args=[self.colony.id]), data
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/inspectAdd.html")

    # --- the summary page ------------------------------------------------------

    def test_owner_sees_values_and_buttons(self):
        self.client.force_login(self.owner)
        resp = self.client.get(self.summaryUrl)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/inspectSummary.html")
        self.assertContains(resp, "SumCol")
        self.assertContains(resp, "Brood looks good")
        for url in (
            reverse("beedb:treatmentAdd", args=[self.colony.id])
            + f"?ins={self.ins.id}",
            reverse("beedb:colDiaryAdd", args=[self.colony.id]) + f"?ins={self.ins.id}",
            reverse("beedb:inspectPhotoAdd", args=[self.ins.id]) + "?from=summary",
            reverse("beedb:inspectMod", args=[self.ins.id]) + "?from=summary",
            reverse("beedb:colDetail", args=[self.colony.id]),
        ):
            self.assertContains(resp, f'href="{url}"')

    def test_superuser_sees_it_read_only(self):
        self.client.force_login(self.superuser)
        resp = self.client.get(self.summaryUrl + f"?beek={self.owner.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/inspectSummary.html")
        self.assertNotContains(resp, "Add varroa treatment")
        self.assertNotContains(resp, "Add reminder")

    def test_other_beekeeper_refused(self):
        self.client.force_login(self.other)
        resp = self.client.get(self.summaryUrl)
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")

    def test_shows_this_inspections_photos(self):
        pic = models.Picture(
            beek=self.owner,
            apiary=self.apiary,
            colony=self.colony,
            inspection=self.ins,
            title="Frame 3",
        )
        pic.img = _png()  # type: ignore
        pic.save()
        self.client.force_login(self.owner)
        resp = self.client.get(self.summaryUrl)
        self.assertContains(resp, pic.img.url)

    # --- treatment from the summary ------------------------------------------

    def test_treatment_form_prefilled_from_inspection(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:treatmentAdd", args=[self.colony.id])
        resp = self.client.get(url + f"?ins={self.ins.id}")
        form = resp.context["form"]
        self.assertEqual(form.initial["preVarroa"], 2)
        self.assertEqual(form.initial["insertDt"], self.ins.dt)
        self.assertContains(resp, f'action="{url}?ins={self.ins.id}"')
        self.assertContains(resp, f'href="{self.summaryUrl}"')  # Cancel

    def test_treatment_returns_to_summary(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:treatmentAdd", args=[self.colony.id])
        resp = self.client.post(
            url + f"?ins={self.ins.id}",
            {
                "treatmentType": self.treatType.id,
                "insertDt": self.ins.dt.strftime("%Y-%m-%d"),
                "removeDt": "",
                "preVarroa": 2,
                "trNotes": "",
            },
        )
        self.assertRedirects(resp, self.summaryUrl)
        treat = models.Treatment.objects.get(colony=self.colony)
        self.assertEqual(treat.preVarroa, 2)

    def test_treatment_without_ins_still_returns_to_colony(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:treatmentAdd", args=[self.colony.id])
        resp = self.client.get(url)
        self.assertNotIn("preVarroa", resp.context["form"].initial)
        resp = self.client.post(
            url,
            {
                "treatmentType": self.treatType.id,
                "insertDt": timezone.localdate().strftime("%Y-%m-%d"),
                "preVarroa": 0,
            },
        )
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.colony.id]))

    def test_ins_from_another_colony_is_ignored(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:treatmentAdd", args=[self.colony.id])
        for bad in (str(self.otherIns.id), "abc", "999999"):
            resp = self.client.get(url + f"?ins={bad}")
            self.assertEqual(resp.status_code, 200)
            self.assertIsNone(resp.context["ins"], bad)

    # --- reminder from the summary -------------------------------------------

    def test_reminder_returns_to_summary(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:colDiaryAdd", args=[self.colony.id])
        resp = self.client.get(url + f"?ins={self.ins.id}")
        self.assertContains(resp, f'href="{self.summaryUrl}"')  # Cancel
        resp = self.client.post(
            url + f"?ins={self.ins.id}",
            {
                "subject": "Check queen",
                "details": "",
                "dueDt": (timezone.localdate() + datetime.timedelta(days=7)).strftime(
                    "%Y-%m-%d"
                ),
            },
        )
        self.assertRedirects(resp, self.summaryUrl)
        self.assertTrue(
            models.Diary.objects.filter(
                colony=self.colony, subject="Check queen"
            ).exists()
        )

    def test_reminder_without_ins_returns_to_colony(self):
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("beedb:colDiaryAdd", args=[self.colony.id]),
            {
                "subject": "Feed",
                "details": "",
                "dueDt": timezone.localdate().strftime("%Y-%m-%d"),
            },
        )
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.colony.id]))

    # --- photo and edit from the summary -------------------------------------

    def test_photo_returns_to_summary(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:inspectPhotoAdd", args=[self.ins.id])
        resp = self.client.get(url + "?from=summary")
        self.assertContains(resp, f'action="{url}?from=summary"')
        resp = self.client.post(url + "?from=summary", {"title": "t", "img": _png()})
        self.assertRedirects(resp, self.summaryUrl)

    def test_photo_without_from_returns_to_detail(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:inspectPhotoAdd", args=[self.ins.id])
        resp = self.client.post(url, {"title": "t", "img": _png()})
        self.assertRedirects(resp, reverse("beedb:inspectDetail", args=[self.ins.id]))

    def test_edit_returns_to_summary(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:inspectMod", args=[self.ins.id])
        data = self._inspectionData()
        resp = self.client.post(url + "?from=summary", data)
        self.assertRedirects(resp, self.summaryUrl)
        resp = self.client.post(url, data)
        self.assertRedirects(resp, reverse("beedb:inspectDetail", args=[self.ins.id]))


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class SummaryTreatmentReminderTests(TestCase):
    """Card 773: remove a treatment and complete reminders from the summary."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("ins_sum2_owner")
        cls.superuser = User.objects.create_superuser("ins_sum2_super")
        cls.apiary = models.Apiary.objects.create(apiaryID="Sum2Ap", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="Sum2Col")
        cls.otherColony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="Sum2Other"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony, varroa=1)
        cls.treatType = models.TreatmentType.objects.create(
            name="Sum2Strips",
            manufacturer="x",
            requireRemoval=True,
            daysInHive=42,
            description="d",
            instructions="i",
        )
        cls.summaryUrl = reverse("beedb:inspectSummary", args=[cls.ins.id])

    def setUp(self):
        self.client.force_login(self.owner)

    def _treatment(self, colony=None, completed=False):
        return models.Treatment.objects.create(
            treatmentType=self.treatType,
            colony=colony or self.colony,
            insertDt=timezone.now() - datetime.timedelta(days=40),
            removeDt=timezone.now() - datetime.timedelta(days=1),
            preVarroa=3,
            completed=completed,
        )

    def _reminder(self, subject, colony=None, completed=False):
        return models.Diary.objects.create(
            colony=colony or self.colony,
            apiary=self.apiary,
            beek=self.owner,
            subject=subject,
            dueDt=timezone.now() - datetime.timedelta(days=1),
            completed=completed,
        )

    # --- what the summary shows ----------------------------------------------

    def test_nothing_in_the_colony_shows_no_sections(self):
        resp = self.client.get(self.summaryUrl)
        self.assertNotContains(resp, "Treatments in the colony")
        self.assertNotContains(resp, "Remove treatment")
        self.assertNotContains(resp, "Mark done")

    def test_shows_treatment_in_colony_with_remove_button(self):
        treat = self._treatment()
        self._treatment(completed=True)  # already out: not shown
        self._treatment(colony=self.otherColony)  # another colony: not shown
        resp = self.client.get(self.summaryUrl)
        self.assertContains(resp, "Treatments in the colony")
        self.assertContains(resp, "Overdue for removal")
        url = reverse("beedb:treatComplete", args=[treat.id]) + f"?ins={self.ins.id}"
        self.assertContains(resp, f'href="{url}"')
        self.assertContains(resp, "Remove treatment", count=1)

    def test_shows_open_reminders_with_done_button(self):
        d = self._reminder("Check the queen")
        self._reminder("Old job", completed=True)
        self._reminder("Elsewhere", colony=self.otherColony)
        resp = self.client.get(self.summaryUrl)
        self.assertContains(resp, "Check the queen")
        self.assertNotContains(resp, "Old job")
        self.assertNotContains(resp, "Elsewhere")
        url = reverse("beedb:colDiaryComplete", args=[d.id]) + f"?ins={self.ins.id}"
        self.assertContains(resp, f'href="{url}"')

    def test_superuser_sees_them_without_buttons(self):
        self._treatment()
        self._reminder("Check the queen")
        self.client.force_login(self.superuser)
        resp = self.client.get(self.summaryUrl + f"?beek={self.owner.id}")
        self.assertContains(resp, "Treatments in the colony")
        self.assertContains(resp, "Check the queen")
        self.assertNotContains(resp, "Remove treatment")
        self.assertNotContains(resp, "Mark done")

    # --- removing a treatment ------------------------------------------------

    def test_remove_form_uses_inspection_date_and_varroa(self):
        treat = self._treatment()
        url = reverse("beedb:treatComplete", args=[treat.id])
        resp = self.client.get(url + f"?ins={self.ins.id}")
        form = resp.context["form"]
        self.assertEqual(form.instance.removeDt, self.ins.dt)
        self.assertEqual(form.instance.postVarroa, 1)
        self.assertTrue(form.instance.completed)
        self.assertContains(resp, f'action="{url}?ins={self.ins.id}"')
        self.assertContains(resp, f'href="{self.summaryUrl}"')  # Cancel
        treat.refresh_from_db()
        self.assertFalse(treat.completed)  # nothing saved by GET

    def test_remove_returns_to_summary(self):
        treat = self._treatment()
        url = reverse("beedb:treatComplete", args=[treat.id])
        resp = self.client.post(
            url + f"?ins={self.ins.id}",
            {
                "removeDt": timezone.localdate().strftime("%Y-%m-%d"),
                "postVarroa": 1,
                "trNotes": "",
                "completed": "on",
            },
        )
        self.assertRedirects(resp, self.summaryUrl)
        treat.refresh_from_db()
        self.assertTrue(treat.completed)
        self.assertEqual(treat.postVarroa, 1)
        resp = self.client.get(self.summaryUrl)
        self.assertNotContains(resp, "Remove treatment")

    def test_remove_without_ins_unchanged(self):
        treat = self._treatment()
        url = reverse("beedb:treatComplete", args=[treat.id])
        resp = self.client.get(url)
        self.assertEqual(resp.context["form"].instance.postVarroa, 0)
        resp = self.client.post(
            url,
            {
                "removeDt": timezone.localdate().strftime("%Y-%m-%d"),
                "postVarroa": 0,
                "completed": "on",
            },
        )
        self.assertRedirects(resp, reverse("beedb:treatDetail", args=[treat.id]))

    def test_remove_ignores_inspection_of_another_colony(self):
        treat = self._treatment(colony=self.otherColony)
        resp = self.client.get(
            reverse("beedb:treatComplete", args=[treat.id]) + f"?ins={self.ins.id}"
        )
        self.assertIsNone(resp.context["ins"])

    # --- completing a reminder -----------------------------------------------

    def test_complete_reminder_returns_to_summary(self):
        d = self._reminder("Check the queen")
        url = reverse("beedb:colDiaryComplete", args=[d.id])
        resp = self.client.get(url + f"?ins={self.ins.id}")
        self.assertContains(resp, f'action="{url}?ins={self.ins.id}"')
        self.assertContains(resp, f'href="{self.summaryUrl}"')  # Cancel
        resp = self.client.post(url + f"?ins={self.ins.id}")
        self.assertRedirects(resp, self.summaryUrl)
        d.refresh_from_db()
        self.assertTrue(d.completed)

    def test_complete_reminder_without_ins_unchanged(self):
        d = self._reminder("Check the queen")
        resp = self.client.post(reverse("beedb:colDiaryComplete", args=[d.id]))
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.colony.id]))

    # --- treatment added from the summary ------------------------------------

    def test_added_treatment_linked_to_inspection(self):
        url = reverse("beedb:treatmentAdd", args=[self.colony.id])
        self.client.post(
            url + f"?ins={self.ins.id}",
            {
                "treatmentType": self.treatType.id,
                "insertDt": timezone.localdate().strftime("%Y-%m-%d"),
                "preVarroa": 1,
            },
        )
        treat = models.Treatment.objects.get(colony=self.colony)
        self.assertEqual(treat.inspection, self.ins)
