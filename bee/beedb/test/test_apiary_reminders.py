"""Cards 338 and 524: reminders on the apiary page and apiary-level reminders."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import background, models

NOT_AUTHORISED = "beedb/not_authorised.html"


class ApiaryReminderBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("ap_rem_owner")
        cls.other = User.objects.create_user("ap_rem_other")
        cls.admin = User.objects.create_user("ap_rem_admin", is_staff=True)
        cls.apiary = models.Apiary.objects.create(apiaryID="RemAp", beek=cls.owner)
        cls.apiary2 = models.Apiary.objects.create(apiaryID="RemAp2", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="RemCol", status="C"
        )
        cls.deadCol = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="RemDead", status="D"
        )

    def _diary(self, subject, days=1, colony=None, apiary=None, **kwargs):
        return models.Diary.objects.create(
            beek=self.owner,
            apiary=apiary or self.apiary,
            colony=colony,
            subject=subject,
            dueDt=timezone.now() + datetime.timedelta(days=days),
            **kwargs,
        )


class OpenRemindersTests(ApiaryReminderBase):
    def test_apiary_and_current_colony_reminders_soonest_first(self):
        self._diary("ColLater", days=5, colony=self.colony)
        self._diary("ApSooner", days=2)
        self._diary("Overdue", days=-1, colony=self.colony)
        subjects = [d.subject for d in self.apiary.openReminders()]
        self.assertEqual(subjects, ["Overdue", "ApSooner", "ColLater"])

    def test_leaves_out_completed_dead_colony_and_other_apiary(self):
        self._diary("Done", completed=True)
        self._diary("DeadCol", colony=self.deadCol)
        self._diary("OtherAp", apiary=self.apiary2)
        self.assertEqual(list(self.apiary.openReminders()), [])

    def test_moved_colony_reminders_follow_the_colony(self):
        # Reminder made while the colony was in apiary2 (diary.apiary is stale).
        self._diary("Moved", colony=self.colony, apiary=self.apiary2)
        self.assertEqual([d.subject for d in self.apiary.openReminders()], ["Moved"])
        self.assertEqual(list(self.apiary2.openReminders()), [])


class ApDetailRemindersTests(ApiaryReminderBase):
    def _get(self, user=None, query=""):
        self.client.force_login(user or self.owner)
        return self.client.get(reverse("beedb:apDetail", args=[self.apiary.id]) + query)

    def test_no_section_without_reminders(self):
        self.assertNotContains(self._get(), 'id="ap_reminders"')

    def test_section_lists_reminders_with_colony_and_overdue_badge(self):
        ap = self._diary("Check the gate")
        col = self._diary("Feed RemCol", days=-2, colony=self.colony)
        resp = self._get()
        self.assertContains(resp, 'id="ap_reminders"')
        self.assertContains(resp, "Check the gate")
        self.assertContains(resp, "<em>Apiary</em>")
        self.assertContains(resp, "Feed RemCol")
        self.assertContains(resp, reverse("beedb:diaryDetail", args=[ap.id]))
        self.assertContains(resp, reverse("beedb:diaryDetail", args=[col.id]))
        # One reminder overdue (the colony row also gets "Overdue reminder").
        self.assertContains(resp, 'text-bg-warning">Overdue</span>', count=1)

    def test_owner_sees_add_reminder_action(self):
        url = reverse("beedb:apDiaryAdd", args=[self.apiary.id])
        self.assertContains(self._get(), url)

    def test_no_add_reminder_on_retired_apiary(self):
        self.apiary.status = "R"
        self.apiary.save()
        url = reverse("beedb:apDiaryAdd", args=[self.apiary.id])
        self.assertNotContains(self._get(), url)

    def test_admin_sees_reminders_read_only(self):
        d = self._diary("Check the gate")
        resp = self._get(self.admin, f"?beek={self.owner.id}")
        self.assertContains(resp, "Check the gate")
        self.assertContains(
            resp,
            reverse("beedb:diaryDetail", args=[d.id]) + f"?beek={self.owner.id}",
        )
        self.assertNotContains(resp, reverse("beedb:apDiaryAdd", args=[self.apiary.id]))


class ApDiaryAddTests(ApiaryReminderBase):
    def _url(self):
        return reverse("beedb:apDiaryAdd", args=[self.apiary.id])

    def test_owner_gets_form_for_whole_apiary(self):
        self.client.force_login(self.owner)
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "for the whole apiary")
        self.assertContains(resp, f'action="{self._url()}"')

    def test_owner_adds_apiary_reminder(self):
        self.client.force_login(self.owner)
        resp = self.client.post(
            self._url(),
            {
                "subject": "Mow the grass",
                "details": "Before inspection",
                "dueDt": "2030-01-08",
            },
        )
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[self.apiary.id]))
        d = models.Diary.objects.get(subject="Mow the grass")
        self.assertEqual(d.beek, self.owner)
        self.assertEqual(d.apiary, self.apiary)
        self.assertIsNone(d.colony)
        self.assertEqual(timezone.localtime(d.dueDt).date(), datetime.date(2030, 1, 8))

    def test_invalid_date_rerenders_form(self):
        self.client.force_login(self.owner)
        resp = self.client.post(self._url(), {"subject": "Bad", "dueDt": "not a date"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors)
        self.assertFalse(models.Diary.objects.filter(subject="Bad").exists())

    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(self._url())
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)

    def test_other_user_and_admin_cannot_add(self):
        for user, query in [(self.other, ""), (self.admin, f"?beek={self.owner.id}")]:
            with self.subTest(user=user.username):
                self.client.force_login(user)
                resp = self.client.post(
                    self._url() + query, {"subject": "Nope", "dueDt": "2030-01-08"}
                )
                self.assertTemplateUsed(resp, NOT_AUTHORISED)
        self.assertFalse(models.Diary.objects.filter(subject="Nope").exists())

    def test_colony_add_reminder_page_still_shows_colony(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:colDiaryAdd", args=[self.colony.id]))
        self.assertContains(resp, "RemCol")
        self.assertNotContains(resp, "for the whole apiary")
        self.assertContains(
            resp, f'action="{reverse("beedb:colDiaryAdd", args=[self.colony.id])}"'
        )


class ApiaryReminderPagesTests(ApiaryReminderBase):
    def test_detail_links_back_to_apiary(self):
        d = self._diary("Check the gate")
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:diaryDetail", args=[d.id]))
        self.assertContains(resp, ">Apiary</a>")
        self.assertNotContains(resp, ">Colony</a>")

    def test_completing_returns_to_apiary(self):
        d = self._diary("Check the gate")
        self.client.force_login(self.owner)
        resp = self.client.post(reverse("beedb:colDiaryComplete", args=[d.id]))
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[self.apiary.id]))
        d.refresh_from_db()
        self.assertTrue(d.completed)

    def test_colony_page_does_not_show_apiary_reminders(self):
        self._diary("Check the gate")
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:colDetail", args=[self.colony.id]))
        self.assertNotContains(resp, "Check the gate")


class ApiaryReminderEmailTests(ApiaryReminderBase):
    def _messages(self, subject):
        return models.Message.objects.filter(beek=self.owner, subject=subject)

    def test_hourly_email_includes_due_apiary_reminder_once(self):
        d = self._diary("Check the gate", days=-1)
        background.procHourlyDiary()
        msg = self._messages("Reminders from Bee-db").get()
        self.assertIn("Check the gate", msg.html)
        self.assertIn("RemAp", msg.html)
        d.refresh_from_db()
        self.assertIsNotNone(d.notifyDt)

        background.procHourlyDiary()
        self.assertEqual(self._messages("Reminders from Bee-db").count(), 1)

    def test_hourly_email_not_sent_for_future_apiary_reminder(self):
        self._diary("Later", days=3)
        background.procHourlyDiary()
        self.assertFalse(self._messages("Reminders from Bee-db").exists())

    def test_weekly_summary_lists_apiary_reminders(self):
        self._diary("Check the gate")
        self._diary("Done already", completed=True)
        summary = background.weeklySummary(self.owner)
        ap = next(a for a in summary if a["element"] == self.apiary)
        self.assertEqual([d.subject for d in ap["reminders"]], ["Check the gate"])

    def test_weekly_summary_includes_apiary_with_only_reminders(self):
        # apiary2 has no colonies, so normally it is left out.
        self._diary("Visit site", apiary=self.apiary2)
        summary = background.weeklySummary(self.owner)
        self.assertIn(self.apiary2, [a["element"] for a in summary])

    def test_weekly_summary_email_shows_apiary_reminders(self):
        profile = self.owner.profile  # type: ignore
        profile.commsWeeklySummary = True
        profile.save()
        self._diary("Check the gate")
        background.procWeeklyReminders()
        msg = self._messages("Weekly summary from Bee-db").get()
        self.assertIn("Apiary reminders", msg.html)
        self.assertIn("Check the gate", msg.html)
