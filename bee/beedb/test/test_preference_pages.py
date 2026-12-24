"""Card 511: inspection and communication preferences on one page each."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import background, models


class PreferencePagesBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("pref_pages", first_name="Pat")

    def setUp(self):
        self.client.force_login(self.beek)

    def _profile(self):
        return models.Profile.objects.get(user=self.beek)


class InspectPrefTests(PreferencePagesBase):
    url = reverse("beedb:inspectPrefDetail")

    def test_page_is_the_form_with_current_values(self):
        resp = self.client.get(self.url)
        self.assertContains(
            resp, '<h1 class="bd-page-title">Inspection preferences</h1>', html=True
        )
        self.assertContains(resp, 'name="inspectPeriodSpring"')
        self.assertContains(resp, 'value="60"')  # winter default
        self.assertContains(resp, 'value="Save changes"')

    def test_save_changes_and_says_so(self):
        resp = self.client.post(
            self.url,
            {
                "inspectPeriodSpring": 5,
                "inspectPeriodSummer": 10,
                "inspectPeriodAutumn": 21,
                "inspectPeriodWinter": 45,
            },
            follow=True,
        )
        self.assertRedirects(resp, self.url)
        self.assertContains(resp, "Inspection preferences saved.")
        p = self._profile()
        self.assertEqual(
            (
                p.inspectPeriodSpring,
                p.inspectPeriodSummer,
                p.inspectPeriodAutumn,
                p.inspectPeriodWinter,
            ),
            (5, 10, 21, 45),
        )

    def test_invalid_value_shows_errors_and_saves_nothing(self):
        resp = self.client.post(self.url, {"inspectPeriodSpring": "lots"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors)
        self.assertNotContains(resp, "saved.")
        self.assertEqual(self._profile().inspectPeriodSpring, 7)

    def test_old_edit_address_redirects(self):
        resp = self.client.get(reverse("beedb:inspectPrefMod"))
        self.assertRedirects(resp, self.url)

    def test_menu_highlights_current_page(self):
        resp = self.client.get(self.url)
        self.assertContains(
            resp,
            f'<a class="nav-link active" href="{self.url}">Inspection preferences</a>',
            html=True,
        )


class CommsPrefTests(PreferencePagesBase):
    url = reverse("beedb:commsPrefDetail")

    def test_page_explains_the_emails(self):
        # The background's defaults: Friday (4) from 8am.
        models.Config.objects.update_or_create(
            key="commsWeeklyDay", defaults={"configValue": 4}
        )
        models.Config.objects.update_or_create(
            key="lstWeekly", defaults={"configValue": 8}
        )
        resp = self.client.get(self.url)
        self.assertContains(
            resp, '<h1 class="bd-page-title">Communication preferences</h1>', html=True
        )
        self.assertContains(resp, "Send me the weekly summary email")
        self.assertContains(resp, "Sent every Friday from 8:00")
        self.assertContains(resp, "Reminder emails")
        self.assertContains(resp, "Not sent to you yet.")

    def test_schedule_follows_config(self):
        models.Config.objects.update_or_create(
            key="commsWeeklyDay", defaults={"configValue": 0}
        )
        models.Config.objects.update_or_create(
            key="lstWeekly", defaults={"configValue": 7}
        )
        resp = self.client.get(self.url)
        self.assertContains(resp, "Sent every Monday from 7:00")

    def test_turn_on_and_off(self):
        resp = self.client.post(self.url, {"commsWeeklySummary": "on"}, follow=True)
        self.assertRedirects(resp, self.url)
        self.assertContains(resp, "Communication preferences saved.")
        self.assertTrue(self._profile().commsWeeklySummary)
        self.client.post(self.url, {})
        self.assertFalse(self._profile().commsWeeklySummary)

    def test_shows_last_sent_date(self):
        p = self._profile()
        p.commsLstWeeklyEmail = timezone.make_aware(datetime.datetime(2026, 11, 27, 8))
        p.save()
        resp = self.client.get(self.url)
        self.assertContains(resp, "Last sent Fri 27 Nov 2026.")

    def test_old_edit_address_redirects(self):
        resp = self.client.get(reverse("beedb:commsPrefMod"))
        self.assertRedirects(resp, self.url)

    def test_anonymous_redirected_to_login(self):
        self.client.logout()
        for url in (self.url, reverse("beedb:inspectPrefDetail")):
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 302)
                self.assertIn("login", resp.url)


class WeeklySummaryLastSentTests(TestCase):
    serialized_rollback = True

    def test_sending_records_last_sent(self):
        beek = User.objects.create_user("pref_last_sent")
        beek.profile.commsWeeklySummary = True  # type: ignore
        beek.profile.save()  # type: ignore
        ap = models.Apiary.objects.create(apiaryID="LastSentAp", beek=beek)
        models.Colony.objects.create(apiary=ap, colonyID="LastSentCol", status="C")
        before = timezone.now()
        background.procWeeklyReminders()
        p = models.Profile.objects.get(user=beek)
        self.assertGreaterEqual(p.commsLstWeeklyEmail, before)
