"""Card 921 (Queens 9, part of card 18): queens in the weekly summary email.
For a beekeeper with queen tracking on: colonies that are not queen-right,
and queens at or past the replacement age. Unchanged when tracking is off.
Email sending is never reached: the email is read from the Message table."""

import datetime
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import background, models
from beedb.models import Queen
from beedb.queens import introduceQueen, weeklyQueens

SUBJECT = "Weekly summary from Bee-db"


class QueenWeeklyEmailTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_weekly", first_name="Wendy")
        profile = cls.beek.profile  # type: ignore
        profile.commsWeeklySummary = True
        profile.trackQueens = True
        profile.queenReplaceYears = 2
        profile.save()
        cls.ap = models.Apiary.objects.create(apiaryID="QwAp", beek=cls.beek)
        cls.good = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QwGood", status="C"
        )
        cls.empty = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QwEmpty", status="C", queenRight=False
        )
        cls.waiting = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QwWaiting", status="C"
        )
        cls.dead = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QwDead", status="D", queenRight=False
        )
        year = timezone.localdate().year
        cls.young = Queen.objects.create(beek=cls.beek, ref="Young", year=year)
        introduceQueen(cls.beek, cls.good, cls.young, "L", timezone.now())
        cls.virgin = Queen.objects.create(beek=cls.beek, ref="Virgo", year=year)
        introduceQueen(cls.beek, cls.waiting, cls.virgin, "V", timezone.now())
        cls.old = Queen.objects.create(beek=cls.beek, ref="Granny", year=year - 3)
        cls.twoYear = Queen.objects.create(beek=cls.beek, ref="Two", year=year - 2)
        cls.gone = Queen.objects.create(
            beek=cls.beek, ref="Gone", year=year - 5, status="D"
        )

    def _track(self, on):
        self.beek.profile.trackQueens = on  # type: ignore
        self.beek.profile.save()  # type: ignore

    def _email(self):
        with mock.patch.object(background, "eWeb_Base_URL", "http://bee.test"):
            background.procWeeklyReminders()
        return models.Message.objects.get(beek=self.beek, subject=SUBJECT).html

    # --- queens.weeklyQueens ---------------------------------------------

    def test_none_when_tracking_off(self):
        self._track(False)
        self.assertIsNone(weeklyQueens(self.beek))

    def test_colonies_not_queen_right(self):
        data = weeklyQueens(self.beek)
        cols = [(d["colony"].colonyID, d["queen"]) for d in data["notQueenRight"]]
        # current colonies only, with any caged or virgin queen in them
        self.assertEqual(cols, [("QwEmpty", None), ("QwWaiting", self.virgin)])

    def test_queens_at_or_past_replacement_age(self):
        data = weeklyQueens(self.beek)
        old = [(d["queen"].ref, d["age"]) for d in data["oldQueens"]]
        # oldest first; a dead queen is not listed, a young one is not due
        self.assertEqual(old, [("Granny", 3), ("Two", 2)])
        self.assertEqual(data["replaceYears"], 2)

    def test_replacement_age_follows_the_preference(self):
        self.beek.profile.queenReplaceYears = 3  # type: ignore
        self.beek.profile.save()  # type: ignore
        old = [d["queen"].ref for d in weeklyQueens(self.beek)["oldQueens"]]
        self.assertEqual(old, ["Granny"])

    def test_emerged_date_counts_whole_years(self):
        today = timezone.localdate()
        q = Queen.objects.create(
            beek=self.beek,
            ref="Birthday",
            year=today.year - 2,
            emergedDt=today.replace(year=today.year - 2) + datetime.timedelta(days=1),
        )
        old = [d["queen"] for d in weeklyQueens(self.beek)["oldQueens"]]
        self.assertNotIn(q, old)  # one day short of 2 years

    def test_other_beekeepers_queens_not_listed(self):
        other = User.objects.create_user("queen_weekly_other")
        Queen.objects.create(beek=other, ref="NotMine", year=2000)
        refs = [d["queen"].ref for d in weeklyQueens(self.beek)["oldQueens"]]
        self.assertNotIn("NotMine", refs)

    # --- the email -------------------------------------------------------

    def test_email_has_queens_section_when_on(self):
        html = self._email()
        self.assertIn('id="queens"', html)
        self.assertIn("Colonies that are not queen-right", html)
        self.assertIn("QwEmpty</a> (QwAp)", html)
        self.assertIn("no queen recorded", html)
        self.assertIn("Virgo</a> is virgin", html)
        self.assertIn("Queens due for replacing (2 years or older)", html)
        self.assertIn(f'http://bee.test/beedb/queen/{self.old.id}">Granny</a>', html)
        self.assertIn("3 years old", html)
        self.assertNotIn("Gone", html)
        self.assertIn("http://bee.test/beedb/queenPrefDetail/", html)

    def test_email_unchanged_when_off(self):
        self._track(False)
        html = self._email()
        self.assertNotIn('id="queens"', html)
        self.assertNotIn("queen-right", html)
        self.assertNotIn("queenPrefDetail", html)
        self.assertIn("QwGood", html)  # the rest of the summary is still there

    def test_no_section_when_nothing_to_report(self):
        self.empty.queenRight = True
        self.empty.save()
        self.waiting.status = "S"
        self.waiting.save()
        Queen.objects.filter(pk__in=[self.old.pk, self.twoYear.pk]).update(status="R")
        html = self._email()
        self.assertNotIn('id="queens"', html)
