"""Card 750: signing up, activating and the links on the signed-out pages."""

import secrets

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models

HELP_URL = "/docs/user/register/"  # the user guide at /docs/ (card 952)


class SignupTests(TestCase):
    serialized_rollback = True

    def _signup(self, email="su_new@example.com"):
        password = secrets.token_urlsafe(16)
        return self.client.post(
            reverse("beedb:signup"),
            {"email": email, "password1": password, "password2": password},
        )

    def test_signup_creates_inactive_user_and_queues_activation_email(self):
        resp = self._signup()
        self.assertRedirects(resp, reverse("beedb:login"))
        user = User.objects.get(username="su_new@example.com")
        self.assertFalse(user.is_active)
        msg = models.Message.objects.get(beek=user)
        self.assertIn("Account Creation", msg.subject)
        # The email used to say "confirm that  is your email address".
        self.assertIn("confirm that su_new@example.com is your email", msg.html)
        self.assertIn("/beedb/activate/", msg.html)

    def test_activation_link_activates_the_account(self):
        self._signup()
        user = User.objects.get(username="su_new@example.com")
        html = models.Message.objects.get(beek=user).html
        path = html.split('href="', 1)[1].split('"', 1)[0].split("://", 1)[1]
        path = path[path.index("/") :]
        resp = self.client.get(path, follow=True)
        self.assertContains(resp, "Account activated. Please login.")
        user.refresh_from_db()
        self.assertTrue(user.is_active)

    def test_bad_activation_link_says_expired(self):
        resp = self.client.get(
            reverse("beedb:activate", args=["xx", "bad-token"]), follow=True
        )
        self.assertContains(resp, "Link Expired")

    def test_email_already_used_is_refused(self):
        User.objects.create_user("su_taken@example.com")
        resp = self._signup("su_taken@example.com")
        self.assertContains(resp, "Email already exists")


class SignedOutLinksTests(TestCase):
    """Every link on the signed-out pages goes somewhere real."""

    PAGES = [
        "/beedb/login/",
        "/beedb/signup/",
        "/beedb/password-reset/",
        "/beedb/password-reset/password_reset_done/",
        "/beedb/password-confirm/x/y/password_reset_complete",
    ]

    def test_no_dead_links(self):
        for page in self.PAGES:
            with self.subTest(page=page):
                resp = self.client.get(page)
                self.assertEqual(resp.status_code, 200)
                html = resp.content.decode()
                self.assertNotIn('href="#"', html)
                self.assertNotIn("/contact/", html)
                self.assertNotIn("/reset-password/", html)

    def test_signup_page_links_to_password_reset(self):
        resp = self.client.get(reverse("beedb:signup"))
        self.assertContains(resp, f'href="{reverse("beedb:password_reset")}"')

    def test_help_link_points_at_the_user_guide(self):
        resp = self.client.get(reverse("beedb:login"))
        self.assertContains(resp, HELP_URL)
