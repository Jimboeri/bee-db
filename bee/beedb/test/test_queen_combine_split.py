"""Card 918 (Queens 6, part of card 18): the queen when colonies are
combined or split, and the walk-away split queen source."""

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Audit, Queen
from beedb.queens import currentQueen, introduceQueen


class CombineSplitBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_cs")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.ap = models.Apiary.objects.create(apiaryID="QcsAp", beek=cls.beek)

    def setUp(self):
        self.client.force_login(self.beek)
        self.col1 = models.Colony.objects.create(
            apiary=self.ap, colonyID="Keep", status="C"
        )
        self.col2 = models.Colony.objects.create(
            apiary=self.ap, colonyID="Gone", status="C"
        )

    def _place(self, col, ref, status="L"):
        q = Queen.objects.create(beek=self.beek, ref=ref, year=2025)
        introduceQueen(self.beek, col, q, status, timezone.now())
        q.refresh_from_db()
        return q

    def _trackingOff(self):
        self.beek.profile.trackQueens = False  # type: ignore
        self.beek.profile.save()  # type: ignore

    def _refresh(self, *objs):
        for o in objs:
            o.refresh_from_db()


class WalkAwaySourceTests(TestCase):
    def test_walk_away_split_is_a_source(self):
        self.assertEqual(dict(Queen.SOURCE_CHOICES)["A"], "Walk-away split")


class IntroduceMoveTests(CombineSplitBase):
    def test_moving_a_queen_leaves_her_old_colony_queenless(self):
        q = self._place(self.col1, "Mover")
        introduceQueen(self.beek, self.col2, q, "L", timezone.now())
        self._refresh(q, self.col1, self.col2)
        self.assertEqual(q.colony, self.col2)
        self.assertFalse(self.col1.queenRight)
        self.assertTrue(self.col2.queenRight)
        audit = Audit.objects.filter(queen=q).latest("id")
        self.assertEqual(audit.transaction_cd, 11)
        self.assertIn("moved from colony Keep", audit.detail)

    def test_same_status_keeps_status_date(self):
        q = self._place(self.col1, "Steady")
        before = q.statusDt
        introduceQueen(self.beek, self.col2, q, "L", timezone.now())
        self._refresh(q)
        self.assertEqual(q.statusDt, before)


class CombineTests(CombineSplitBase):
    def _confirm(self):
        return self.client.get(
            reverse("beedb:colCombine1", args=[self.col1.id, self.col2.id])
        )

    def _combine(self, **data):
        return self.client.post(
            reverse("beedb:colCombine2", args=[self.col1.id, self.col2.id]), data
        )

    def test_confirm_page_asks_which_queen_when_both_have_one(self):
        self._place(self.col1, "Q1")
        self._place(self.col2, "Q2")
        resp = self._confirm()
        self.assertContains(resp, 'id="combine_queens"')
        self.assertContains(resp, 'name="otherStatus"')

    def test_keep_first_queen(self):
        q1 = self._place(self.col1, "Q1")
        q2 = self._place(self.col2, "Q2")
        self._combine(keepQueen=q1.id, otherStatus="C")
        self._refresh(q1, q2, self.col1, self.col2)
        self.assertEqual(q1.colony, self.col1)
        self.assertIsNone(q2.colony)
        self.assertEqual(q2.status, "C")
        self.assertEqual(self.col2.status, "M")
        self.assertTrue(self.col1.queenRight)
        self.assertEqual(Audit.objects.filter(queen=q2).latest("id").transaction_cd, 12)

    def test_keep_second_queen(self):
        q1 = self._place(self.col1, "Q1")
        q2 = self._place(self.col2, "Q2")
        self._combine(keepQueen=q2.id, otherStatus="D")
        self._refresh(q1, q2, self.col1)
        self.assertEqual(q2.colony, self.col1)
        self.assertEqual(currentQueen(self.col1), q2)
        self.assertIsNone(q1.colony)
        self.assertEqual(q1.status, "D")
        self.assertTrue(self.col1.queenRight)

    def test_queen_moves_in_when_remaining_colony_has_none(self):
        q2 = self._place(self.col2, "Q2")
        resp = self._confirm()
        self.assertContains(resp, 'id="combine_queen_moves"')
        self._combine()
        self._refresh(q2, self.col1)
        self.assertEqual(q2.colony, self.col1)
        self.assertTrue(self.col1.queenRight)

    def test_no_choice_keeps_remaining_colonys_queen(self):
        q1 = self._place(self.col1, "Q1")
        q2 = self._place(self.col2, "Q2")
        self._combine(keepQueen="junk", otherStatus="nonsense")
        self._refresh(q1, q2)
        self.assertEqual(q1.colony, self.col1)
        self.assertEqual(q2.status, "R")

    def test_cannot_keep_a_queen_from_elsewhere(self):
        q1 = self._place(self.col1, "Q1")
        q2 = self._place(self.col2, "Q2")
        col3 = models.Colony.objects.create(apiary=self.ap, colonyID="Third")
        q3 = self._place(col3, "Q3")
        self._combine(keepQueen=q3.id)
        self._refresh(q1, q2, q3)
        self.assertEqual(q1.colony, self.col1)
        self.assertEqual(q3.colony, col3)
        self.assertEqual(q2.status, "R")

    def test_tracking_off(self):
        q1 = self._place(self.col1, "Q1")
        q2 = self._place(self.col2, "Q2")
        self._trackingOff()
        self.assertNotContains(self._confirm(), 'id="combine_queens"')
        self._combine()
        self._refresh(q1, q2)
        self.assertEqual(q1.colony, self.col1)
        self.assertIsNone(q2.colony)

    def test_no_queens(self):
        self._combine()
        self._refresh(self.col2)
        self.assertEqual(self.col2.status, "M")
        self.assertFalse(Audit.objects.filter(queen__isnull=False).exists())


class SplitTests(CombineSplitBase):
    def _url(self):
        return reverse("beedb:colSplit", args=[self.col1.id])

    def _split(self, **queen):
        data = {"colonyName": "Baby", "descr": "", "size": 2, "notes": ""}
        data.update({f"q-{k}": v for k, v in queen.items()})
        resp = self.client.post(self._url(), data)
        return resp, models.Colony.objects.filter(colonyID="Baby").first()

    def test_page_asks_about_the_queen(self):
        self._place(self.col1, "Q1")
        resp = self.client.get(self._url())
        self.assertContains(resp, 'id="split_queen"')
        self.assertContains(resp, "Which colony keeps the queen")
        self.assertContains(resp, "walk-away split")

    def test_page_without_a_queen_asks_only_about_the_new_colony(self):
        resp = self.client.get(self._url())
        self.assertNotIn("queenTo", resp.context["queenForm"].fields)
        self.assertContains(resp, "The new colony")

    def test_queen_stays_new_colony_raises_its_own(self):
        q = self._place(self.col1, "Q1")
        resp, baby = self._split(queenTo="original", queenless="raise")
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[self.ap.id]))
        self._refresh(q, self.col1)
        self.assertEqual(q.colony, self.col1)
        self.assertTrue(self.col1.queenRight)
        self.assertFalse(baby.queenRight)  # type: ignore

    def test_queen_goes_to_new_colony(self):
        q = self._place(self.col1, "Q1")
        resp, baby = self._split(queenTo="new", queenless="raise")
        self._refresh(q, self.col1)
        self.assertEqual(q.colony, baby)
        self.assertTrue(baby.queenRight)  # type: ignore
        self.assertFalse(self.col1.queenRight)
        self.assertIsNone(currentQueen(self.col1))

    def test_give_queen_goes_to_introduce_page_for_the_queenless_colony(self):
        self._place(self.col1, "Q1")
        resp, baby = self._split(queenTo="original", queenless="give")
        self.assertRedirects(resp, reverse("beedb:colQueen", args=[baby.id]))  # type: ignore

    def test_give_queen_to_original_when_she_moved(self):
        self._place(self.col1, "Q1")
        resp, _ = self._split(queenTo="new", queenless="give")
        self.assertRedirects(resp, reverse("beedb:colQueen", args=[self.col1.id]))

    def test_no_queen_recorded(self):
        resp, baby = self._split(queenless="give")
        self.assertRedirects(resp, reverse("beedb:colQueen", args=[baby.id]))  # type: ignore
        self.assertFalse(baby.queenRight)  # type: ignore

    def test_tracking_off_split_unchanged(self):
        q = self._place(self.col1, "Q1")
        self._trackingOff()
        resp = self.client.get(self._url())
        self.assertNotContains(resp, 'id="split_queen"')
        resp, baby = self._split()
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[self.ap.id]))
        self._refresh(q)
        self.assertEqual(q.colony, self.col1)
        self.assertTrue(baby.queenRight)  # type: ignore  (unchanged default)
