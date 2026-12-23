"""Card 948: form dates saved as NZ midnight without warnings, and forms
that start on the NZ date rather than the server's UTC one."""

import datetime
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.test import SimpleTestCase, TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import forms, models
from beedb.utils import localMidnight

# 23:00 UTC on 8 March is 9 March (midday) in New Zealand
LATE_UTC = datetime.datetime(2026, 3, 8, 23, 0, tzinfo=datetime.timezone.utc)


class LocalMidnightTests(SimpleTestCase):
    def test_start_of_day_in_new_zealand(self):
        dt = localMidnight(datetime.date(2026, 3, 9))
        self.assertTrue(timezone.is_aware(dt))
        local = timezone.localtime(dt)
        self.assertEqual(
            (local.date(), local.hour, local.minute), (datetime.date(2026, 3, 9), 0, 0)
        )
        # what Django used to store for the plain date
        self.assertEqual(
            dt, datetime.datetime(2026, 3, 8, 11, 0, tzinfo=datetime.timezone.utc)
        )

    def test_naive_datetime_warning_is_an_error_in_tests(self):
        field = models.Diary._meta.get_field("dueDt")
        with self.assertRaises(RuntimeWarning):
            field.get_prep_value(datetime.datetime(2026, 3, 9))


class FormDatesSavedTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("localdates")
        cls.ap = models.Apiary.objects.create(apiaryID="LdAp", beek=cls.beek)
        cls.col = models.Colony.objects.create(
            apiary=cls.ap, colonyID="LdCol", status="C"
        )

    def setUp(self):
        self.client.force_login(self.beek)
        self.midnight = localMidnight(datetime.date(2026, 3, 9))

    def _addColony(self, addType, **extra):
        data = {
            "colonyName": f"Ld{addType}",
            "descr": "",
            "size": 2,
            "notes": "",
            "dt": "2026-03-09",
        }
        data.update(extra)
        resp = self.client.post(
            reverse("beedb:colAdd", args=[self.ap.id, addType]), data
        )
        self.assertEqual(resp.status_code, 302)
        return models.Transfer.objects.get(colony__colonyID=f"Ld{addType}")

    def test_swarm_date(self):
        self.assertEqual(self._addColony(1, location="Gate").dt, self.midnight)

    def test_purchase_date(self):
        tr = self._addColony(
            2,
            beekName="S",
            beekReg="1",
            beekEmail="s@example.com",
            beekPhone="1",
            beekAddress="x",
            cost="10",
        )
        self.assertEqual(tr.dt, self.midnight)

    def _reminder(self, url):
        resp = self.client.post(
            url, {"dueDt": "2026-03-09", "subject": "Check", "details": ""}
        )
        self.assertEqual(resp.status_code, 302)
        return models.Diary.objects.get(beek=self.beek, subject="Check")

    def test_colony_reminder_due_date(self):
        diary = self._reminder(reverse("beedb:colDiaryAdd", args=[self.col.id]))
        self.assertEqual(diary.dueDt, self.midnight)

    def test_apiary_reminder_due_date(self):
        diary = self._reminder(reverse("beedb:apDiaryAdd", args=[self.ap.id]))
        self.assertEqual(diary.dueDt, self.midnight)


class StartsOnNzDateTests(TestCase):
    serialized_rollback = True

    def test_introduce_queen_form(self):
        beek = User.objects.create_user("ld_queen")
        with mock.patch("django.utils.timezone.now", return_value=LATE_UTC):
            form = forms.QueenIntroduceForm(beek=beek)
            self.assertEqual(form["introducedDt"].value(), datetime.date(2026, 3, 9))

    def test_extraction_default(self):
        with mock.patch("django.utils.timezone.now", return_value=LATE_UTC):
            self.assertEqual(models.Extraction().dt, datetime.date(2026, 3, 9))
