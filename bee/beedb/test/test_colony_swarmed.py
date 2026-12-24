"""Card 513: record that a colony swarmed."""

import datetime
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models
from beedb.models import Audit, Queen
from beedb.queens import introduceQueen, removeQueen

NOT_AUTHORISED = "beedb/not_authorised.html"


class ColonySwarmedTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("swarmed_owner")
        cls.other = User.objects.create_user("swarmed_other")
        cls.admin = User.objects.create_user("swarmed_admin", is_staff=True)
        cls.apiary = models.Apiary.objects.create(apiaryID="SwAp", beek=cls.owner)

    def setUp(self):
        self.col = models.Colony.objects.create(
            apiary=self.apiary, colonyID="SwCol", status="C"
        )
        self.url = reverse("beedb:colSwarmed", args=[self.col.id])
        self.client.force_login(self.owner)

    def _swarms(self):
        return Audit.objects.filter(colony=self.col, transaction_cd=15)

    def test_form_starts_on_today(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/colSwarmed.html")
        self.assertEqual(resp.context["form"]["dt"].value(), timezone.localdate())
        self.assertContains(resp, 'type="date"')

    def test_today_records_now(self):
        before = timezone.now()
        resp = self.client.post(
            self.url, {"dt": timezone.localdate().isoformat(), "notes": " Big one "}
        )
        self.assertRedirects(
            resp, reverse("beedb:colDetail", args=[self.col.id]), target_status_code=200
        )
        audit = self._swarms().get()
        self.assertGreaterEqual(audit.dt, before)
        self.assertEqual(audit.beek, self.owner)
        self.assertEqual(audit.apiary, self.apiary)
        self.assertEqual(audit.detail, "Colony SwCol swarmed. Notes: Big one")
        self.col.refresh_from_db()
        self.assertEqual(self.col.status, "C")  # still current
        self.assertGreaterEqual(self.col.lastAction, before)

    def test_earlier_date_recorded_at_midday(self):
        day = timezone.localdate() - datetime.timedelta(days=5)
        self.client.post(self.url, {"dt": day.isoformat(), "notes": ""})
        audit = self._swarms().get()
        local = timezone.localtime(audit.dt)
        self.assertEqual((local.date(), local.hour), (day, 12))
        self.assertEqual(audit.detail, "Colony SwCol swarmed.")

    def test_future_date_refused(self):
        day = timezone.localdate() + datetime.timedelta(days=1)
        resp = self.client.post(self.url, {"dt": day.isoformat(), "notes": ""})
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(
            resp.context["form"], "dt", "The date can't be in the future."
        )
        self.assertFalse(self._swarms().exists())

    def test_today_is_local_date(self):
        # 23:00 UTC on 8 March is 9 March in New Zealand
        utc = datetime.datetime(2026, 3, 8, 23, 0, tzinfo=datetime.timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=utc):
            resp = self.client.post(self.url, {"dt": "2026-03-09", "notes": ""})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(self._swarms().get().dt, utc)

    def test_other_beekeeper_not_authorised(self):
        for user in (self.other, self.admin):
            with self.subTest(user.username):
                self.client.force_login(user)
                resp = self.client.post(
                    self.url, {"dt": timezone.localdate().isoformat(), "notes": ""}
                )
                self.assertTemplateUsed(resp, NOT_AUTHORISED)
        self.assertFalse(self._swarms().exists())

    def test_colony_no_longer_current_goes_back(self):
        self.col.status = "D"
        self.col.save()
        resp = self.client.post(
            self.url, {"dt": timezone.localdate().isoformat(), "notes": ""}
        )
        self.assertRedirects(
            resp, reverse("beedb:colDetail", args=[self.col.id]), target_status_code=200
        )
        self.assertFalse(self._swarms().exists())

    def test_needs_sign_in(self):
        self.client.logout()
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp["Location"])

    def test_menu_offers_it_only_for_current_colony(self):
        detail = reverse("beedb:colDetail", args=[self.col.id])
        self.assertContains(self.client.get(detail), f'href="{self.url}"')
        self.col.status = "D"
        self.col.save()
        self.assertNotContains(self.client.get(detail), f'href="{self.url}"')

    def test_shown_on_colony_report(self):
        self.client.post(
            self.url,
            {"dt": timezone.localdate().isoformat(), "notes": "Into the hedge"},
        )
        resp = self.client.get(reverse("beedb:colReport", args=[self.col.id, 1]))
        self.assertContains(resp, ">Swarmed</span>")
        self.assertContains(resp, "Colony SwCol swarmed. Notes: Into the hedge")

    def test_admin_sees_it_on_colony_report(self):
        self.client.post(self.url, {"dt": timezone.localdate().isoformat()})
        self.client.force_login(self.admin)
        resp = self.client.get(
            reverse("beedb:colReport", args=[self.col.id, 1]) + f"?beek={self.owner.id}"
        )
        self.assertContains(resp, ">Swarmed</span>")


class ColonySwarmedQueenTests(TestCase):
    """What happened to the colony's queen, for a beekeeper who tracks them."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("swarmed_queens")
        cls.beek.profile.trackQueens = True  # type: ignore
        cls.beek.profile.save()  # type: ignore
        cls.ap = models.Apiary.objects.create(apiaryID="SwQAp", beek=cls.beek)

    def setUp(self):
        self.client.force_login(self.beek)
        self.col = models.Colony.objects.create(
            apiary=self.ap, colonyID="SwQCol", status="C"
        )
        self.queen = Queen.objects.create(beek=self.beek, ref="Bea", year=2025)
        introduceQueen(self.beek, self.col, self.queen, "L", timezone.now())
        self.url = reverse("beedb:colSwarmed", args=[self.col.id])

    def _post(self, fate=None, day=None):
        data = {"dt": (day or timezone.localdate()).isoformat(), "notes": ""}
        if fate:
            data["queenFate"] = fate
        return self.client.post(self.url, data)

    def test_asks_about_queen_defaulting_to_left(self):
        resp = self.client.get(self.url)
        form = resp.context["form"]
        self.assertIn("queenFate", form.fields)
        self.assertEqual(form["queenFate"].value(), "left")
        self.assertEqual(form.fields["queenFate"].label, f"Queen {self.queen}")
        self.assertContains(resp, 'id="queen_note"')
        self.assertContains(resp, reverse("beedb:queenDetail", args=[self.queen.id]))

    def test_left_with_swarm_recorded_missing(self):
        day = timezone.localdate() - datetime.timedelta(days=2)
        self._post("left", day)
        self.queen.refresh_from_db()
        self.col.refresh_from_db()
        self.assertEqual(self.queen.status, "M")
        self.assertIsNone(self.queen.colony)
        self.assertFalse(self.col.queenRight)
        audit = Audit.objects.filter(queen=self.queen, transaction_cd=13).get()
        self.assertEqual(audit.detail, "Queen Bea left with a swarm from colony SwQCol")
        self.assertEqual(timezone.localtime(audit.dt).date(), day)
        self.assertEqual(audit.colony, self.col)

    def test_stayed_or_unknown_leaves_her(self):
        for fate in ("stayed", "unknown"):
            with self.subTest(fate):
                self._post(fate)
                self.queen.refresh_from_db()
                self.assertEqual(self.queen.status, "L")
                self.assertEqual(self.queen.colony, self.col)
                self.assertFalse(
                    Audit.objects.filter(queen=self.queen, transaction_cd=13).exists()
                )
        self.assertEqual(
            Audit.objects.filter(colony=self.col, transaction_cd=15).count(), 2
        )

    def test_choice_required(self):
        resp = self._post()
        self.assertEqual(resp.status_code, 200)
        self.assertFormError(
            resp.context["form"], "queenFate", "This field is required."
        )
        self.assertFalse(Audit.objects.filter(transaction_cd=15).exists())

    def test_not_asked_when_not_tracking_queens(self):
        self.beek.profile.trackQueens = False  # type: ignore
        self.beek.profile.save()  # type: ignore
        resp = self.client.get(self.url)
        self.assertNotIn("queenFate", resp.context["form"].fields)
        self.assertNotContains(resp, 'id="queen_note"')
        self._post("left")  # ignored
        self.queen.refresh_from_db()
        self.assertEqual(self.queen.status, "L")

    def test_not_asked_when_colony_has_no_queen(self):
        removeQueen(self.beek, self.queen, "D")
        resp = self.client.get(self.url)
        self.assertNotIn("queenFate", resp.context["form"].fields)
        self.assertEqual(self._post().status_code, 302)
