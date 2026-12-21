"""Card 916 (Queens 4, part of card 18): introduce or replace a colony's
queen, and keep the colony in step when a queen's status changes."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Audit, Queen
from beedb.queens import currentQueen, introduceQueen, setQueenStatus

NOT_AUTHORISED = "beedb/not_authorised.html"


class QueenColonyBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_col")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.other = User.objects.create_user("queen_col_other")
        cls.ap = models.Apiary.objects.create(apiaryID="QcAp", beek=cls.beek)
        cls.col = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QcCol", status="C", queenRight=False
        )
        cls.spare = Queen.objects.create(beek=cls.beek, ref="Spare", year=2025)
        cls.othersQueen = Queen.objects.create(beek=cls.other, ref="NotMine", year=2025)

    def setUp(self):
        self.client.force_login(self.beek)

    def _refresh(self, *objs):
        for o in objs:
            o.refresh_from_db()

    def _codes(self, queen):
        return list(
            Audit.objects.filter(queen=queen)
            .order_by("id")
            .values_list("transaction_cd", flat=True)
        )


class IntroduceQueenTests(QueenColonyBase):
    """The queens.introduceQueen / setQueenStatus rules."""

    def test_introduce_laying_queen(self):
        when = timezone.now()
        introduceQueen(self.beek, self.col, self.spare, "L", when)
        self._refresh(self.spare, self.col)
        self.assertEqual(self.spare.colony, self.col)
        self.assertEqual(self.spare.introducedDt, when)
        self.assertEqual(self.spare.status, "L")
        self.assertTrue(self.col.queenRight)
        self.assertEqual(currentQueen(self.col), self.spare)
        audit = Audit.objects.get(queen=self.spare)
        self.assertEqual(audit.transaction_cd, 11)
        self.assertEqual(audit.colony, self.col)
        self.assertEqual(audit.apiary, self.ap)

    def test_caged_or_virgin_queen_is_not_queen_right_yet(self):
        for status in ("C", "V"):
            with self.subTest(status=status):
                q = Queen.objects.create(beek=self.beek, ref=f"Q{status}", year=2026)
                introduceQueen(self.beek, self.col, q, status, timezone.now())
                self._refresh(self.col)
                self.assertFalse(self.col.queenRight)

    def test_replace_takes_old_queen_out(self):
        introduceQueen(self.beek, self.col, self.spare, "L", timezone.now())
        new = Queen.objects.create(beek=self.beek, ref="New", year=2026)
        introduceQueen(self.beek, self.col, new, "L", timezone.now(), "D")
        self._refresh(self.spare, new, self.col)
        self.assertIsNone(self.spare.colony)
        self.assertEqual(self.spare.status, "D")
        self.assertEqual(self.col.queen_set.get(), new)  # type: ignore
        self.assertEqual(currentQueen(self.col), new)
        self.assertTrue(self.col.queenRight)
        self.assertEqual(self._codes(self.spare), [11, 13])
        self.assertEqual(self._codes(new), [11])

    def test_replaced_or_banked_old_queen_is_code_12(self):
        for status in ("R", "C"):
            with self.subTest(status=status):
                old = Queen.objects.create(
                    beek=self.beek, ref=f"Old{status}", year=2024
                )
                introduceQueen(self.beek, self.col, old, "L", timezone.now())
                new = Queen.objects.create(
                    beek=self.beek, ref=f"New{status}", year=2026
                )
                introduceQueen(self.beek, self.col, new, "L", timezone.now(), status)
                self._refresh(old)
                self.assertIsNone(old.colony)
                self.assertEqual(old.status, status)
                self.assertEqual(self._codes(old), [11, 12])

    def test_status_laying_makes_colony_queen_right(self):
        introduceQueen(self.beek, self.col, self.spare, "C", timezone.now())
        self._refresh(self.spare)
        setQueenStatus(self.beek, self.spare, "L")
        self._refresh(self.spare, self.col)
        self.assertTrue(self.col.queenRight)
        self.assertEqual(self.spare.colony, self.col)
        self.assertEqual(self._codes(self.spare), [11, 14])

    def test_status_dead_takes_her_out(self):
        introduceQueen(self.beek, self.col, self.spare, "L", timezone.now())
        self._refresh(self.spare)
        setQueenStatus(self.beek, self.spare, "D")
        self._refresh(self.spare, self.col)
        self.assertIsNone(self.spare.colony)
        self.assertFalse(self.col.queenRight)
        self.assertIsNone(currentQueen(self.col))
        audit = Audit.objects.filter(queen=self.spare).latest("id")
        self.assertEqual(audit.transaction_cd, 13)
        self.assertEqual(audit.colony, self.col)

    def test_status_superseded_or_sold_is_code_12(self):
        for status in ("S", "X"):
            with self.subTest(status=status):
                q = Queen.objects.create(beek=self.beek, ref=f"Q{status}", year=2025)
                introduceQueen(self.beek, self.col, q, "L", timezone.now())
                self._refresh(q)
                setQueenStatus(self.beek, q, status)
                self._refresh(q)
                self.assertIsNone(q.colony)
                self.assertEqual(self._codes(q), [11, 12])

    def test_same_status_writes_no_history(self):
        setQueenStatus(self.beek, self.spare, "L")
        self.assertEqual(self._codes(self.spare), [])


class ColQueenPageTests(QueenColonyBase):
    def _url(self, col=None):
        return reverse("beedb:colQueen", args=[(col or self.col).id])

    def test_introduce_form_offers_unplaced_own_queens(self):
        placed = Queen.objects.create(beek=self.beek, ref="Placed", year=2025)
        introduceQueen(
            self.beek,
            models.Colony.objects.create(apiary=self.ap, colonyID="Other"),
            placed,
            "L",
            timezone.now(),
        )
        dead = Queen.objects.create(beek=self.beek, ref="Dead", year=2023, status="D")
        resp = self.client.get(self._url())
        self.assertContains(resp, "Introduce a queen")
        form = resp.context["form"]
        choices = list(form.fields["existing"].queryset)
        self.assertEqual(choices, [self.spare])
        self.assertNotIn(placed, choices)
        self.assertNotIn(dead, choices)
        self.assertNotIn(self.othersQueen, choices)
        self.assertNotIn("oldStatus", form.fields)

    def test_introduce_existing_queen(self):
        resp = self.client.post(
            self._url(),
            {"existing": self.spare.id, "arrival": "L", "introducedDt": "2026-01-10"},
        )
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.col.id]))
        self._refresh(self.spare, self.col)
        self.assertEqual(self.spare.colony, self.col)
        self.assertEqual(
            timezone.localtime(self.spare.introducedDt).date(),
            datetime.date(2026, 1, 10),
        )
        self.assertTrue(self.col.queenRight)

    def test_introduce_new_queen(self):
        self.client.post(
            self._url(),
            {
                "ref": "Fresh",
                "year": 2026,
                "markColour": "white",
                "source": "B",
                "arrival": "C",
                "introducedDt": timezone.localdate().isoformat(),
            },
        )
        q = Queen.objects.get(ref="Fresh")
        self.assertEqual(q.beek, self.beek)
        self.assertEqual(q.colony, self.col)
        self.assertEqual((q.status, q.source, q.markColour), ("C", "B", "white"))
        self._refresh(self.col)
        self.assertFalse(self.col.queenRight)

    def test_new_queen_needs_a_year(self):
        # No name is fine (card 925 gives her one); no year isn't.
        resp = self.client.post(
            self._url(), {"year": "", "arrival": "L", "introducedDt": "2026-01-10"}
        )
        self.assertEqual(resp.status_code, 200)
        errors = resp.context["form"].errors
        self.assertNotIn("ref", errors)
        self.assertIn("year", errors)

    def test_date_not_in_future(self):
        future = timezone.localdate() + datetime.timedelta(days=2)
        resp = self.client.post(
            self._url(),
            {
                "existing": self.spare.id,
                "arrival": "L",
                "introducedDt": future.isoformat(),
            },
        )
        self.assertIn("introducedDt", resp.context["form"].errors)

    def test_cannot_introduce_another_beekeepers_queen(self):
        resp = self.client.post(
            self._url(),
            {
                "existing": self.othersQueen.id,
                "arrival": "L",
                "introducedDt": "2026-01-10",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("existing", resp.context["form"].errors)
        self._refresh(self.othersQueen)
        self.assertIsNone(self.othersQueen.colony)

    def test_replace_asks_about_old_queen(self):
        introduceQueen(self.beek, self.col, self.spare, "L", timezone.now())
        resp = self.client.get(self._url())
        self.assertContains(resp, "Replace queen")
        self.assertContains(resp, 'id="queen_current"')
        self.assertIn("oldStatus", resp.context["form"].fields)
        self.client.post(
            self._url(),
            {
                "ref": "Young",
                "year": 2026,
                "arrival": "L",
                "introducedDt": "2026-01-10",
                "oldStatus": "C",
            },
        )
        self._refresh(self.spare)
        self.assertIsNone(self.spare.colony)
        self.assertEqual(self.spare.status, "C")
        self.assertEqual(currentQueen(self.col).ref, "Young")  # type: ignore

    def test_not_for_a_dead_colony(self):
        dead = models.Colony.objects.create(
            apiary=self.ap, colonyID="DeadCol", status="D"
        )
        resp = self.client.get(self._url(dead))
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[dead.id]))

    def test_tracking_off_goes_to_preferences(self):
        self.beek.profile.trackQueens = False  # type: ignore
        self.beek.profile.save()  # type: ignore
        resp = self.client.get(self._url())
        self.assertRedirects(resp, reverse("beedb:queenPrefDetail"))

    def test_other_beekeeper_not_authorised(self):
        self.client.force_login(self.other)
        resp = self.client.get(self._url())
        self.assertTemplateUsed(resp, NOT_AUTHORISED)


class ColonyPageQueenTests(QueenColonyBase):
    def _page(self):
        return self.client.get(reverse("beedb:colDetail", args=[self.col.id]))

    def test_no_queen(self):
        resp = self._page()
        self.assertContains(resp, 'id="col_queen"')
        self.assertContains(resp, "No queen recorded")
        self.assertContains(resp, "Not queen-right")
        self.assertContains(resp, "Introduce queen")

    def test_with_queen(self):
        introduceQueen(self.beek, self.col, self.spare, "L", timezone.now())
        resp = self._page()
        self.assertContains(resp, reverse("beedb:queenDetail", args=[self.spare.id]))
        self.assertContains(resp, "Replace queen")
        self.assertNotContains(resp, "Not queen-right")

    def test_hidden_when_tracking_off(self):
        self.beek.profile.trackQueens = False  # type: ignore
        self.beek.profile.save()  # type: ignore
        self.assertNotContains(self._page(), 'id="col_queen"')

    def test_hidden_from_staff_viewing_with_beek_param(self):
        staff = User.objects.create_user("queen_col_staff", is_staff=True)
        staff.profile.trackQueens = True  # type: ignore
        staff.profile.save()  # type: ignore
        self.client.force_login(staff)
        url = reverse("beedb:colDetail", args=[self.col.id]) + f"?beek={self.beek.id}"
        self.assertNotContains(self.client.get(url), 'id="col_queen"')


class QueenModColonyTests(QueenColonyBase):
    def test_changing_status_to_dead_takes_her_out_of_the_colony(self):
        introduceQueen(self.beek, self.col, self.spare, "L", timezone.now())
        self.client.post(
            reverse("beedb:queenMod", args=[self.spare.id]),
            {"ref": "Spare", "year": 2025, "source": "U", "status": "D"},
        )
        self._refresh(self.spare, self.col)
        self.assertIsNone(self.spare.colony)
        self.assertFalse(self.col.queenRight)
        self.assertEqual(self._codes(self.spare), [11, 13])

    def test_other_changes_keep_her_in_the_colony(self):
        introduceQueen(self.beek, self.col, self.spare, "L", timezone.now())
        self.client.post(
            reverse("beedb:queenMod", args=[self.spare.id]),
            {"ref": "Renamed", "year": 2025, "source": "U", "status": "L"},
        )
        self._refresh(self.spare)
        self.assertEqual(self.spare.ref, "Renamed")
        self.assertEqual(self.spare.colony, self.col)
        self.assertEqual(self._codes(self.spare), [11])
