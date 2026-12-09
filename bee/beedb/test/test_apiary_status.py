"""Card 503: apiaries can be retired (hidden) and reinstated."""

import datetime
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import background, models, seasons


class ApiaryStatusModelTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("as_model_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="AsModelAp", beek=cls.owner)

    def test_new_apiary_is_current(self):
        self.assertEqual(self.apiary.status, "C")
        self.assertFalse(self.apiary.isRetired)
        self.assertIsNone(self.apiary.status_dt)

    def test_can_retire_only_without_current_colonies(self):
        self.assertTrue(self.apiary.canRetire())
        col = models.Colony.objects.create(
            apiary=self.apiary, colonyID="AsModelCol", status="C"
        )
        self.assertFalse(self.apiary.canRetire())
        for status in ("D", "A", "S", "M"):
            with self.subTest(status=status):
                col.status = status
                col.save()
                self.assertTrue(self.apiary.canRetire())

    def test_retired_apiary_cannot_be_retired_again(self):
        self.apiary.status = "R"
        self.assertFalse(self.apiary.canRetire())


class ApiaryRetireViewTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("as_owner")
        cls.empty = models.Apiary.objects.create(apiaryID="AsEmptyAp", beek=cls.owner)
        cls.busy = models.Apiary.objects.create(apiaryID="AsBusyAp", beek=cls.owner)
        cls.col = models.Colony.objects.create(
            apiary=cls.busy, colonyID="AsBusyCol", status="C"
        )
        cls.retired = models.Apiary.objects.create(
            apiaryID="AsRetiredAp", beek=cls.owner, status="R"
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def _url(self, name, ap):
        return reverse(f"beedb:{name}", args=[ap.id])

    def test_retire_page_asks_for_confirmation(self):
        resp = self.client.get(self._url("apRetire", self.empty))
        self.assertTemplateUsed(resp, "beedb/apRetire.html")
        self.assertContains(resp, 'method="POST"')
        self.empty.refresh_from_db()
        self.assertEqual(self.empty.status, "C")

    def test_retire_empty_apiary(self):
        resp = self.client.post(self._url("apRetire", self.empty))
        self.assertRedirects(resp, self._url("apDetail", self.empty))
        self.empty.refresh_from_db()
        self.assertEqual(self.empty.status, "R")
        self.assertIsNotNone(self.empty.status_dt)
        audit = models.Audit.objects.get(apiary=self.empty, transaction_cd=9)
        self.assertEqual(audit.beek, self.owner)

    def test_apiary_with_current_colonies_is_not_retired(self):
        resp = self.client.get(self._url("apRetire", self.busy))
        self.assertContains(resp, "AsBusyCol")
        self.assertNotContains(resp, 'method="POST"')
        resp = self.client.post(self._url("apRetire", self.busy))
        self.assertEqual(resp.status_code, 200)
        self.busy.refresh_from_db()
        self.assertEqual(self.busy.status, "C")
        self.assertFalse(models.Audit.objects.filter(apiary=self.busy).exists())

    def test_retire_page_for_retired_apiary_goes_back(self):
        resp = self.client.get(self._url("apRetire", self.retired))
        self.assertRedirects(resp, self._url("apDetail", self.retired))

    def test_reinstate(self):
        resp = self.client.post(self._url("apReinstate", self.retired))
        self.assertRedirects(resp, self._url("apDetail", self.retired))
        self.retired.refresh_from_db()
        self.assertEqual(self.retired.status, "C")
        self.assertTrue(
            models.Audit.objects.filter(apiary=self.retired, transaction_cd=10).exists()
        )

    def test_reinstate_only_on_post(self):
        resp = self.client.get(self._url("apReinstate", self.retired))
        self.assertRedirects(resp, self._url("apDetail", self.retired))
        self.retired.refresh_from_db()
        self.assertEqual(self.retired.status, "R")

    def test_reinstate_current_apiary_changes_nothing(self):
        self.client.post(self._url("apReinstate", self.empty))
        self.assertFalse(models.Audit.objects.filter(apiary=self.empty).exists())

    def test_apiary_list_hides_retired(self):
        resp = self.client.get(reverse("beedb:index"))
        self.assertEqual(list(resp.context["apList"]), [self.busy, self.empty])
        self.assertEqual(list(resp.context["retiredList"]), [self.retired])
        self.assertContains(resp, "Show retired apiaries (1)")
        self.assertContains(resp, "AsRetiredAp (retired)")

    def test_no_retired_section_when_none_retired(self):
        self.retired.delete()
        resp = self.client.get(reverse("beedb:index"))
        self.assertNotContains(resp, "Show retired apiaries")

    def test_detail_page_actions_follow_status(self):
        resp = self.client.get(self._url("apDetail", self.empty))
        self.assertContains(resp, self._url("apRetire", self.empty))
        self.assertContains(resp, reverse("beedb:colAdd", args=[self.empty.id, 0]))
        self.assertNotContains(resp, self._url("apReinstate", self.empty))

        resp = self.client.get(self._url("apDetail", self.retired))
        self.assertContains(resp, "Retired")
        self.assertContains(resp, self._url("apReinstate", self.retired))
        self.assertNotContains(resp, self._url("apRetire", self.retired))
        self.assertNotContains(resp, reverse("beedb:colAdd", args=[self.retired.id, 0]))

    def test_retire_action_hidden_while_colonies_are_current(self):
        resp = self.client.get(self._url("apDetail", self.busy))
        self.assertNotContains(resp, self._url("apRetire", self.busy))
        self.col.status = "D"
        self.col.save()
        resp = self.client.get(self._url("apDetail", self.busy))
        self.assertContains(resp, self._url("apRetire", self.busy))

    def test_no_colonies_added_to_retired_apiary(self):
        url = reverse("beedb:colAdd", args=[self.retired.id, 3])
        resp = self.client.post(url, {"colonyName": "AsNewCol", "size": 3})
        self.assertRedirects(resp, self._url("apDetail", self.retired))
        self.assertFalse(models.Colony.objects.filter(colonyID="AsNewCol").exists())

    def test_colonies_not_moved_to_retired_apiary(self):
        resp = self.client.get(reverse("beedb:colMoveChoose", args=[self.col.id]))
        self.assertEqual(list(resp.context["apList"]), [self.empty])

        url = reverse("beedb:colMoveSelect", args=[self.col.id, self.retired.id])
        resp = self.client.post(url)
        self.assertRedirects(resp, reverse("beedb:colMoveChoose", args=[self.col.id]))
        self.col.refresh_from_db()
        self.assertEqual(self.col.apiary, self.busy)


class InspectionSeasonTests(TestCase):
    serialized_rollback = True

    def test_season_uses_a_current_apiary_first(self):
        beek = User.objects.create_user("as_season")
        # Alphabetically first, but retired and in the other hemisphere.
        models.Apiary.objects.create(
            apiaryID="AAA north", beek=beek, latitude=51, status="R"
        )
        models.Apiary.objects.create(apiaryID="ZZZ south", beek=beek, latitude=-37)
        with mock.patch.object(seasons, "seasonCheck", return_value=1) as check:
            background.currentInspectionCycle(beek)
        self.assertEqual(check.call_args.args[0], -37)


class RetiredApiaryReportTests(TestCase):
    """Reports offer current apiaries and those retired in the last 12 months."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("as_report_owner")
        now = timezone.now()
        cls.current = models.Apiary.objects.create(
            apiaryID="AsRepCurrent", beek=cls.owner
        )
        cls.recent = models.Apiary.objects.create(
            apiaryID="AsRepRecent",
            beek=cls.owner,
            status="R",
            status_dt=now - datetime.timedelta(days=300),
        )
        cls.old = models.Apiary.objects.create(
            apiaryID="AsRepOld",
            beek=cls.owner,
            status="R",
            status_dt=now - datetime.timedelta(days=400),
        )
        # Someone else's apiary never appears.
        models.Apiary.objects.create(
            apiaryID="AsRepOther", beek=User.objects.create_user("as_report_other")
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_for_reports_queryset(self):
        self.assertEqual(
            list(models.Apiary.objects.forReports(self.owner)),
            [self.current, self.recent],
        )

    def test_boundary_is_365_days(self):
        self.old.status_dt = timezone.now() - datetime.timedelta(days=364)
        self.old.save()
        self.assertIn(self.old, models.Apiary.objects.forReports(self.owner))

    def test_apiary_report_chooser(self):
        resp = self.client.get(reverse("beedb:apReportChoose"))
        self.assertEqual(list(resp.context["apList"]), [self.current, self.recent])
        self.assertContains(resp, "(retired ")
        self.assertNotContains(resp, "AsRepOld")

    def test_colony_report_chooser(self):
        resp = self.client.get(reverse("beedb:colReportChoose"))
        shown = [a["apiary"] for a in resp.context["apList"]]
        self.assertEqual(shown, [self.current, self.recent])
        self.assertNotContains(resp, "AsRepOld")

    def test_retiring_sets_the_date_used_by_reports(self):
        self.client.post(reverse("beedb:apRetire", args=[self.current.id]))
        self.current.refresh_from_db()
        self.assertAlmostEqual(
            self.current.status_dt,
            timezone.now(),
            delta=datetime.timedelta(minutes=1),
        )
        self.assertIn(self.current, models.Apiary.objects.forReports(self.owner))


class ApiaryFormLabelTests(TestCase):
    """Card 751: the add/edit apiary form shows readable labels."""

    def test_labels(self):
        from beedb.forms import ApiaryAddForm

        form = ApiaryAddForm()
        self.assertEqual(form["apiaryID"].label, "Apiary name")
        self.assertEqual(form["descr"].label, "Description")
        self.assertEqual(form["residentPhone"].label, "Phone")
