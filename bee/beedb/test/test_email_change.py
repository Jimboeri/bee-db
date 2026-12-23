"""Card 778: changing the email address changes the sign-in name, once the
new address is confirmed."""

import re
import secrets
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.core import signing  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import background, profile
from beedb.models import Message

# Test passwords are made at run time, so no password is written in the
# code (GitGuardian flags written ones, even for test accounts).
OLD_PW = secrets.token_urlsafe(16)
OTHER_PW = secrets.token_urlsafe(16)
JIM_PW = secrets.token_urlsafe(16)


class EmailChangeTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user(
            "old@example.com", "old@example.com", OLD_PW, first_name="Ann"
        )
        cls.other = User.objects.create_user(
            "taken@example.com", "taken@example.com", OTHER_PW
        )

    def setUp(self):
        self.client.force_login(self.beek)

    def _save(self, email):
        return self.client.post(
            reverse("beedb:profileMod"),
            {
                "firstName": "Ann",
                "surName": "Bee",
                "phoneNumber": "021 000",
                "bkRegistration": "A1",
                "address": "1 Hive Lane",
                "email": email,
            },
        )

    def _msgs(self):
        return Message.objects.filter(beek=self.beek)

    def _link(self):
        msg = self._msgs().get(toEmail__isnull=False)
        return re.search(r"http://testserver(/beedb/confirmEmail/[^/]+/)", msg.body)[1]

    def test_save_sends_link_and_changes_nothing_yet(self):
        resp = self._save("new@example.com")
        self.assertRedirects(
            resp, reverse("beedb:profileDetail"), fetch_redirect_response=False
        )
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.email, "old@example.com")
        self.assertEqual(self.beek.username, "old@example.com")
        self.assertEqual(self.beek.first_name, "Ann")
        self.assertEqual(self.beek.profile.address, "1 Hive Lane")  # type: ignore
        confirm = self._msgs().get(toEmail="new@example.com")
        self.assertIn("/beedb/confirmEmail/", confirm.body)
        self.assertIn("/beedb/confirmEmail/", confirm.html)
        notice = self._msgs().get(toEmail__isnull=True)
        self.assertEqual(notice.beek, self.beek)
        self.assertIn("new@example.com", notice.body)
        self.assertNotIn("/beedb/confirmEmail/", notice.body + notice.html)
        page = self.client.get(reverse("beedb:profileDetail"))
        self.assertContains(page, "emailed a link to new@example.com")

    def test_link_changes_email_and_sign_in_name(self):
        self._save("new@example.com")
        resp = self.client.get(self._link())
        self.assertRedirects(
            resp, reverse("beedb:profileDetail"), fetch_redirect_response=False
        )
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.email, "new@example.com")
        self.assertEqual(self.beek.username, "new@example.com")
        page = self.client.get(reverse("beedb:profileDetail"))  # still signed in
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Your email address is now new@example.com")
        self.assertContains(page, "<td>new@example.com</td>", count=2)

    def test_sign_in_with_new_address_after_change(self):
        self._save("new@example.com")
        link = self._link()
        self.client.logout()
        resp = self.client.get(link)  # opened signed out, e.g. on a phone
        self.assertRedirects(
            resp, reverse("beedb:login"), fetch_redirect_response=False
        )
        self.assertTrue(self.client.login(username="new@example.com", password=OLD_PW))
        self.client.logout()
        self.assertFalse(self.client.login(username="old@example.com", password=OLD_PW))

    def test_link_used_twice_or_after_another_change_refused(self):
        self._save("first@example.com")
        first = self._link()
        self._msgs().delete()
        self._save("second@example.com")
        second = self._link()
        self.client.get(second)
        self.client.get(first)  # the email has changed since it was sent
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.email, "second@example.com")
        resp = self.client.get(second, follow=True)  # already used
        self.assertContains(resp, "expired or has already been used")

    def test_expired_link_refused(self):
        self._save("new@example.com")
        link = self._link()
        with mock.patch.object(profile, "EMAIL_CHANGE_DAYS", 0):
            with mock.patch("django.core.signing.time.time", return_value=9e9):
                resp = self.client.get(link, follow=True)
        self.assertContains(resp, "expired or has already been used")
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.email, "old@example.com")

    def test_tampered_link_refused(self):
        token = signing.dumps(
            {"u": self.beek.pk, "old": "old@example.com", "new": "x@example.com"},
            salt="something else",
        )
        resp = self.client.get(reverse("beedb:confirmEmail", args=[token]), follow=True)
        self.assertContains(resp, "expired or has already been used")
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.email, "old@example.com")

    def test_duplicate_address_refused(self):
        for email in ("taken@example.com", "TAKEN@example.com"):
            with self.subTest(email):
                resp = self._save(email)
                self.assertEqual(resp.status_code, 200)
                self.assertFormError(
                    resp.context["form"],
                    "email",
                    "That email address is used by another account.",
                )
        self.assertFalse(self._msgs().exists())

    def test_address_taken_before_confirming_refused(self):
        self._save("new@example.com")
        link = self._link()
        User.objects.create_user("new@example.com", "new@example.com")
        resp = self.client.get(link, follow=True)
        self.assertContains(resp, "now used by another account")
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.username, "old@example.com")

    def test_link_for_another_account_refused(self):
        self._save("new@example.com")
        link = self._link()
        self.client.force_login(self.other)
        resp = self.client.get(link, follow=True)
        self.assertContains(resp, "for another account")
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.email, "old@example.com")

    def test_unchanged_email_sends_nothing(self):
        self._save("old@example.com")
        self.assertFalse(self._msgs().exists())

    def test_old_sign_in_name_can_be_brought_into_line(self):
        # email changed before card 778: sign-in name is still the old one
        self.beek.email = "current@example.com"
        self.beek.save()
        self._save("current@example.com")
        self.assertEqual(self._msgs().count(), 1)  # no notice to itself
        self.client.get(self._link())
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.username, "current@example.com")

    def test_profile_shows_sign_in_name(self):
        resp = self.client.get(reverse("beedb:profileDetail"))
        self.assertContains(resp, 'id="sign_in_name"')

    def test_password_reset_goes_to_new_address(self):
        self._save("new@example.com")
        self.client.get(self._link())
        self._msgs().delete()
        self.client.logout()
        self.client.post(reverse("beedb:password_reset"), {"email": "new@example.com"})
        msg = self._msgs().get()
        self.assertEqual(msg.beek, self.beek)
        self.assertEqual(background._recipient(msg), "new@example.com")


class RecipientTests(TestCase):
    serialized_rollback = True

    def test_to_email_used_when_set(self):
        beek = User.objects.create_user("rcpt", "rcpt@example.com")
        self.assertEqual(
            background._recipient(Message(beek=beek, toEmail="n@example.com")),
            "n@example.com",
        )
        self.assertEqual(background._recipient(Message(beek=beek)), "rcpt@example.com")


class PlainSignInNameTests(TestCase):
    """A sign-in name that isn't an email address (e.g. an admin made with
    createsuperuser) stays as it is; only the email changes."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user(
            "plainjim", "jim@example.com", JIM_PW, is_staff=True
        )

    def setUp(self):
        self.client.force_login(self.beek)

    def _msgs(self):
        return Message.objects.filter(beek=self.beek)

    def _save(self, email, phone="021 000"):
        return self.client.post(
            reverse("beedb:profileMod"),
            {
                "firstName": "Jim",
                "surName": "Bee",
                "phoneNumber": phone,
                "bkRegistration": "J1",
                "address": "1 Hive Lane",
                "email": email,
            },
        )

    def test_other_changes_send_nothing(self):
        self._save("jim@example.com", phone="021 999")
        self.assertFalse(self._msgs().exists())
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.profile.phoneNumber, "021 999")  # type: ignore

    def test_new_email_confirmed_but_sign_in_name_kept(self):
        resp = self._save("new@example.com")
        page = self.client.get(resp["Location"])
        self.assertContains(page, "Your email address changes to it")
        confirm = self._msgs().get(toEmail="new@example.com")
        self.assertNotIn("you sign in with", confirm.body)
        link = re.search(
            r"http://testserver(/beedb/confirmEmail/[^/]+/)", confirm.body
        )[1]
        page = self.client.get(link, follow=True)
        self.assertContains(page, "You still sign in as plainjim.")
        self.beek.refresh_from_db()
        self.assertEqual(self.beek.email, "new@example.com")
        self.assertEqual(self.beek.username, "plainjim")
        self.client.logout()
        self.assertTrue(self.client.login(username="plainjim", password=JIM_PW))
