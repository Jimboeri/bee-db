"""Card 915 (Queens 3, part of card 18): queen register pages."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Queen

NOT_AUTHORISED = "beedb/not_authorised.html"


class QueenPagesBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_pages")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.other = User.objects.create_user("queen_pages_other")
        cls.ap = models.Apiary.objects.create(apiaryID="QpAp", beek=cls.beek)
        cls.col = models.Colony.objects.create(apiary=cls.ap, colonyID="QpCol")
        cls.laying = Queen.objects.create(
            beek=cls.beek, ref="Layla", year=2025, colony=cls.col, markColour="blue"
        )
        cls.dead = Queen.objects.create(
            beek=cls.beek, ref="Gone", year=2023, status="D"
        )
        cls.othersQueen = Queen.objects.create(beek=cls.other, ref="NotMine", year=2025)

    def setUp(self):
        self.client.force_login(self.beek)

    def _post(self, url, **data):
        base = {"ref": "Nova", "year": 2026, "source": "O", "status": "L"}
        base.update(data)
        return self.client.post(url, base)


class TrackingOffTests(QueenPagesBase):
    def test_every_queen_page_goes_to_queen_preferences(self):
        self.beek.profile.trackQueens = False  # type: ignore
        self.beek.profile.save()  # type: ignore
        pref = reverse("beedb:queenPrefDetail")
        for url in (
            reverse("beedb:queenList"),
            reverse("beedb:queenAdd"),
            reverse("beedb:queenDetail", args=[self.laying.id]),
            reverse("beedb:queenMod", args=[self.laying.id]),
        ):
            with self.subTest(url=url):
                resp = self.client.get(url, follow=True)
                self.assertRedirects(resp, pref)
                self.assertContains(resp, "Queen tracking is off.")
        # Turning tracking off keeps the records.
        self.assertTrue(Queen.objects.filter(pk=self.laying.pk).exists())

    def test_no_menu_entry(self):
        self.beek.profile.trackQueens = False  # type: ignore
        self.beek.profile.save()  # type: ignore
        resp = self.client.get(reverse("beedb:reports"))
        self.assertNotContains(resp, 'id="nav_queens"')


class QueenListTests(QueenPagesBase):
    url = reverse("beedb:queenList")

    def test_menu_entry(self):
        resp = self.client.get(reverse("beedb:reports"))
        self.assertContains(resp, 'id="nav_queens"')
        self.assertContains(resp, f'href="{self.url}"')

    def test_current_queens_only_by_default(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, "Layla")
        self.assertContains(resp, "QpCol")
        self.assertContains(resp, "Blue")
        self.assertNotContains(resp, "Gone")
        self.assertNotContains(resp, "NotMine")

    def test_show_all(self):
        resp = self.client.get(self.url + "?show=all")
        self.assertContains(resp, "Layla")
        self.assertContains(resp, "Gone")
        self.assertNotContains(resp, "NotMine")

    def test_no_queens(self):
        self.client.force_login(self.other)
        self.other.profile.trackQueens = True  # type: ignore
        self.other.profile.save()  # type: ignore
        self.othersQueen.status = "D"
        self.othersQueen.save()
        resp = self.client.get(self.url)
        self.assertContains(resp, "You have no current queens recorded.")


class QueenAddTests(QueenPagesBase):
    url = reverse("beedb:queenAdd")

    def test_form_suggests_this_year_and_colour(self):
        resp = self.client.get(self.url)
        form = resp.context["form"]
        year = timezone.localdate().year
        self.assertEqual(form["year"].value(), year)
        self.assertEqual(form["markColour"].value(), models.markColourForYear(year))

    def test_mother_choices_are_own_queens(self):
        resp = self.client.get(self.url)
        mothers = list(resp.context["form"].fields["mother"].queryset)
        self.assertIn(self.laying, mothers)
        self.assertNotIn(self.othersQueen, mothers)

    def test_add(self):
        resp = self._post(self.url, mother=self.laying.id, clipped="on")
        q = Queen.objects.get(ref="Nova")
        self.assertRedirects(resp, reverse("beedb:queenDetail", args=[q.id]))
        self.assertEqual(q.beek, self.beek)
        self.assertEqual(q.mother, self.laying)
        self.assertIs(q.clipped, True)
        self.assertIsNone(q.colony)

    def test_cannot_pick_another_beekeepers_queen_as_mother(self):
        resp = self._post(self.url, mother=self.othersQueen.id)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors["mother"])
        self.assertFalse(Queen.objects.filter(ref="Nova").exists())

    def test_emerged_date_sets_the_year(self):
        """A queen from last season, with this year left in the year box."""
        resp = self._post(self.url, year=2026, emergedDt="2025-11-20")
        q = Queen.objects.get(ref="Nova")
        self.assertRedirects(resp, reverse("beedb:queenDetail", args=[q.id]))
        self.assertEqual(q.year, 2025)
        self.assertEqual(q.emergedDt, datetime.date(2025, 11, 20))

    def test_emerged_date_without_year(self):
        self._post(self.url, year="", emergedDt="2025-11-20")
        self.assertEqual(Queen.objects.get(ref="Nova").year, 2025)

    def test_year_or_date_needed(self):
        resp = self._post(self.url, year="")
        self.assertEqual(
            resp.context["form"].errors["year"],
            ["Enter the year she emerged, or the date."],
        )
        self.assertFalse(Queen.objects.filter(ref="Nova").exists())

    def test_year_out_of_range_without_date(self):
        resp = self._post(self.url, year=25)
        self.assertTrue(resp.context["form"].errors["year"])

    def test_emerged_date_not_in_future(self):
        future = timezone.localdate() + datetime.timedelta(days=2)
        resp = self._post(self.url, year=future.year, emergedDt=future.isoformat())
        self.assertIn("future", str(resp.context["form"].errors["emergedDt"]))


class QueenDetailTests(QueenPagesBase):
    def test_shows_queen_colony_and_daughters(self):
        d = Queen.objects.create(
            beek=self.beek, ref="Dotty", year=2026, mother=self.laying
        )
        resp = self.client.get(reverse("beedb:queenDetail", args=[self.laying.id]))
        self.assertContains(
            resp, '<h1 class="bd-page-title">Queen Layla</h1>', html=True
        )
        self.assertContains(resp, "QpCol")
        self.assertContains(resp, reverse("beedb:queenDetail", args=[d.id]))
        self.assertContains(resp, reverse("beedb:queenMod", args=[self.laying.id]))

    def test_other_beekeepers_queen_not_authorised(self):
        resp = self.client.get(reverse("beedb:queenDetail", args=[self.othersQueen.id]))
        self.assertTemplateUsed(resp, NOT_AUTHORISED)


class QueenModTests(QueenPagesBase):
    def _url(self, q):
        return reverse("beedb:queenMod", args=[q.id])

    def test_mother_choices_leave_her_out(self):
        resp = self.client.get(self._url(self.laying))
        mothers = list(resp.context["form"].fields["mother"].queryset)
        self.assertNotIn(self.laying, mothers)
        self.assertIn(self.dead, mothers)

    def test_change_keeps_colony(self):
        resp = self._post(self._url(self.laying), ref="Layla II", year=2025)
        self.assertRedirects(resp, reverse("beedb:queenDetail", args=[self.laying.id]))
        self.laying.refresh_from_db()
        self.assertEqual(self.laying.ref, "Layla II")
        self.assertEqual(self.laying.colony, self.col)
        self.assertFalse(models.Audit.objects.filter(queen=self.laying).exists())

    def test_status_change_is_recorded(self):
        before = self.laying.statusDt
        self._post(self._url(self.laying), ref="Layla", year=2025, status="C")
        self.laying.refresh_from_db()
        self.assertEqual(self.laying.status, "C")
        self.assertGreater(self.laying.statusDt, before)
        audit = models.Audit.objects.get(queen=self.laying)
        self.assertEqual(audit.transaction_cd, 14)
        self.assertEqual(audit.colony, self.col)
        self.assertEqual(audit.apiary, self.ap)
        self.assertIn("from Laying to Caged or banked", audit.detail)

    def test_other_beekeepers_queen_not_changed(self):
        resp = self._post(self._url(self.othersQueen), ref="Hacked")
        self.assertTemplateUsed(resp, NOT_AUTHORISED)
        self.othersQueen.refresh_from_db()
        self.assertEqual(self.othersQueen.ref, "NotMine")
