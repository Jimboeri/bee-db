"""Card 749: the demo beekeeper used for documentation screenshots."""

import datetime
import io
import json
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.contrib.sessions.models import Session  # type: ignore
from django.core.management import call_command  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore
from PIL import Image  # type: ignore

from beedb import models
from beedb.management.commands import demo_data
from beedb.management.commands.demo_data import DEMO_USERNAME

TEMP_MEDIA = tempfile.mkdtemp()


def _demo():
    return User.objects.get(username=DEMO_USERNAME)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DemoDataTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        # Someone else's data, which the command must never touch.
        cls.other = User.objects.create_user("dd_other")
        cls.otherAp = models.Apiary.objects.create(apiaryID="DdOtherAp", beek=cls.other)
        cls.otherCol = models.Colony.objects.create(
            apiary=cls.otherAp, colonyID="DdOtherCol"
        )
        models.Transfer.objects.create(colony=cls.otherCol, transaction=4)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _run(self, *args):
        with self.captureOnCommitCallbacks(execute=True):
            call_command("demo_data", *args, stdout=open("/dev/null", "w"))

    def _counts(self):
        beek = _demo()
        return {
            "apiaries": models.Apiary.objects.filter(beek=beek).count(),
            "colonies": models.Colony.objects.filter(apiary__beek=beek).count(),
            "inspections": models.Inspection.objects.filter(
                colony__apiary__beek=beek
            ).count(),
            "transfers": models.Transfer.objects.count(),
            "pictures": models.Picture.objects.filter(beek=beek).count(),
        }

    def test_builds_a_demo_beekeeper_nobody_can_sign_in_as(self):
        self._run()
        beek = _demo()
        self.assertFalse(beek.has_usable_password())
        self.assertFalse(beek.is_staff or beek.is_superuser)
        aps = models.Apiary.objects.filter(beek=beek)
        self.assertEqual(aps.filter(status="C").count(), 3)
        self.assertEqual(aps.filter(status="R").count(), 1)
        statuses = set(
            models.Colony.objects.filter(apiary__beek=beek).values_list(
                "status", flat=True
            )
        )
        self.assertEqual(statuses, {"C", "D", "S", "M"})
        self.assertTrue(models.Feedback.objects.filter(beek=beek).exists())

    def test_running_again_replaces_the_demo_data(self):
        self._run()
        first = self._counts()
        self._run()
        self.assertEqual(User.objects.filter(username=DEMO_USERNAME).count(), 1)
        self.assertEqual(self._counts(), first)

    def test_other_users_data_is_untouched(self):
        self._run()
        self._run("--delete")
        self.assertTrue(models.Apiary.objects.filter(pk=self.otherAp.pk).exists())
        self.assertTrue(models.Colony.objects.filter(pk=self.otherCol.pk).exists())
        self.assertEqual(
            models.Transfer.objects.filter(colony=self.otherCol).count(), 1
        )

    def test_delete_leaves_nothing_behind(self):
        before = models.Transfer.objects.count()
        self._run()
        self._run("--delete")
        self.assertFalse(User.objects.filter(username=DEMO_USERNAME).exists())
        # Transfers only point at a colony, so check none were left behind.
        self.assertEqual(models.Transfer.objects.count(), before)

    def test_demo_beekeeper_is_never_emailed(self):
        self._run()
        beek = _demo()
        self.assertFalse(beek.profile.commsWeeklySummary)  # type: ignore
        self.assertFalse(beek.profile.commsInspectionReminder)  # type: ignore
        # Overdue reminders are marked as already notified.
        pending = models.Diary.objects.filter(
            beek=beek,
            completed=False,
            dueDt__lt=timezone.now(),
            notifyDt__isnull=True,
        )
        self.assertFalse(pending.exists())

    def test_session_signs_in_and_ids_point_at_demo_records(self):
        out = self.tmp / "demo.json"
        self._run("--session", str(out))
        ids = json.loads(out.read_text())
        self.client.cookies[ids["sessionCookie"]] = ids["session"]

        resp = self.client.get(reverse("beedb:index"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Home Orchard")

        resp = self.client.get(
            reverse("beedb:colDetail", args=[ids["colonies"]["kahu"]])
        )
        self.assertContains(resp, "Kahu")
        resp = self.client.get(
            reverse("beedb:treatDetail", args=[ids["treatments"]["dueOut"]])
        )
        self.assertEqual(resp.status_code, 200)

    def test_end_sessions_signs_the_demo_beekeeper_out(self):
        out = self.tmp / "demo.json"
        self._run("--session", str(out))
        key = json.loads(out.read_text())["session"]
        other = self.client.session  # an unrelated session survives
        other["x"] = 1
        other.save()
        self._run("--end-sessions")
        self.assertFalse(Session.objects.filter(session_key=key).exists())
        self.assertTrue(Session.objects.filter(session_key=other.session_key).exists())

    def test_badges_for_the_screenshots(self):
        self._run()
        ap = models.Apiary.objects.get(beek=_demo(), apiaryID="Home Orchard")
        self.client.force_login(_demo())
        resp = self.client.get(reverse("beedb:apDetail", args=[ap.id]))
        self.assertContains(resp, "Overdue reminder")
        hill = models.Apiary.objects.get(beek=_demo(), apiaryID="Hilltop Farm")
        resp = self.client.get(reverse("beedb:apDetail", args=[hill.id]))
        self.assertContains(resp, "Treatment needs removal")

    def test_queens_for_the_screenshots(self):
        """Card 924: the demo beekeeper tracks queens and has a history."""
        from beedb.queens import colonyReigns, weeklyQueens

        out = self.tmp / "demo.json"
        self._run("--session", str(out))
        ids = json.loads(out.read_text())
        beek = _demo()
        self.assertTrue(beek.profile.trackQueens)  # type: ignore
        kahu = models.Colony.objects.get(pk=ids["colonies"]["kahu"])
        rata = models.Colony.objects.get(pk=ids["colonies"]["rata"])
        self.assertEqual(kahu.queen_set.get().ref, "Aroha")
        self.assertTrue(kahu.queenRight)
        # Rata has a virgin queen, so it isn't queen-right, with a reminder.
        self.assertFalse(rata.queenRight)
        self.assertEqual(len(colonyReigns(rata)), 2)
        self.assertTrue(
            models.Diary.objects.filter(colony=rata, subject__contains="eggs").exists()
        )
        weekly = weeklyQueens(beek)
        self.assertEqual([d["colony"] for d in weekly["notQueenRight"]], [rata])
        self.assertIn("Aroha", [d["queen"].ref for d in weekly["oldQueens"]])
        # Gone colonies keep their dates, so they don't look recently changed.
        miro = models.Colony.objects.get(pk=ids["colonies"]["miro"])
        self.assertLess(miro.lastAction, timezone.now() - datetime.timedelta(days=40))
        self.client.force_login(beek)
        for name in ("aroha", "tui", "rata", "hine", "spare"):
            resp = self.client.get(
                reverse("beedb:queenDetail", args=[ids["queens"][name]])
            )
            self.assertEqual(resp.status_code, 200)

    def test_apiaries_for_the_retire_screenshots(self):
        """Card 751: one apiary can be retired, one can be reinstated."""
        self._run()
        self.client.force_login(_demo())
        bush = models.Apiary.objects.get(beek=_demo(), apiaryID="Bush Block")
        self.assertTrue(bush.canRetire())
        resp = self.client.get(reverse("beedb:apDetail", args=[bush.id]))
        self.assertContains(resp, "Retire apiary")
        resp = self.client.get(reverse("beedb:apRetire", args=[bush.id]))
        self.assertContains(resp, "Retire apiary")
        self.assertNotContains(resp, "can't be retired")
        river = models.Apiary.objects.get(beek=_demo(), apiaryID="Old Riverside")
        resp = self.client.get(reverse("beedb:apDetail", args=[river.id]))
        self.assertContains(resp, "Reinstate apiary")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class DemoEmailsAndLinksTests(TestCase):
    """Card 750: --emails and the sign-up / reset links for screenshots."""

    serialized_rollback = True

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        with self.captureOnCommitCallbacks(execute=True):
            call_command(
                "demo_data",
                "--session",
                str(self.tmp / "demo.json"),
                "--emails",
                str(self.tmp / "emails"),
                stdout=open("/dev/null", "w"),
            )
        self.ids = json.loads((self.tmp / "demo.json").read_text())

    def test_activation_email_is_written(self):
        html = (self.tmp / "emails" / "activation.html").read_text()
        self.assertIn("demo@example.com is your email address", html)
        self.assertIn("https://beedb.west.net.nz" + self.ids["activatePath"], html)

    def test_password_reset_email_is_written(self):
        html = (self.tmp / "emails" / "password-reset.html").read_text()
        self.assertIn("Reset your password", html)
        self.assertIn("https://beedb.west.net.nz" + self.ids["resetPath"], html)

    def test_reminder_email_is_written_and_nothing_is_marked(self):
        html = (self.tmp / "emails" / "reminder.html").read_text()
        self.assertIn("Check for chalkbrood", html)
        self.assertNotIn("Beek:", html)  # the raw Diary text is gone
        # Rendering pretended the reminder was new, but left it as emailed,
        # so the background process still has nothing to send.
        overdue = models.Diary.objects.get(pk=self.ids["diaries"]["overdue"])
        self.assertIsNotNone(overdue.notifyDt)

    def test_weekly_summary_email_is_written(self):
        html = (self.tmp / "emails" / "weekly-summary.html").read_text()
        self.assertIn("Home Orchard", html)
        self.assertIn("You are overdue for an inspection", html)
        self.assertIn("Add a second super", html)
        self.assertEqual(html.count("<div"), html.count("</div>"))

    def test_feedback_reply_email_is_written(self):
        html = (self.tmp / "emails" / "feedback-reply.html").read_text()
        self.assertIn("Show the queen", html)
        self.assertIn("Issue raised", html)
        self.assertIn("https://beedb.west.net.nz/beedb/fbView/", html)
        # Rendering doesn't queue a real email to the demo beekeeper.
        self.assertFalse(models.Message.objects.filter(beek=_demo()).exists())

    def test_activation_link_changes_nothing(self):
        resp = self.client.get(self.ids["activatePath"], follow=True)
        self.assertContains(resp, "Account activated")
        self.assertTrue(_demo().is_active)
        self.assertFalse(_demo().has_usable_password())

    def test_reset_link_shows_the_new_password_form(self):
        resp = self.client.get(self.ids["resetPath"], follow=True)
        self.assertContains(resp, "Enter your new password")
        self.assertFalse(_demo().has_usable_password())


class DemoRealPhotoTests(TestCase):
    """A real photo in tools/screenshots/photos/ replaces the drawn one."""

    def test_real_photo_is_upright_shrunk_and_has_no_exif(self):
        with tempfile.TemporaryDirectory() as folder:
            exif = Image.Exif()
            exif[0x0112] = 6  # orientation: rotate 90° to show upright
            exif[0x010F] = "Camera maker"
            Image.new("RGB", (4000, 3000), (0, 128, 0)).save(
                Path(folder) / "kahu.jpg", exif=exif
            )
            with mock.patch.object(demo_data, "PHOTO_DIR", Path(folder)):
                real = demo_data._photo("kahu.jpg", (240, 190, 60))
                drawn = demo_data._photo("tui.jpg", (240, 190, 60))

        img = Image.open(io.BytesIO(real.read()))
        self.assertEqual(img.size, (1200, 1600))  # upright, longest side 1600
        self.assertEqual(len(img.getexif()), 0)
        self.assertEqual(Image.open(io.BytesIO(drawn.read())).size, (800, 600))
