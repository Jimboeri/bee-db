"""Card 920 (Queens 8, part of card 18): a reminder when a queen is
introduced. A caged queen: check she was released, 5 days later. A virgin
or queen cell: check for eggs, 21 days later. A laying queen: none."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Diary, Queen
from beedb.queens import addQueenReminder


class QueenReminderBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_rem")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.ap = models.Apiary.objects.create(apiaryID="QrAp", beek=cls.beek)
        cls.col = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QrCol", status="C"
        )
        cls.queen = Queen.objects.create(beek=cls.beek, ref="Rem", year=2026)

    def _reminders(self):
        return Diary.objects.filter(beek=self.beek, colony=self.col)


class AddQueenReminderTests(QueenReminderBase):
    """The queens.addQueenReminder rule."""

    def test_caged_queen_reminder_in_5_days(self):
        when = timezone.now()
        d = addQueenReminder(self.beek, self.col, self.queen, "C", when)
        self.assertEqual(d.dueDt, when + datetime.timedelta(days=5))
        self.assertEqual(d.subject, "Check queen Rem was released")
        self.assertIn("QrCol", d.details)
        self.assertEqual(d.apiary, self.ap)
        self.assertEqual(d.colony, self.col)
        self.assertFalse(d.completed)

    def test_virgin_reminder_in_21_days(self):
        when = timezone.now()
        d = addQueenReminder(self.beek, self.col, self.queen, "V", when)
        self.assertEqual(d.dueDt, when + datetime.timedelta(days=21))
        self.assertEqual(d.subject, "Check colony QrCol for eggs")

    def test_laying_queen_gets_no_reminder(self):
        self.assertIsNone(
            addQueenReminder(self.beek, self.col, self.queen, "L", timezone.now())
        )
        self.assertFalse(self._reminders().exists())

    def test_back_dated_past_the_check_gets_no_reminder(self):
        when = timezone.now() - datetime.timedelta(days=10)
        self.assertIsNone(addQueenReminder(self.beek, self.col, self.queen, "C", when))
        # but a virgin 10 days ago still has 11 days to go
        d = addQueenReminder(self.beek, self.col, self.queen, "V", when)
        self.assertEqual(d.dueDt, when + datetime.timedelta(days=21))


class IntroducePageReminderTests(QueenReminderBase):
    def setUp(self):
        self.client.force_login(self.beek)

    def _post(self, arrival, day=None, **extra):
        data = {
            "existing": self.queen.id,
            "arrival": arrival,
            "introducedDt": (day or timezone.localdate()).isoformat(),
        }
        data.update(extra)
        return self.client.post(reverse("beedb:colQueen", args=[self.col.id]), data)

    def test_page_offers_the_reminder_ticked(self):
        resp = self.client.get(reverse("beedb:colQueen", args=[self.col.id]))
        self.assertContains(resp, 'id="queen_reminder"')
        self.assertContains(resp, "to check she was released, 5 days")
        self.assertContains(resp, "to check for eggs, 21 days")
        self.assertTrue(resp.context["form"]["addReminder"].value())

    def test_caged_ticked_adds_reminder(self):
        resp = self._post("C", addReminder="on")
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.col.id]))
        (d,) = self._reminders()
        self.assertEqual(d.subject, "Check queen Rem was released")
        self.assertEqual(
            timezone.localtime(d.dueDt).date(),
            timezone.localdate() + datetime.timedelta(days=5),
        )

    def test_virgin_ticked_adds_reminder(self):
        day = timezone.localdate() - datetime.timedelta(days=2)
        self._post("V", day=day, addReminder="on")
        (d,) = self._reminders()
        self.assertEqual(d.subject, "Check colony QrCol for eggs")
        # A past day is taken as midday, so due 21 days after that.
        self.assertEqual(
            timezone.localtime(d.dueDt).date(), day + datetime.timedelta(days=21)
        )

    def test_unticked_adds_no_reminder(self):
        self._post("C")  # an unticked box posts nothing
        self.assertFalse(self._reminders().exists())
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.colony, self.col)  # still introduced

    def test_laying_queen_adds_no_reminder(self):
        self._post("L", addReminder="on")
        self.assertFalse(self._reminders().exists())

    def test_reminder_shows_on_colony_page(self):
        self._post("V", addReminder="on")
        resp = self.client.get(reverse("beedb:colDetail", args=[self.col.id]))
        self.assertContains(resp, "Check colony QrCol for eggs")
