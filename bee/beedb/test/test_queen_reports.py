"""Card 922 (Queens 10, part of card 18): queen history in reports. The
colony report lists the queens that headed the colony in the period; the
queen's page lists the colonies she has headed, with the colony's average
health while she did. Both only for the owner, with queen tracking on."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Audit, Queen
from beedb.queens import (
    colonyLeaves,
    colonyReigns,
    introduceQueen,
    queenReigns,
    setQueenStatus,
)

NOT_AUTHORISED = "beedb/not_authorised.html"


def _days_ago(n):
    return timezone.now() - datetime.timedelta(days=n)


class QueenReportBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_rep")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.ap = models.Apiary.objects.create(apiaryID="QrepAp", beek=cls.beek)
        cls.col = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QrepCol", status="C"
        )
        cls.col2 = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QrepCol2", status="C"
        )
        cls.qa = Queen.objects.create(beek=cls.beek, ref="Alpha", year=2024)
        cls.qb = Queen.objects.create(beek=cls.beek, ref="Beta", year=2025)

    def _span(self, reign):
        return (reign["queen"].ref, reign["colony"].colonyID, reign["end"] is None)


class ReignTests(QueenReportBase):
    """queens.colonyReigns and queenReigns, from the Audit history."""

    def test_back_dated_introduction_is_audited_then(self):
        when = _days_ago(40)
        introduceQueen(self.beek, self.col, self.qa, "L", when)
        audit = Audit.objects.get(queen=self.qa, transaction_cd=11)
        self.assertEqual(audit.dt, when)

    def test_replaced_queen(self):
        t1, t2 = _days_ago(100), _days_ago(10)
        introduceQueen(self.beek, self.col, self.qa, "L", t1)
        introduceQueen(self.beek, self.col, self.qb, "L", t2)
        a, b = colonyReigns(self.col)
        self.assertEqual((a["queen"], a["start"], a["end"]), (self.qa, t1, t2))
        self.assertEqual((b["queen"], b["start"], b["end"]), (self.qb, t2, None))

    def test_queen_moved_to_another_colony(self):
        moved = _days_ago(5)
        introduceQueen(self.beek, self.col, self.qa, "L", _days_ago(50))
        introduceQueen(self.beek, self.col2, self.qa, "L", moved)
        (old,) = colonyReigns(self.col)
        self.assertEqual(old["end"], moved)
        self.assertEqual(
            [self._span(r) for r in queenReigns(self.qa)],
            [("Alpha", "QrepCol", False), ("Alpha", "QrepCol2", True)],
        )

    def test_status_change_keeps_reign_open(self):
        introduceQueen(self.beek, self.col, self.qa, "V", _days_ago(30))
        setQueenStatus(self.beek, self.qa, "L")  # code 14
        (r,) = colonyReigns(self.col)
        self.assertIsNone(r["end"])

    def test_dead_queen_and_dead_colony_end_reigns(self):
        introduceQueen(self.beek, self.col, self.qa, "L", _days_ago(30))
        setQueenStatus(self.beek, self.qa, "D")  # code 13
        introduceQueen(self.beek, self.col2, self.qb, "L", _days_ago(30))
        colonyLeaves(self.beek, self.col2, "D", "died with her colony")
        self.assertIsNotNone(colonyReigns(self.col)[0]["end"])
        self.assertIsNotNone(colonyReigns(self.col2)[0]["end"])

    def test_since_keeps_reigns_that_overlap_the_period(self):
        introduceQueen(self.beek, self.col, self.qa, "L", _days_ago(400))
        introduceQueen(self.beek, self.col, self.qb, "L", _days_ago(200))
        self.assertEqual(
            [r["queen"] for r in colonyReigns(self.col, since=_days_ago(30))],
            [self.qb],
        )
        self.assertEqual(
            [r["queen"] for r in colonyReigns(self.col, since=_days_ago(300))],
            [self.qa, self.qb],
        )

    def test_average_health_while_she_headed_it(self):
        def inspect(days, **scores):
            return models.Inspection.objects.create(
                colony=self.col, dt=_days_ago(days), **scores
            )

        inspect(120, eggs=5, varroa=5)  # before her
        good = inspect(60, eggs=1, varroa=1)
        fair = inspect(40, eggs=3, varroa=3)
        inspect(30)  # nothing scored
        inspect(5, eggs=5, varroa=5)  # after her
        introduceQueen(self.beek, self.col, self.qa, "L", _days_ago(90))
        introduceQueen(self.beek, self.col, self.qb, "L", _days_ago(20))
        (r,) = queenReigns(self.qa)
        self.assertEqual(r["inspections"], 3)
        self.assertEqual(r["scored"], 2)
        self.assertEqual(
            r["health"], round((good.scoredHealth() + fair.scoredHealth()) / 2)
        )

    def test_no_scored_inspections(self):
        introduceQueen(self.beek, self.col, self.qa, "L", _days_ago(10))
        (r,) = queenReigns(self.qa)
        self.assertEqual(r["inspections"], 0)
        self.assertIsNone(r["health"])

    def test_queen_never_in_a_colony(self):
        self.assertEqual(queenReigns(self.qb), [])
        self.assertEqual(colonyReigns(self.col2), [])


class ReportPageTests(QueenReportBase):
    def setUp(self):
        self.client.force_login(self.beek)
        introduceQueen(self.beek, self.col, self.qa, "L", _days_ago(60))
        introduceQueen(self.beek, self.col, self.qb, "V", _days_ago(10))

    def _track(self, on):
        self.beek.profile.trackQueens = on  # type: ignore
        self.beek.profile.save()  # type: ignore

    def _report(self, duration=3):
        return self.client.get(reverse("beedb:colReport", args=[self.col.id, duration]))

    def test_colony_report_lists_queens_when_on(self):
        resp = self._report()
        self.assertContains(resp, 'id="report_queens"')
        self.assertEqual(
            [r["queen"] for r in resp.context["reigns"]], [self.qa, self.qb]
        )
        self.assertContains(resp, "to now")
        # queen events are labelled in the event list
        self.assertContains(resp, "introduced to colony QrepCol")

    def test_colony_report_period_filters_queens(self):
        resp = self._report(duration=1)  # last 30 days
        self.assertEqual(
            [r["queen"] for r in resp.context["reigns"]], [self.qa, self.qb]
        )  # Alpha headed it until 10 days ago
        introduceQueen(self.beek, self.col2, self.qa, "L", _days_ago(45))
        resp = self._report(duration=1)
        self.assertNotIn(self.qa, [r["queen"] for r in resp.context["reigns"]])

    def test_colony_report_hides_queens_when_off(self):
        self._track(False)
        resp = self._report()
        self.assertNotContains(resp, 'id="report_queens"')
        self.assertNotContains(resp, "introduced to colony")
        self.assertFalse(
            [
                e
                for e in resp.context["events"]
                if e["type"] == "A" and e["obj"].transaction_cd >= 11
            ]
        )

    def test_colony_report_no_queen(self):
        resp = self.client.get(reverse("beedb:colReport", args=[self.col2.id, 3]))
        self.assertContains(resp, "No queen recorded in this colony")

    def test_queen_page_lists_colonies(self):
        resp = self.client.get(reverse("beedb:queenDetail", args=[self.qa.id]))
        self.assertContains(resp, 'id="queen_colonies"')
        self.assertContains(resp, "QrepCol")
        self.assertContains(resp, "Not scored")
        resp = self.client.get(reverse("beedb:queenDetail", args=[self.qb.id]))
        self.assertContains(resp, "Now")

    def test_queen_page_with_no_colonies(self):
        q = Queen.objects.create(beek=self.beek, ref="Spare", year=2026)
        resp = self.client.get(reverse("beedb:queenDetail", args=[q.id]))
        self.assertContains(resp, "She hasn't headed a colony yet.")
