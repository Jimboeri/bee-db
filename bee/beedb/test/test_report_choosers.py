"""Card 957: the reports menu and the two report choosers share one list style."""

import datetime
import re

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models


def itemClass(html, label):
    """The class of the list-group button whose text starts with label."""
    match = re.search(
        r'<button type="submit"[^>]*class="([^"]*)"[^>]*>\s*' + re.escape(label), html
    )
    assert match, f"no button for {label}"
    return match.group(1)


class ReportChooserTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("rc_owner")
        now = timezone.now()
        cls.current = models.Apiary.objects.create(apiaryID="RcCurrent", beek=cls.owner)
        cls.retired = models.Apiary.objects.create(
            apiaryID="RcRetired",
            beek=cls.owner,
            status="R",
            status_dt=now - datetime.timedelta(days=30),
        )
        cls.live = models.Colony.objects.create(
            apiary=cls.current, colonyID="RcLive", status="C"
        )
        cls.dead = models.Colony.objects.create(
            apiary=cls.current, colonyID="RcDead", status="D", lastAction=now
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_menu_lists_each_report_with_a_description(self):
        resp = self.client.get(reverse("beedb:reports"))
        html = resp.content.decode()
        self.assertIn('id="report_list" class="list-group"', html)
        for name in ("colReportChoose", "apReportChoose", "honeyReport", "purchSales"):
            self.assertIn(
                f'href="{reverse("beedb:" + name)}" class="list-group-item list-group-item-action"',
                html,
            )
        self.assertEqual(html.count('<small class="text-body-secondary">'), 4)

    def test_time_frame_is_a_bootstrap_select(self):
        for name in ("apReportChoose", "colReportChoose"):
            resp = self.client.get(reverse("beedb:" + name))
            self.assertContains(resp, 'class="form-select"')
            self.assertContains(resp, ">Time frame</label>")
            self.assertContains(resp, '<option value="3" selected>1 year</option>')

    def test_apiary_chooser_tells_current_from_retired(self):
        html = self.client.get(reverse("beedb:apReportChoose")).content.decode()
        self.assertIn("list-group-item-warning", itemClass(html, "RcCurrent"))
        self.assertIn("list-group-item-secondary", itemClass(html, "RcRetired"))
        self.assertNotIn("w3-amber", html)

    def test_colony_chooser_tells_current_from_gone(self):
        html = self.client.get(reverse("beedb:colReportChoose")).content.decode()
        self.assertIn("list-group-item-warning", itemClass(html, "RcLive"))
        self.assertIn("list-group-item-secondary", itemClass(html, "RcDead"))
        self.assertNotIn("w3-pale-red", html)
        self.assertNotIn("javascript:", html)

    def test_choosing_an_apiary_opens_its_report(self):
        resp = self.client.post(
            reverse("beedb:apReportChoose"), {"duration": "2", "apID": self.current.id}
        )
        self.assertRedirects(
            resp,
            reverse("beedb:apReport", args=[self.current.id, 2]),
            fetch_redirect_response=False,
        )

    def test_choosing_a_colony_opens_its_report(self):
        resp = self.client.post(
            reverse("beedb:colReportChoose"), {"duration": "4", "colID": self.dead.id}
        )
        self.assertRedirects(
            resp,
            reverse("beedb:colReport", args=[self.dead.id, 4]),
            fetch_redirect_response=False,
        )
