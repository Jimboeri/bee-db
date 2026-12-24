"""Card 951: the front page at / for signed-out visitors."""

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import views


class LandingPageTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("landing_beek@example.com")

    def test_root_is_the_landing_page(self):
        self.assertEqual(reverse("landing"), "/")

    def test_signed_out_visitor_sees_the_page(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/landing.html")
        self.assertContains(resp, "made by a beekeeper, for hobby beekeepers")

    def test_invites_new_beekeepers(self):
        resp = self.client.get("/")
        self.assertContains(
            resp,
            f'href="{reverse("beedb:signup")}" id="landing_signup">Create an account',
        )
        self.assertContains(
            resp, f'href="{reverse("beedb:login")}" id="landing_signin"'
        )
        self.assertContains(resp, f'href="{views.USER_GUIDE_URL}" id="landing_guide"')

    def test_links_dont_name_the_host(self):
        # A new domain may come later: the page must work on any host.
        html = self.client.get("/").content.decode()
        self.assertNotIn("beedb.west.net.nz", html)

    def test_screenshots_are_there(self):
        html = self.client.get("/").content.decode()
        self.assertIn("beedb/landing/apiaries.jpg", html)
        self.assertIn("beedb/landing/phone-colony.jpg", html)

    def test_no_auto_refresh(self):
        self.assertNotContains(self.client.get("/"), 'http-equiv="refresh"')

    def test_signed_in_beekeeper_goes_to_the_app(self):
        self.client.force_login(self.beek)
        resp = self.client.get("/")
        self.assertRedirects(
            resp, reverse("beedb:index"), fetch_redirect_response=False
        )

    def test_head_request(self):
        resp = self.client.head("/")
        self.assertEqual(resp.status_code, 200)

    def test_app_urls_unchanged(self):
        self.assertEqual(reverse("beedb:index"), "/beedb/")
        self.assertEqual(reverse("beedb:colDetail", args=[1]), "/beedb/colony/1/")
