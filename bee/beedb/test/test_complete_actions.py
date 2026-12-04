"""Card 744: completing reminders and treatments is owner-only and POST-only."""

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models


class CompleteActionTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("complete_owner")
        cls.other = User.objects.create_user("complete_other")
        cls.apiary = models.Apiary.objects.create(apiaryID="CompAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="CompCol", status="C"
        )
        cls.treatType = models.TreatmentType.objects.create(
            name="CompStrips", manufacturer="M", description="D", instructions="I"
        )

    def _diary(self, **kwargs):
        defaults = {"beek": self.owner, "colony": self.colony, "subject": "Feed"}
        defaults.update(kwargs)
        return models.Diary.objects.create(**defaults)

    def _url(self, diary):
        return reverse("beedb:colDiaryComplete", args=[diary.id])

    # --- reminders --------------------------------------------------------

    def test_get_shows_confirmation_and_changes_nothing(self):
        d = self._diary()
        self.client.force_login(self.owner)
        resp = self.client.get(self._url(d))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/diaryComplete.html")
        d.refresh_from_db()
        self.assertFalse(d.completed)

    def test_owner_post_completes_and_returns_to_colony(self):
        d = self._diary()
        self.client.force_login(self.owner)
        resp = self.client.post(self._url(d))
        self.assertRedirects(
            resp,
            reverse("beedb:colDetail", args=[self.colony.id]),
            fetch_redirect_response=False,
        )
        d.refresh_from_db()
        self.assertTrue(d.completed)

    def test_apiary_reminder_returns_to_apiary(self):
        d = self._diary(colony=None, apiary=self.apiary)
        self.client.force_login(self.owner)
        resp = self.client.post(self._url(d))
        self.assertRedirects(
            resp,
            reverse("beedb:apDetail", args=[self.apiary.id]),
            fetch_redirect_response=False,
        )

    def test_other_user_cannot_complete(self):
        d = self._diary()
        self.client.force_login(self.other)
        for method in ("get", "post"):
            with self.subTest(method=method):
                resp = getattr(self.client, method)(self._url(d))
                self.assertTemplateUsed(resp, "beedb/not_authorised.html")
                d.refresh_from_db()
                self.assertFalse(d.completed)

    def test_superuser_viewing_beek_cannot_complete(self):
        admin = User.objects.create_superuser("complete_admin")
        d = self._diary()
        self.client.force_login(admin)
        resp = self.client.post(self._url(d) + f"?beek={self.owner.id}")
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
        d.refresh_from_db()
        self.assertFalse(d.completed)

    def test_detail_page_links_to_confirmation(self):
        d = self._diary()
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:diaryDetail", args=[d.id]))
        self.assertContains(resp, self._url(d))

    # --- treatments -------------------------------------------------------

    def test_other_user_cannot_remove_treatment(self):
        t = models.Treatment.objects.create(
            treatmentType=self.treatType, colony=self.colony
        )
        self.client.force_login(self.other)
        url = reverse("beedb:treatComplete", args=[t.id])
        for method in ("get", "post"):
            with self.subTest(method=method):
                resp = getattr(self.client, method)(url, {"completed": "on"})
                self.assertTemplateUsed(resp, "beedb/not_authorised.html")
                t.refresh_from_db()
                self.assertFalse(t.completed)

    def test_owner_can_open_treatment_removal(self):
        t = models.Treatment.objects.create(
            treatmentType=self.treatType, colony=self.colony
        )
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:treatComplete", args=[t.id]))
        self.assertTemplateUsed(resp, "beedb/treatRemove.html")
