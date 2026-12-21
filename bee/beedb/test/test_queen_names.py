"""Card 925: a queen without a name gets a default one, "#<year>-<n>"."""

import json

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Queen


class QueenNamesBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_names")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.other = User.objects.create_user("queen_names_other")

    def setUp(self):
        self.client.force_login(self.beek)

    def _queen(self, ref, year=2026, beek=None):
        return Queen.objects.create(beek=beek or self.beek, ref=ref, year=year)


class DefaultRefTests(QueenNamesBase):
    def test_first_of_a_year(self):
        self.assertEqual(Queen.defaultRef(self.beek, 2026), "#2026-1")

    def test_next_after_the_highest(self):
        self._queen("#2026-1")
        self._queen("#2026-4")
        self.assertEqual(Queen.defaultRef(self.beek, 2026), "#2026-5")

    def test_years_counted_separately(self):
        self._queen("#2025-3", year=2025)
        self.assertEqual(Queen.defaultRef(self.beek, 2026), "#2026-1")
        self.assertEqual(Queen.defaultRef(self.beek, 2025), "#2025-4")

    def test_own_names_and_other_beekeepers_ignored(self):
        self._queen("Vera")
        self._queen("#2026-x")
        self._queen("#2026-7 spare")
        self._queen("#2026-9", beek=self.other)
        self.assertEqual(Queen.defaultRef(self.beek, 2026), "#2026-1")

    def test_next_numbers(self):
        self._queen("#2026-2")
        self._queen("#2024-1", year=2024)
        self.assertEqual(Queen.nextDefaultNumbers(self.beek), {2026: 3, 2024: 2})


class QueenFormNameTests(QueenNamesBase):
    url = reverse("beedb:queenAdd")

    def test_name_box_proposes_a_name(self):
        self._queen("#2025-2", year=2025)
        resp = self.client.get(self.url)
        year = timezone.localdate().year
        attrs = resp.context["form"].fields["ref"].widget.attrs
        self.assertEqual(attrs["placeholder"], f"#{year}-1")
        self.assertEqual(json.loads(attrs["data-next"]), {"2025": 3})
        self.assertContains(resp, "press Tab to use the one shown")

    def test_empty_name_gets_the_default(self):
        self._queen("#2025-1", year=2025)
        self.client.post(
            self.url, {"ref": "", "year": 2025, "source": "U", "status": "L"}
        )
        self.assertTrue(Queen.objects.filter(beek=self.beek, ref="#2025-2").exists())

    def test_default_uses_year_from_emerged_date(self):
        self.client.post(
            self.url,
            {
                "ref": "",
                "year": 2026,
                "emergedDt": "2025-11-20",
                "source": "U",
                "status": "L",
            },
        )
        self.assertTrue(Queen.objects.filter(beek=self.beek, ref="#2025-1").exists())

    def test_given_name_kept(self):
        self.client.post(
            self.url, {"ref": "Vera", "year": 2025, "source": "U", "status": "L"}
        )
        self.assertTrue(Queen.objects.filter(beek=self.beek, ref="Vera").exists())

    def test_no_name_and_no_year_asks_for_the_year_only(self):
        resp = self.client.post(
            self.url, {"ref": "", "year": "", "source": "U", "status": "L"}
        )
        errors = resp.context["form"].errors
        self.assertIn("year", errors)
        self.assertNotIn("ref", errors)

    def test_change_page_proposes_for_her_year(self):
        q = self._queen("Vera", year=2024)
        resp = self.client.get(reverse("beedb:queenMod", args=[q.id]))
        attrs = resp.context["form"].fields["ref"].widget.attrs
        self.assertEqual(attrs["placeholder"], "#2024-1")


class IntroduceNameTests(QueenNamesBase):
    def test_new_queen_without_a_name(self):
        ap = models.Apiary.objects.create(apiaryID="QnAp", beek=self.beek)
        col = models.Colony.objects.create(apiary=ap, colonyID="QnCol", status="C")
        url = reverse("beedb:colQueen", args=[col.id])
        resp = self.client.get(url)
        self.assertIn("placeholder", resp.context["form"].fields["ref"].widget.attrs)
        resp = self.client.post(
            url, {"ref": "", "year": 2026, "arrival": "L", "introducedDt": "2026-01-10"}
        )
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[col.id]))
        q = Queen.objects.get(beek=self.beek, colony=col)
        self.assertEqual(q.ref, "#2026-1")
