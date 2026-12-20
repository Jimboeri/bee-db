"""Card 914 (Queens 2, part of card 18): the Queen model."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.core.exceptions import ValidationError  # type: ignore
from django.test import TestCase  # type: ignore

from beedb import models
from beedb.models import Queen, markColourForYear


class MarkColourTests(TestCase):
    def test_colour_for_each_last_digit(self):
        expected = {
            2021: "white",
            2026: "white",
            2022: "yellow",
            2027: "yellow",
            2023: "red",
            2028: "red",
            2024: "green",
            2029: "green",
            2025: "blue",
            2030: "blue",
        }
        for year, colour in expected.items():
            with self.subTest(year=year):
                self.assertEqual(markColourForYear(year), colour)

    def test_every_suggested_colour_is_a_choice(self):
        choices = {c for c, _ in Queen.MARK_CHOICES}
        for year in range(2020, 2030):
            self.assertIn(markColourForYear(year), choices)


class QueenModelTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_model")
        cls.ap = models.Apiary.objects.create(apiaryID="QueenAp", beek=cls.beek)
        cls.col = models.Colony.objects.create(apiary=cls.ap, colonyID="QueenCol")

    def _queen(self, **kw):
        kw.setdefault("beek", self.beek)
        kw.setdefault("ref", "Vera")
        kw.setdefault("year", 2025)
        return Queen.objects.create(**kw)

    def test_defaults(self):
        q = self._queen()
        self.assertIsNone(q.colony)
        self.assertEqual(q.markColour, "")
        self.assertIs(q.clipped, False)
        self.assertEqual(q.source, "U")
        self.assertEqual(q.status, "L")
        self.assertIsNotNone(q.statusDt)
        self.assertIsNone(q.mother)

    def test_str(self):
        self.assertEqual(str(self._queen()), "Vera (2025)")

    def test_suggested_colour(self):
        self.assertEqual(self._queen(year=2026).suggestedColour(), "white")

    def test_current_statuses(self):
        for status, _ in Queen.STATUS_CHOICES:
            with self.subTest(status=status):
                q = Queen(status=status)
                self.assertEqual(q.isCurrent(), status in ("L", "V", "C"))

    def test_age_from_year(self):
        q = self._queen(year=2024)
        self.assertEqual(q.ageYears(datetime.date(2024, 12, 1)), 0)
        self.assertEqual(q.ageYears(datetime.date(2026, 1, 1)), 2)

    def test_age_from_emerged_date(self):
        q = self._queen(year=2024, emergedDt=datetime.date(2024, 11, 20))
        self.assertEqual(q.ageYears(datetime.date(2025, 11, 19)), 0)
        self.assertEqual(q.ageYears(datetime.date(2025, 11, 20)), 1)

    def test_age_never_negative(self):
        self.assertEqual(self._queen(year=2030).ageYears(datetime.date(2026, 1, 1)), 0)

    def test_year_range_validated(self):
        q = Queen(beek=self.beek, ref="Old", year=1900)
        with self.assertRaises(ValidationError):
            q.full_clean()

    def test_mother_and_daughters(self):
        mum = self._queen(ref="Mum", year=2023)
        d = self._queen(ref="Daughter", mother=mum)
        self.assertEqual(list(mum.daughters.all()), [d])  # type: ignore
        mum.delete()
        d.refresh_from_db()
        self.assertIsNone(d.mother)

    def test_colony_deleted_keeps_queen(self):
        col = models.Colony.objects.create(apiary=self.ap, colonyID="Gone")
        q = self._queen(colony=col)
        self.assertEqual(list(col.queen_set.all()), [q])  # type: ignore
        col.delete()
        q.refresh_from_db()
        self.assertIsNone(q.colony)

    def test_audit_keeps_row_when_queen_deleted(self):
        q = self._queen()
        a = models.Audit.objects.create(
            beek=self.beek, colony=self.col, queen=q, transaction_cd=11
        )
        q.delete()
        a.refresh_from_db()
        self.assertIsNone(a.queen)

    def test_deleting_beek_deletes_queens(self):
        beek = User.objects.create_user("queen_gone")
        Queen.objects.create(beek=beek, ref="Bye", year=2025)
        beek.delete()
        self.assertFalse(Queen.objects.filter(ref="Bye").exists())

    def test_ordering_newest_first(self):
        self._queen(ref="B", year=2024)
        self._queen(ref="A", year=2026)
        self._queen(ref="C", year=2026)
        refs = list(Queen.objects.filter(beek=self.beek).values_list("ref", flat=True))
        self.assertEqual(refs, ["A", "C", "B"])
