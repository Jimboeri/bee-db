"""Card 783: the account menu at the right of the menu bar."""

from django.contrib.auth.models import User  # type: ignore
from django.test import SimpleTestCase, TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb.templatetags.beedb_extras import initials, shortName


class NameFilterTests(SimpleTestCase):
    def test_initials(self):
        cases = [
            (
                User(username="demo@example.com", first_name="Sam", last_name="Demo"),
                "SD",
            ),
            (User(username="x", first_name="sam"), "S"),
            (User(username="jim@example.com"), "J"),
            (User(username="mary.jane-smith@example.com"), "MS"),
            (User(username=""), "?"),
        ]
        for user, expected in cases:
            with self.subTest(user.username):
                self.assertEqual(initials(user), expected)

    def test_short_name(self):
        self.assertEqual(shortName(User(username="a@b.nz", first_name=" Sam ")), "Sam")
        self.assertEqual(shortName(User(username="jim@example.com")), "jim")


class AccountMenuTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            "menu@example.com",
            email="menu@example.com",
            first_name="Pat",
            last_name="Menu",
        )

    def test_signed_in_menu(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("beedb:reports"))
        self.assertContains(resp, 'id="account_toggle"')
        self.assertContains(
            resp, '<span class="account-badge" aria-hidden="true">PM</span>Pat'
        )
        self.assertContains(resp, "menu@example.com")
        for name in (
            "profileDetail",
            "inspectPrefDetail",
            "commsPrefDetail",
            "queenPrefDetail",
            "apiAccess",
            "change_password",
            "logout",
        ):
            with self.subTest(name):
                self.assertContains(resp, f'href="{reverse("beedb:" + name)}"')
        self.assertNotContains(resp, 'id="logged_in"')
        self.assertNotContains(resp, reverse("beedb:login"))

    def test_signed_out_buttons(self):
        resp = self.client.get(reverse("beedb:login"))
        self.assertContains(resp, f'href="{reverse("beedb:signup")}"')
        self.assertContains(resp, "Sign in")
        self.assertNotContains(resp, 'id="account_toggle"')
        # The app's own pages aren't offered until you sign in.
        self.assertNotContains(resp, f'href="{reverse("beedb:reports")}"')

    def test_profile_menu_says_change_password(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("beedb:profileDetail"))
        self.assertContains(resp, "Change password")
        self.assertNotContains(resp, "Reset password")
