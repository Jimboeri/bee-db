"""Card 917 (Queens 5, part of card 18): a colony's queen when the colony
dies, absconds or is sold or given away."""

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Audit, Queen
from beedb.queens import colonyLeaves, introduceQueen


class QueenColonyEventsBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_events")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.ap = models.Apiary.objects.create(apiaryID="QeAp", beek=cls.beek)

    def setUp(self):
        self.client.force_login(self.beek)
        self.col = models.Colony.objects.create(
            apiary=self.ap, colonyID="QeCol", status="C"
        )
        self.queen = Queen.objects.create(beek=self.beek, ref="Bea", year=2025)
        introduceQueen(self.beek, self.col, self.queen, "L", timezone.now())

    def _trackingOff(self):
        self.beek.profile.trackQueens = False  # type: ignore
        self.beek.profile.save()  # type: ignore

    def _lastAudit(self):
        return Audit.objects.filter(queen=self.queen).latest("id")

    def _dead(self, status):
        return self.client.post(
            reverse("beedb:colDead", args=[self.col.id]),
            {"status": status, "notes": "Gone"},
        )

    def _sell(self, name="Sam Buyer"):
        return self.client.post(
            reverse("beedb:colTransfer", args=[self.col.id]),
            {"dt": "2026-01-10", "beek_name": name},
        )


class ColonyLeavesTests(QueenColonyEventsBase):
    def test_no_queen_recorded(self):
        col = models.Colony.objects.create(apiary=self.ap, colonyID="Empty")
        self.assertIsNone(colonyLeaves(self.beek, col, "D", "died"))

    def test_takes_current_queen_out(self):
        self.assertEqual(colonyLeaves(self.beek, self.col, "D", "died"), self.queen)
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.status, "D")
        self.assertIsNone(self.queen.colony)
        self.assertEqual(self._lastAudit().detail, "Queen Bea died")

    def test_colony_name_with_braces(self):
        self.col.colonyID = "Odd {name}"
        self.col.save()
        colonyLeaves(self.beek, self.col, "D", f"died with colony {self.col.colonyID}")
        self.assertEqual(
            self._lastAudit().detail, "Queen Bea died with colony Odd {name}"
        )


class ColonyDeadTests(QueenColonyEventsBase):
    def test_page_mentions_the_queen(self):
        resp = self.client.get(reverse("beedb:colDead", args=[self.col.id]))
        self.assertContains(resp, 'id="queen_note"')
        self.assertContains(resp, reverse("beedb:queenDetail", args=[self.queen.id]))

    def test_page_quiet_when_tracking_off(self):
        self._trackingOff()
        resp = self.client.get(reverse("beedb:colDead", args=[self.col.id]))
        self.assertNotContains(resp, 'id="queen_note"')

    def test_colony_died_queen_dead(self):
        self._dead("D")
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.status, "D")
        self.assertIsNone(self.queen.colony)
        audit = self._lastAudit()
        self.assertEqual(audit.transaction_cd, 13)
        self.assertEqual(audit.colony, self.col)
        self.assertEqual(audit.detail, "Queen Bea died with colony QeCol")
        self.col.refresh_from_db()
        self.assertEqual(self.col.status, "D")
        self.assertFalse(self.col.queenRight)

    def test_colony_absconded_queen_missing(self):
        self._dead("A")
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.status, "M")
        self.assertIsNone(self.queen.colony)
        self.assertEqual(self._lastAudit().transaction_cd, 13)

    def test_tracking_off_still_keeps_records_right(self):
        self._trackingOff()
        self._dead("D")
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.status, "D")
        self.assertIsNone(self.queen.colony)

    def test_no_queen_no_queen_history(self):
        col = models.Colony.objects.create(apiary=self.ap, colonyID="NoQ", status="C")
        self.client.post(
            reverse("beedb:colDead", args=[col.id]), {"status": "D", "notes": ""}
        )
        self.assertFalse(
            Audit.objects.filter(colony=col, transaction_cd__in=[12, 13]).exists()
        )

    def test_other_queens_untouched(self):
        other = Queen.objects.create(beek=self.beek, ref="Elsewhere", year=2025)
        self._dead("D")
        other.refresh_from_db()
        self.assertEqual(other.status, "L")


class ColonyTransferTests(QueenColonyEventsBase):
    def test_page_mentions_the_queen(self):
        resp = self.client.get(reverse("beedb:colTransfer", args=[self.col.id]))
        self.assertContains(resp, 'id="queen_note"')
        self.assertContains(resp, "goes with the colony")

    def test_sold_queen_goes_with_colony(self):
        self._sell()
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.status, "X")
        self.assertIsNone(self.queen.colony)
        audit = self._lastAudit()
        self.assertEqual(audit.transaction_cd, 12)
        self.assertEqual(audit.colony, self.col)
        self.assertEqual(audit.detail, "Queen Bea went with colony QeCol to Sam Buyer")
        self.col.refresh_from_db()
        self.assertEqual(self.col.status, "S")

    def test_sold_without_a_name(self):
        self._sell(name="")
        self.assertEqual(
            self._lastAudit().detail,
            "Queen Bea went with colony QeCol to another beekeeper",
        )

    def test_tracking_off_still_keeps_records_right(self):
        self._trackingOff()
        self._sell()
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.status, "X")
