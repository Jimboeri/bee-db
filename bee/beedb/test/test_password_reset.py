"""Card 759: "Forgot password" emails go through the Message table.

The web container has no SMTP settings, so Django's own reset email was
never sent. Like every other email, it is now queued as a Message and sent
by background.py.
"""

import secrets

from django.contrib.auth.models import User  # type: ignore
from django.core import mail  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models

RESET = "/beedb/password-reset/"


class PasswordResetEmailTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            "pr_user@example.com",
            email="pr_user@example.com",
            password=secrets.token_urlsafe(16),
        )

    def _request(self, email):
        return self.client.post(RESET, {"email": email})

    def test_reset_request_queues_a_message_not_an_smtp_email(self):
        resp = self._request("pr_user@example.com")
        self.assertRedirects(resp, "/beedb/password-reset/password_reset_done/")
        self.assertEqual(mail.outbox, [])  # nothing sent from the web process
        msg = models.Message.objects.get(beek=self.user)
        self.assertFalse(msg.processed)
        self.assertEqual(msg.subject, "Password Reset Request - Bee database")
        self.assertIn("Reset your password", msg.html)
        self.assertIn('href="http://testserver/beedb/password-confirm/', msg.html)
        self.assertIn("/beedb/password-confirm/", msg.body)

    def test_link_in_the_message_opens_the_new_password_form(self):
        self._request("pr_user@example.com")
        html = models.Message.objects.get(beek=self.user).html
        url = html.split('href="', 1)[1].split('"', 1)[0]
        resp = self.client.get(url.replace("http://testserver", ""), follow=True)
        self.assertContains(resp, "Enter your new password")

    def test_address_matches_regardless_of_case(self):
        self._request("PR_User@Example.com")
        self.assertEqual(models.Message.objects.filter(beek=self.user).count(), 1)

    def test_unknown_address_queues_nothing_but_looks_the_same(self):
        resp = self._request("nobody@example.com")
        self.assertRedirects(resp, "/beedb/password-reset/password_reset_done/")
        self.assertFalse(
            models.Message.objects.filter(subject__contains="Password Reset").exists()
        )

    def test_inactive_account_gets_no_email(self):
        self.user.is_active = False
        self.user.save()
        self._request("pr_user@example.com")
        self.assertFalse(models.Message.objects.filter(beek=self.user).exists())


class SignupPasswordRulesTests(TestCase):
    """Card 759: signing up uses the same password rules as changing one."""

    serialized_rollback = True

    def _signup(self, password):
        return self.client.post(
            reverse("beedb:signup"),
            {
                "email": "pr_new@example.com",
                "password1": password,
                "password2": password,
            },
        )

    def test_weak_passwords_are_refused(self):
        for password in ("short1", "password123", "12345678901", "pr_new@example.com"):
            with self.subTest(password=password):
                resp = self._signup(password)
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(resp.context["form"].errors.get("password2"))
                self.assertFalse(
                    User.objects.filter(username="pr_new@example.com").exists()
                )

    def test_strong_password_is_accepted(self):
        resp = self._signup(secrets.token_urlsafe(16))
        self.assertRedirects(resp, reverse("beedb:login"))
        self.assertTrue(User.objects.filter(username="pr_new@example.com").exists())
