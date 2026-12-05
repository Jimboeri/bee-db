"""Card 590: the main beekeeper journey works from start to finish.

Everything goes through the real pages with the test client, as a
browser would, so the redirects and success pages are covered too.
"""

import secrets

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models

# Made up per run, so no password is stored in the code.
PASSWORD = secrets.token_urlsafe(16)


class BeekeeperWorkflowTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("wf_beek", password=PASSWORD)
        cls.strips = models.TreatmentType.objects.create(
            name="WfStrips",
            manufacturer="M",
            description="D",
            instructions="I",
            requireRemoval=True,
            daysInHive=42,
        )

    def _login(self):
        resp = self.client.post(
            reverse("beedb:login"),
            {"username": "wf_beek", "password": PASSWORD},
        )
        self.assertRedirects(resp, reverse("beedb:index"))

    def _addApiary(self):
        resp = self.client.post(
            reverse("beedb:apAdd"),
            {
                "apiaryID": "WfApiary",
                "descr": "Home hives",
                "address": "1 Hive Lane",
                "latitude": "-36.85",
                "longitude": "174.76",
                "hazards": "Dog",
            },
        )
        ap = models.Apiary.objects.get(apiaryID="WfApiary")
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[ap.id]))
        return ap

    def _addColony(self, ap):
        url = reverse("beedb:colAdd", args=[ap.id, 3])  # 3 = initial setup
        resp = self.client.post(
            url, {"colonyName": "WfCol", "descr": "Blue box", "size": 3}
        )
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[ap.id]))
        return models.Colony.objects.get(colonyID="WfCol")

    def _addTreatment(self, col):
        resp = self.client.post(
            reverse("beedb:treatmentAdd", args=[col.id]),
            {
                "treatmentType": self.strips.id,
                "insertDt": "2026-11-01",
                "removeDt": "2026-12-13",
                "preVarroa": 3,
                "trNotes": "Two strips",
            },
        )
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[col.id]))
        return models.Treatment.objects.get(colony=col)

    def test_full_journey(self):
        self._login()

        # Apiary: linked to the user, every form field kept, on the home page.
        ap = self._addApiary()
        self.assertEqual(ap.beek, self.beek)
        self.assertEqual(ap.address, "1 Hive Lane")
        self.assertEqual(ap.hazards, "Dog")
        self.assertAlmostEqual(float(ap.latitude), -36.85)
        self.assertContains(self.client.get(reverse("beedb:index")), "WfApiary")

        # Colony: in the apiary, current, with its setup records.
        col = self._addColony(ap)
        self.assertEqual(col.apiary, ap)
        self.assertEqual(col.status, "C")
        self.assertTrue(
            models.Audit.objects.filter(colony=col, beek=self.beek).exists()
        )
        self.assertContains(
            self.client.get(reverse("beedb:apDetail", args=[ap.id])), "WfCol"
        )

        # Treatment: still in the hive, so listed as current on the colony.
        treat = self._addTreatment(col)
        self.assertFalse(treat.completed)
        resp = self.client.get(reverse("beedb:colDetail", args=[col.id]))
        self.assertContains(resp, "WfStrips")
        self.assertIn(treat, resp.context["treatments"])

        # Complete it: the remove page, then the treatment record.
        url = reverse("beedb:treatComplete", args=[treat.id])
        self.assertEqual(self.client.get(url).status_code, 200)
        resp = self.client.post(
            url,
            {
                "removeDt": "2026-12-05",
                "postVarroa": 1,
                "trNotes": "Removed",
                "completed": "on",
            },
        )
        self.assertRedirects(resp, reverse("beedb:treatDetail", args=[treat.id]))
        treat.refresh_from_db()
        self.assertTrue(treat.completed)
        self.assertEqual(treat.postVarroa, 1)

        # The colony page now shows it as past, not current.
        resp = self.client.get(reverse("beedb:colDetail", args=[col.id]))
        self.assertNotIn(treat, resp.context["treatments"])
        self.assertIn(treat, resp.context["pastTreatments"])
        self.assertContains(
            self.client.get(reverse("beedb:treatDetail", args=[treat.id])), "Removed"
        )

        # Feedback: linked to the user and on their feedback list.
        resp = self.client.post(
            reverse("beedb:userfbAdd"),
            {"feedbackType": "S", "subject": "WfIdea", "detail": "More bees"},
        )
        self.assertRedirects(resp, reverse("beedb:fbIndex"))
        fb = models.Feedback.objects.get(subject="WfIdea")
        self.assertEqual(fb.beek, self.beek)
        self.assertEqual(fb.status, "N")
        self.assertContains(self.client.get(reverse("beedb:fbIndex")), "WfIdea")
        self.assertContains(
            self.client.get(reverse("beedb:userfbView", args=[fb.id])), "More bees"
        )

        # Log out: private pages are closed again.
        self.client.get(reverse("beedb:logout"))
        resp = self.client.get(reverse("beedb:colDetail", args=[col.id]))
        self.assertEqual(resp.status_code, 302)

    def test_wrong_password_stays_on_login(self):
        resp = self.client.post(
            reverse("beedb:login"), {"username": "wf_beek", "password": "nope"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "wrong username/password")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_invalid_colony_form_shows_errors_and_saves_nothing(self):
        self.client.force_login(self.beek)
        ap = models.Apiary.objects.create(apiaryID="WfAp2", beek=self.beek)
        url = reverse("beedb:colAdd", args=[ap.id, 3])
        resp = self.client.post(url, {"colonyName": "", "size": 9})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors)
        self.assertFalse(ap.colony_set.exists())

    def test_post_to_colony_chooser_creates_nothing(self):
        self.client.force_login(self.beek)
        ap = models.Apiary.objects.create(apiaryID="WfAp3", beek=self.beek)
        url = reverse("beedb:colAdd", args=[ap.id, 0])
        resp = self.client.post(url, {"colonyName": "X", "colonyID": "X", "size": 3})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(ap.colony_set.exists())

    def test_edit_apiary_keeps_every_field(self):
        self.client.force_login(self.beek)
        ap = models.Apiary.objects.create(apiaryID="WfEdit", beek=self.beek)
        data = {
            "apiaryID": "WfEdited",
            "descr": "New descr",
            "ownerResident": "Farmer Joe",
            "residentPhone": "021 123",
            "address": "2 Hive Lane",
            "latitude": "-37.1234567",
            "longitude": "175.7654321",
            "location": "By the gate",
            "hazards": "Bull",
        }
        url = reverse("beedb:apMod", args=[ap.id])
        self.assertContains(self.client.get(url), "WfEdit")
        resp = self.client.post(url, data)
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[ap.id]))
        ap.refresh_from_db()
        for field, value in data.items():
            with self.subTest(field=field):
                saved = getattr(ap, field)
                if field in ("latitude", "longitude"):
                    self.assertAlmostEqual(float(saved), float(value))
                else:
                    self.assertEqual(saved, value)
        self.assertEqual(ap.beek, self.beek)

    def test_edit_apiary_invalid_keeps_original(self):
        self.client.force_login(self.beek)
        ap = models.Apiary.objects.create(apiaryID="WfKeep", beek=self.beek)
        url = reverse("beedb:apMod", args=[ap.id])
        resp = self.client.post(url, {"apiaryID": "", "latitude": "abc"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors)
        ap.refresh_from_db()
        self.assertEqual(ap.apiaryID, "WfKeep")
