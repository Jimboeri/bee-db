"""Cards 754-758: pages tidied while writing the user guide."""

import datetime
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models


class TreatmentPageTests(TestCase):
    """Card 754: the treatment edit page matches the add page, and the
    detail page says Yes/No for removed."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("guide_treat_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="GTAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="GTCol")
        cls.tt = models.TreatmentType.objects.create(
            name="GTStrips",
            manufacturer="x",
            requireRemoval=True,
            daysInHive=42,
            description="Strip description",
            instructions="i",
        )
        cls.treat = models.Treatment.objects.create(
            treatmentType=cls.tt, colony=cls.colony, trNotes="n"
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_edit_page_has_plain_labels(self):
        resp = self.client.get(reverse("beedb:treatMod", args=[self.treat.id]))
        for label in (
            "Treatment type",
            "Date put in",
            "Date to remove",
            "Varroa per 300 bees after treating",
            "Notes",
            'value="Save changes"',
            'id="tRemoveDt"',
            'id="tCompleted"',
            "Strip description",
        ):
            self.assertContains(resp, label)
        self.assertNotContains(resp, "TrNotes")
        self.assertNotContains(resp, 'value="Submit"')

    def test_edit_still_saves(self):
        url = reverse("beedb:treatMod", args=[self.treat.id])
        resp = self.client.post(
            url,
            {
                "treatmentType": self.tt.id,
                "insertDt": "2026-01-01",
                "removeDt": "2026-02-12",
                "preVarroa": 3,
                "postVarroa": 1,
                "trNotes": "Updated",
                "completed": "on",
            },
        )
        self.assertRedirects(resp, reverse("beedb:treatDetail", args=[self.treat.id]))
        self.treat.refresh_from_db()
        self.assertTrue(self.treat.completed)
        self.assertEqual(self.treat.postVarroa, 1)

    def test_detail_says_no_then_yes(self):
        url = reverse("beedb:treatDetail", args=[self.treat.id])
        self.assertContains(self.client.get(url), '<td class = "wrap_cell">No</td>')
        models.Treatment.objects.filter(pk=self.treat.pk).update(completed=True)
        self.assertContains(self.client.get(url), '<td class = "wrap_cell">Yes</td>')


class ReminderPageTests(TestCase):
    """Card 755: the reminder edit page matches the add page, the detail
    page says Yes/No, and a new reminder is due a week from today."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("guide_diary_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="GDAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="GDCol")
        cls.diary = models.Diary.objects.create(
            beek=cls.owner, apiary=cls.apiary, colony=cls.colony, subject="Feed"
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_edit_page_has_plain_labels(self):
        resp = self.client.get(reverse("beedb:diaryMod", args=[self.diary.id]))
        for label in ("Subject:", "Description:", "Due:", "Completed", "Save changes"):
            self.assertContains(resp, label)
        self.assertNotContains(resp, "Date to complete by")
        self.assertNotContains(resp, 'value="Submit"')

    def test_detail_says_no(self):
        resp = self.client.get(reverse("beedb:diaryDetail", args=[self.diary.id]))
        self.assertContains(resp, '<td class = "wrap_cell">No</td>')

    def test_new_reminder_is_due_a_week_from_today(self):
        # A date long after the forms module was loaded.
        later = datetime.date(2030, 1, 1)
        with mock.patch.object(timezone, "localdate", return_value=later):
            resp = self.client.get(reverse("beedb:colDiaryAdd", args=[self.colony.id]))
        self.assertContains(resp, 'value="2030-01-08"')


class ReportPageTests(TestCase):
    """Card 756: reports show blanks, not "None", Yes/No, and the apiary
    report lists sold colonies."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("guide_rep_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="GRAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="GRCol")
        cls.sold = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="GRSold", status="S", lastAction=timezone.now()
        )
        models.Transfer.objects.create(
            colony=cls.sold, transaction=1, outgoing=True, beek_name="Buyer"
        )
        tt = models.TreatmentType.objects.create(
            name="GRStrips",
            manufacturer="x",
            requireRemoval=True,
            description="d",
            instructions="i",
        )
        models.Treatment.objects.create(
            treatmentType=tt, colony=cls.colony, completed=True
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_apiary_report_lists_sold_colonies_without_none(self):
        resp = self.client.get(reverse("beedb:apReport", args=[self.apiary.id, 3]))
        self.assertContains(resp, "Sold or given away")
        self.assertContains(resp, "GRSold")
        self.assertNotContains(resp, "<td>None</td>")
        self.assertNotContains(resp, "Dead or absconded")  # none dead here

    def test_purchases_and_sales_show_blanks_not_none(self):
        resp = self.client.get(reverse("beedb:purchSales"))
        self.assertContains(resp, "Buyer")
        self.assertContains(resp, "Beekeeper's name")
        self.assertNotContains(resp, ">None<")

    def test_colony_report_says_yes(self):
        resp = self.client.get(reverse("beedb:colReport", args=[self.colony.id, 3]))
        self.assertContains(resp, "Treatment removed: Yes")
        self.assertNotContains(resp, "Notes: None")


class ProfileAndPhotoPageTests(TestCase):
    """Card 757: profile, preference and photo pages tidied."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            "guide_prof_owner", first_name="Pat", last_name="Keeper"
        )
        cls.apiary = models.Apiary.objects.create(apiaryID="GPAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="GPCol")

    def setUp(self):
        self.client.force_login(self.owner)

    def test_comms_preference_says_no(self):
        resp = self.client.get(reverse("beedb:commsPrefDetail"))
        self.assertContains(resp, "<td>No</td>", html=False)
        self.assertNotContains(resp, "False")

    def test_preference_edit_pages_name_the_beekeeper(self):
        for name in ("inspectPrefMod", "commsPrefMod", "profileMod"):
            resp = self.client.get(reverse(f"beedb:{name}"))
            self.assertContains(resp, 'value="Save changes"')
        resp = self.client.get(reverse("beedb:commsPrefMod"))
        self.assertContains(resp, "for beekeeper Pat Keeper")

    def test_photo_forms_say_photo_and_upload(self):
        for url in (
            reverse("beedb:apPhotoAdd", args=[self.apiary.id]),
            reverse("beedb:colPhotoAdd", args=[self.colony.id]),
        ):
            resp = self.client.get(url)
            self.assertContains(resp, "Photo:")
            self.assertNotContains(resp, "Img:")
            self.assertContains(resp, 'value="Upload"')


class FeedbackPageTests(TestCase):
    """Card 758: the feedback form has plain labels, and a beekeeper can see
    the type and status of their feedback."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("guide_fb_owner")
        cls.fb = models.Feedback.objects.create(
            beek=cls.owner,
            subject="Queen age",
            detail="d",
            feedbackType="R",
            status="I",
            devComment="Thanks",
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_add_form_has_plain_labels(self):
        resp = self.client.get(reverse("beedb:userfbAdd"))
        self.assertContains(resp, "Type:")
        self.assertNotContains(resp, "FeedbackType")
        self.assertContains(resp, 'value="Send feedback"')

    def test_view_shows_type_status_and_reply(self):
        resp = self.client.get(reverse("beedb:userfbView", args=[self.fb.id]))
        self.assertContains(resp, "Request a feature")
        self.assertContains(resp, "Issue raised")
        self.assertContains(resp, "Reply from the developer")

    def test_list_is_newest_first(self):
        models.Feedback.objects.create(
            beek=self.owner,
            subject="Older one",
            detail="d",
            createdDt=timezone.now() - datetime.timedelta(days=30),
        )
        resp = self.client.get(reverse("beedb:fbIndex"))
        html = resp.content.decode()
        self.assertLess(html.index("Queen age"), html.index("Older one"))
