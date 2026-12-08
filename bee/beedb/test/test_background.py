"""Card 747: the background process that sends every email.

The functions are called directly; the endless loop in sys_background()
is never started. Email sending (apprise) is always mocked, so no real
email is sent. "Now" is fixed with mock.patch so the tests do not depend
on the day they run.
"""

import datetime
import os
import secrets
import json
from unittest import mock
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import background, models

NZ = ZoneInfo("Pacific/Auckland")
SPRING, SUMMER, AUTUMN, WINTER = 1, 2, 3, 4


def _nz(*args):
    """An aware datetime in NZ time."""
    return datetime.datetime(*args, tzinfo=NZ)


def _at(dt):
    """Patch "now" everywhere (timezone.localtime uses timezone.now too)."""
    return mock.patch("django.utils.timezone.now", return_value=dt)


class SeasonCheckTests(TestCase):
    def test_each_season_both_hemispheres(self):
        # (month, day): (northern season, southern season)
        cases = {
            (1, 15): (WINTER, SUMMER),
            (3, 21): (WINTER, SUMMER),
            (3, 22): (SPRING, AUTUMN),
            (6, 21): (SPRING, AUTUMN),
            (6, 22): (SUMMER, WINTER),
            (9, 21): (SUMMER, WINTER),
            (9, 22): (AUTUMN, SPRING),
            (12, 21): (AUTUMN, SPRING),
            (12, 22): (WINTER, SUMMER),
            (12, 31): (WINTER, SUMMER),
        }
        for (month, day), (north, south) in cases.items():
            dt = _nz(2026, month, day, 12)
            with self.subTest(date=f"{day}/{month}"):
                self.assertEqual(background.seasonCheck(51.5, dt), north)
                self.assertEqual(background.seasonCheck(-36.8, dt), south)

    def test_latitude_zero_counts_as_southern(self):
        # Apiaries without coordinates have latitude 0.
        self.assertEqual(background.seasonCheck(0, _nz(2026, 1, 15)), SUMMER)


class InspectionCycleTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("bg_cycle")
        profile = cls.beek.profile  # type: ignore
        profile.inspectPeriodSpring = 11
        profile.inspectPeriodSummer = 12
        profile.inspectPeriodAutumn = 13
        profile.inspectPeriodWinter = 14
        profile.save()

    def test_uses_first_apiarys_hemisphere(self):
        models.Apiary.objects.create(apiaryID="North", beek=self.beek, latitude=51.5)
        with _at(_nz(2026, 7, 1, 12)):  # northern summer
            self.assertEqual(background.currentInspectionCycle(self.beek), 12)

    def test_southern_apiary(self):
        models.Apiary.objects.create(apiaryID="South", beek=self.beek, latitude=-36.8)
        with _at(_nz(2026, 7, 1, 12)):  # southern winter
            self.assertEqual(background.currentInspectionCycle(self.beek), 14)

    def test_no_apiary_defaults_to_spring(self):
        self.assertEqual(background.currentInspectionCycle(self.beek), 11)


class StartupTests(TestCase):
    serialized_rollback = True

    def test_check_config_seeds_defaults_once(self):
        models.Config.objects.filter(
            key__in=["lstDaily", "lstWeekly", "commsWeeklyDay"]
        ).delete()
        background.check_config()
        values = dict(models.Config.objects.values_list("key", "configValue"))
        self.assertEqual(values["lstDaily"], 8)
        self.assertEqual(values["lstWeekly"], 8)
        self.assertEqual(values["commsWeeklyDay"], 4)

        # A changed setting survives a restart.
        models.Config.objects.filter(key="lstWeekly").update(configValue=6)
        background.check_config()
        self.assertEqual(models.Config.objects.get(key="lstWeekly").configValue, 6)
        self.assertEqual(models.Config.objects.filter(key="lstWeekly").count(), 1)

    def test_load_size_choices_matches_json_and_can_rerun(self):
        with open("beedb/sizeChoice.json") as f:
            data = json.load(f)
        expected = sum(len(t["Records"]) for t in data)
        first = data[0]
        rec = first["Records"][0]

        models.SizeChoice.objects.all().delete()
        background.loadSizeChoices()
        self.assertEqual(models.SizeChoice.objects.count(), expected)

        # Rerunning updates text in place, without duplicates.
        row = models.SizeChoice.objects.get(
            size=rec["Size"], type=first["Type"], value=rec["Value"]
        )
        row.text = "changed"
        row.save()
        background.loadSizeChoices()
        self.assertEqual(models.SizeChoice.objects.count(), expected)
        row.refresh_from_db()
        self.assertEqual(row.text, rec["Text"])


class SendEmailTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("bg_send", first_name="ann")

    def test_creates_message_from_template(self):
        background.sendEmail(
            {"beek": self.beek, "web_base_url": "http://x"},
            "beedb/email/reminderSummary.html",
            self.beek,
            subject="Hello",
        )
        msg = models.Message.objects.get(beek=self.beek)
        self.assertEqual(msg.subject, "Hello")
        self.assertIn("Hi Ann", msg.html)
        self.assertFalse(msg.processed)

    def test_environment_prefixes_subject(self):
        with mock.patch.object(background, "enVironment", "dev"):
            background.sendEmail(
                {"beek": self.beek},
                "beedb/email/reminderSummary.html",
                self.beek,
                subject="Hello",
            )
        self.assertEqual(
            models.Message.objects.get(beek=self.beek).subject, "[dev] Hello"
        )


class HourlyDiaryTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("bg_hourly")
        cls.apiary = models.Apiary.objects.create(apiaryID="BgAp", beek=cls.beek)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="BgCol", status="C"
        )

    def _diary(self, **kwargs):
        defaults = {
            "beek": self.beek,
            "apiary": self.apiary,
            "colony": self.colony,
            "subject": "BgReminder",
            "dueDt": timezone.now() - datetime.timedelta(hours=1),
        }
        defaults.update(kwargs)
        return models.Diary.objects.create(**defaults)

    def _messages(self):
        return models.Message.objects.filter(beek=self.beek)

    def test_overdue_reminder_emails_once_and_is_marked(self):
        diary = self._diary()
        background.procHourlyDiary()
        msg = self._messages().get()
        self.assertEqual(msg.subject, "Reminders from Bee-db")
        self.assertIn("BgReminder", msg.html)
        diary.refresh_from_db()
        self.assertIsNotNone(diary.notifyDt)

        # Next hour: nothing new, so no second email.
        background.procHourlyDiary()
        self.assertEqual(self._messages().count(), 1)

    def test_no_email_for_reminders_not_due(self):
        cases = {
            "future": {"dueDt": timezone.now() + datetime.timedelta(days=1)},
            "completed": {"completed": True},
            "already notified": {"notifyDt": timezone.now()},
        }
        for case, kwargs in cases.items():
            with self.subTest(case=case):
                diary = self._diary(**kwargs)
                background.procHourlyDiary()
                self.assertFalse(self._messages().exists())
                diary.delete()

    def test_no_email_for_dead_colony(self):
        self.colony.status = "D"
        self.colony.save()
        self._diary()
        background.procHourlyDiary()
        self.assertFalse(self._messages().exists())


class WeeklySummaryTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("bg_weekly")
        profile = cls.beek.profile  # type: ignore
        profile.commsWeeklySummary = True
        profile.inspectPeriodSpring = profile.inspectPeriodSummer = 7
        profile.inspectPeriodAutumn = profile.inspectPeriodWinter = 7
        profile.save()
        cls.apiary = models.Apiary.objects.create(
            apiaryID="BgWeeklyAp", beek=cls.beek, latitude=-36.8
        )
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="BgWeeklyCol", status="C"
        )

    def _summary(self):
        return models.Message.objects.filter(
            beek=self.beek, subject="Weekly summary from Bee-db"
        )

    def test_summary_sent_and_last_run_recorded(self):
        before = timezone.now()
        with mock.patch.object(background, "eWeb_Base_URL", "http://bee.test"):
            background.procWeeklyReminders()
        msg = self._summary().get()
        self.assertIn("BgWeeklyCol", msg.html)
        self.assertIn("no inspection records", msg.html)
        # Footer links: email on/off is on the comms page, timing on the
        # inspection page.
        self.assertIn(
            'these emails <a href="http://bee.test/beedb/commsPrefDetail/"', msg.html
        )
        self.assertIn(
            'timing preferences <a href="http://bee.test/beedb/inspectPrefDetail/"',
            msg.html,
        )
        cfg = models.Config.objects.get(key="commsWeeklyDay")
        self.assertGreaterEqual(cfg.configDt, before)

    def test_late_inspection_flagged(self):
        models.Inspection.objects.create(
            colony=self.colony, dt=timezone.now() - datetime.timedelta(days=30)
        )
        with mock.patch.object(background, "sendEmail") as send:
            background.procWeeklyReminders()
        mine = [c for c in send.call_args_list if c.args[2] == self.beek]
        colDet = mine[0].args[0]["apList"][0]["colonies"][0]
        self.assertEqual(colDet.get("lateInspectionWarning"), "True")

    def test_no_summary_when_turned_off_or_no_live_colonies(self):
        profile = self.beek.profile  # type: ignore
        profile.commsWeeklySummary = False
        profile.save()
        background.procWeeklyReminders()
        self.assertFalse(self._summary().exists())

        profile.commsWeeklySummary = True
        profile.save()
        self.colony.status = "D"
        self.colony.save()
        background.procWeeklyReminders()
        self.assertFalse(self._summary().exists())


class WeeklyTimingTests(TestCase):
    """Day and hour are NZ local time (Friday = 4, from 8am)."""

    serialized_rollback = True

    def setUp(self):
        day, _ = models.Config.objects.get_or_create(key="commsWeeklyDay")
        day.configValue = 4
        day.configDt = _nz(2026, 12, 1, 9)  # last run: Tuesday
        day.save()
        hour, _ = models.Config.objects.get_or_create(key="lstWeekly")
        hour.configValue = 8
        hour.save()
        self.day = day

    def _due(self, nzTime):
        with _at(nzTime.astimezone(datetime.timezone.utc)):
            return background.checkIfWeeklyReminders()

    def test_due_friday_from_8am_nz_time(self):
        self.assertTrue(self._due(_nz(2026, 12, 4, 8, 0)))  # Fri 8am NZ
        self.assertTrue(self._due(_nz(2026, 12, 4, 20, 0)))

    def test_not_due_before_the_hour_or_on_other_days(self):
        self.assertFalse(self._due(_nz(2026, 12, 4, 7, 59)))  # Fri 7:59am NZ
        self.assertFalse(self._due(_nz(2026, 12, 3, 21, 0)))  # Thu 9pm NZ
        # Fri 9pm NZ is Fri 8am UTC: the old UTC check fired here on Friday
        # evening; NZ Saturday must not fire.
        self.assertFalse(self._due(_nz(2026, 12, 5, 9, 0)))  # Sat

    def test_only_once_a_day(self):
        self.day.configDt = _nz(2026, 12, 4, 8, 1)
        self.day.save()
        self.assertFalse(self._due(_nz(2026, 12, 4, 10, 0)))

    def test_run_shortly_after_nz_midnight_counts_as_that_day(self):
        # 00:30 Friday NZ is still Thursday in UTC.
        self.day.configDt = _nz(2026, 12, 4, 0, 30)
        self.day.save()
        self.assertFalse(self._due(_nz(2026, 12, 4, 9, 0)))

    def test_never_run_before(self):
        self.day.configDt = None
        self.day.save()
        self.assertTrue(self._due(_nz(2026, 12, 4, 9, 0)))


class SendMessageTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("bg_msg", email="bee@example.com")

    def setUp(self):
        env = {"SMTP_USER": "auto@example.com", "SMTP_HOST": "smtp.example.com"}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _msg(self, **kwargs):
        return models.Message.objects.create(
            beek=self.beek, subject="S", html="<p>x</p>", **kwargs
        )

    def _send(self, msg, ok):
        with mock.patch.object(background.apprise, "Apprise") as Apprise:
            Apprise.return_value.notify.return_value = ok
            background.sendMessage(msg)
        return Apprise.return_value

    def test_success_marks_processed(self):
        msg = self._msg()
        apobj = self._send(msg, True)
        apobj.notify.assert_called_once_with(body="<p>x</p>", title="S")
        self.assertIn("/bee@example.com/", apobj.add.call_args.args[0])
        msg.refresh_from_db()
        self.assertTrue(msg.processed)
        self.assertIsNotNone(msg.processedDt)

    def test_failure_counts_attempt_and_stays_unsent(self):
        msg = self._msg()
        self._send(msg, False)
        msg.refresh_from_db()
        self.assertFalse(msg.processed)
        self.assertEqual(msg.attempts, 1)
        self.assertIsNotNone(msg.lastTryDt)

    # --- Card 759: a bad setting or message can't crash the loop ---------

    def test_blank_smtp_user_counts_as_failed_attempt_not_crash(self):
        # docker-compose passes a blank .env value as an empty string.
        msg = self._msg()
        with mock.patch.dict(os.environ, {"SMTP_USER": ""}):
            with self.assertLogs(level="WARNING") as logs:
                self._send(msg, True)
        msg.refresh_from_db()
        self.assertFalse(msg.processed)
        self.assertEqual(msg.attempts, 1)
        self.assertIn("SMTP_USER must be an email address", logs.output[0])

    def test_apprise_error_counts_as_failed_attempt_not_crash(self):
        msg = self._msg()
        with mock.patch.object(background.apprise, "Apprise") as Apprise:
            Apprise.return_value.notify.side_effect = RuntimeError("smtp down")
            with self.assertLogs(level="WARNING") as logs:
                background.sendMessage(msg)
        msg.refresh_from_db()
        self.assertEqual(msg.attempts, 1)
        self.assertIn("RuntimeError: smtp down", logs.output[0])

    def test_password_never_logged(self):
        msg = self._msg()
        password = secrets.token_urlsafe(16)  # made at run time (GitGuardian)
        with (
            mock.patch.object(background.settings, "EMAIL_HOST_PASSWORD", password),
            mock.patch.object(background.apprise, "Apprise") as Apprise,
        ):
            Apprise.return_value.add.side_effect = ValueError("bad url")
            with self.assertLogs(level="WARNING") as logs:
                background.sendMessage(msg)
        self.assertNotIn(password, "\n".join(logs.output))

    def test_failing_message_is_given_up_and_others_still_send(self):
        bad = self._msg()
        with mock.patch.dict(os.environ, {"SMTP_USER": ""}):
            for _ in range(background.MESSAGE_MAX_ATTEMPTS):
                with self.assertLogs(level="WARNING"):
                    background.sendMessage(bad)
        bad.refresh_from_db()
        self.assertEqual(bad.attempts, background.MESSAGE_MAX_ATTEMPTS)
        self.assertNotIn(bad, background.pendingMessages())
        good = self._msg()
        self._send(good, True)
        good.refresh_from_db()
        self.assertTrue(good.processed)

    def test_blank_from_and_host_fall_back_to_defaults(self):
        msg = self._msg()
        with mock.patch.dict(os.environ, {"SMTP_FROM": "", "SMTP_HOST": ""}):
            apobj = self._send(msg, True)
        url = apobj.add.call_args.args[0]
        self.assertIn("smtp=smtp.gmail.com", url)
        self.assertIn("from=auto@example.com", url)

    def test_pending_messages_respect_backoff_and_limit(self):
        now = timezone.now()
        wait = background.MESSAGE_RETRY_BACKOFF_SECONDS
        new = self._msg()
        retry = self._msg(
            attempts=1, lastTryDt=now - datetime.timedelta(seconds=wait + 5)
        )
        tooSoon = self._msg(attempts=1, lastTryDt=now)
        givenUp = self._msg(attempts=background.MESSAGE_MAX_ATTEMPTS)
        sent = self._msg(processed=True)
        pending = set(
            background.pendingMessages()
            .filter(beek=self.beek)
            .values_list("id", flat=True)
        )
        self.assertEqual(pending, {new.id, retry.id})
        self.assertNotIn(tooSoon.id, pending)
        self.assertNotIn(givenUp.id, pending)
        self.assertNotIn(sent.id, pending)


class LostDatabaseTests(TestCase):
    """Card 770: a Postgres restart must not stop the background process.

    The real connection is never closed here (that would break the test
    transaction): connection.close is mocked and errors are raised by
    mocked jobs, as a dropped connection would raise them.
    """

    def setUp(self):
        patcher = mock.patch.object(background.connection, "close")
        self.close = patcher.start()
        self.addCleanup(patcher.stop)

    def _state(self, secondsAgo=0, lastHour=None):
        return {
            "checkTimer": timezone.now() - datetime.timedelta(seconds=secondsAgo),
            "lastHour": lastHour,
        }

    def test_operational_error_is_caught_and_connection_closed(self):
        from django.db import OperationalError

        def boom():
            raise OperationalError(
                "terminating connection due to administrator command\nmore"
            )

        with self.assertLogs(level="ERROR") as logs:
            self.assertFalse(background.runSafely(boom))
        self.close.assert_called_once()
        self.assertEqual(len(logs.output), 1)
        self.assertIn("administrator command", logs.output[0])
        self.assertNotIn("more", logs.output[0])

    def test_interface_error_is_caught(self):
        from django.db import InterfaceError

        def boom():
            raise InterfaceError("connection already closed")

        with self.assertLogs(level="ERROR"):
            self.assertFalse(background.runSafely(boom))
        self.close.assert_called_once()

    def test_other_errors_still_raise(self):
        def boom():
            raise ValueError("a real bug")

        with self.assertRaises(ValueError):
            background.runSafely(boom)
        self.close.assert_not_called()

    def test_success_returns_true(self):
        self.assertTrue(background.runSafely(lambda: None))
        self.close.assert_not_called()

    def test_loop_recovers_after_database_comes_back(self):
        """First pass fails (DB down), the next pass sends the message."""
        from django.db import OperationalError

        sent = []
        calls = {"n": 0}

        def pending():
            calls["n"] += 1
            if calls["n"] == 1:
                raise OperationalError("server closed the connection unexpectedly")
            return ["msg"]

        state = self._state()
        with (
            mock.patch.object(background, "pendingMessages", side_effect=pending),
            mock.patch.object(background, "sendMessage", side_effect=sent.append),
            self.assertLogs(level="ERROR"),
        ):
            self.assertFalse(background.runSafely(background.runOnce, state))
            self.assertTrue(background.runSafely(background.runOnce, state))
        self.assertEqual(sent, ["msg"])

    def test_hourly_job_retried_if_database_failed_during_it(self):
        from django.db import OperationalError

        hour = timezone.now().hour
        state = self._state(secondsAgo=20, lastHour=None)
        with (
            mock.patch.object(background, "checkIfWeeklyReminders", return_value=False),
            mock.patch.object(
                background,
                "procHourlyDiary",
                side_effect=[OperationalError("gone"), None],
            ) as diary,
            mock.patch.object(background, "pendingMessages", return_value=[]),
            self.assertLogs(level="ERROR"),
        ):
            self.assertFalse(background.runSafely(background.runOnce, state))
            self.assertIsNone(state["lastHour"])  # not marked as done
            state["checkTimer"] -= datetime.timedelta(seconds=20)
            self.assertTrue(background.runSafely(background.runOnce, state))
        self.assertEqual(diary.call_count, 2)
        self.assertEqual(state["lastHour"], hour)

    def test_hourly_job_runs_once_per_hour(self):
        state = self._state(secondsAgo=20)
        with (
            mock.patch.object(background, "checkIfWeeklyReminders", return_value=False),
            mock.patch.object(background, "procHourlyDiary") as diary,
            mock.patch.object(background, "pendingMessages", return_value=[]),
        ):
            background.runOnce(state)
            state["checkTimer"] -= datetime.timedelta(seconds=20)
            background.runOnce(state)
        diary.assert_called_once()

    def test_checks_wait_15_seconds(self):
        state = self._state(secondsAgo=5)
        with (
            mock.patch.object(background, "checkIfWeeklyReminders") as weekly,
            mock.patch.object(background, "pendingMessages", return_value=[]),
        ):
            background.runOnce(state)
        weekly.assert_not_called()
