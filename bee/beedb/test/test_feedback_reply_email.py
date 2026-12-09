"""Card 777: the beekeeper is emailed when their feedback gets a reply or a
new status."""

from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models


class FeedbackReplyEmailTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user(
            "fb_reply_beek", email="beek@example.com", first_name="pat"
        )
        cls.admin = User.objects.create_superuser("fb_reply_admin")
        cls.fb = models.Feedback.objects.create(
            beek=cls.beek,
            subject="Show the queen's age",
            detail="d",
            feedbackType="R",
            status="N",
        )

    def setUp(self):
        self.client.force_login(self.admin)
        self.url = reverse("beedb:adminfbMod", args=[self.fb.id])

    def _messages(self):
        return models.Message.objects.filter(beek=self.beek)

    def _post(self, status="N", devComment=""):
        return self.client.post(self.url, {"status": status, "devComment": devComment})

    def test_reply_queues_an_email_to_the_beekeeper(self):
        resp = self._post(devComment="Thanks, added to the list.")
        self.assertRedirects(resp, reverse("beedb:userfbView", args=[self.fb.id]))
        msg = self._messages().get()
        self.assertEqual(msg.subject, "Reply to your feedback")
        self.assertFalse(msg.processed)
        self.assertIn("Hi Pat", msg.html)
        self.assertIn("Show the queen&#x27;s age", msg.html)
        self.assertIn("Thanks, added to the list.", msg.html)
        self.assertIn(f"/beedb/fbView/{self.fb.id}", msg.html)

    def test_status_change_alone_queues_an_email(self):
        self._post(status="I")
        msg = self._messages().get()
        self.assertIn("Issue raised", msg.html)
        self.assertNotIn("Reply from the developer", msg.html)

    def test_saving_without_a_visible_change_sends_nothing(self):
        self._post(devComment="First reply")
        self.assertEqual(self._messages().count(), 1)
        self._post(devComment="First reply")  # unchanged
        self._post(devComment="  First reply \r\n")  # only whitespace differs
        self.assertEqual(self._messages().count(), 1)

    def test_each_change_sends_another_email(self):
        self._post(devComment="Looking at it")
        self._post(status="A", devComment="Looking at it")
        self.assertEqual(self._messages().count(), 2)

    def test_environment_prefixes_the_subject(self):
        with mock.patch.dict("os.environ", {"ENVIRONMENT": "dev"}):
            self._post(devComment="Hi")
        self.assertEqual(self._messages().get().subject, "[dev] Reply to your feedback")

    def test_invalid_form_sends_nothing(self):
        self.client.post(self.url, {"status": "nonsense", "devComment": "x"})
        self.assertFalse(self._messages().exists())

    def test_non_admin_cannot_reply_or_trigger_an_email(self):
        self.client.force_login(self.beek)
        resp = self._post(devComment="Sneaky")
        self.assertEqual(resp.status_code, 403)
        self.assertFalse(self._messages().exists())
