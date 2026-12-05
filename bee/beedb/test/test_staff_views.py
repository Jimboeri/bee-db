"""Card 589: the app's own admin pages are for staff only."""

from django.conf import settings  # type: ignore
from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models

NOT_AUTHORISED = "beedb/not_authorised.html"


class StaffViewTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.normal = User.objects.create_user("staffv_normal", password="pw")
        cls.staff = User.objects.create_user(
            "staffv_staff", password="pw", is_staff=True
        )
        cls.feedback = models.Feedback.objects.create(
            beek=cls.normal, subject="StaffVFeedback", detail="D"
        )
        cls.urls = {
            "adminMenu": reverse("beedb:adminMenu"),
            "admBeekeepers": reverse("beedb:admBeekeepers"),
            "adminfbMod": reverse("beedb:adminfbMod", args=[cls.feedback.id]),
        }

    def test_anonymous_sent_to_login(self):
        for name, url in self.urls.items():
            with self.subTest(view=name):
                resp = self.client.get(url)
                self.assertRedirects(
                    resp,
                    f"{settings.LOGIN_URL}?next={url}",
                    fetch_redirect_response=False,
                )

    def test_normal_user_forbidden(self):
        self.client.force_login(self.normal)
        for name, url in self.urls.items():
            for method in ("get", "post"):
                with self.subTest(view=name, method=method):
                    resp = getattr(self.client, method)(url)
                    self.assertEqual(resp.status_code, 403)
                    self.assertTemplateUsed(resp, NOT_AUTHORISED)

    def test_staff_allowed(self):
        self.client.force_login(self.staff)
        templates = {
            "adminMenu": "beedb/admin/adminMenu.html",
            "admBeekeepers": "beedb/admin/admBeekeepers.html",
            "adminfbMod": "beedb/adminFeedbackMod.html",
        }
        for name, url in self.urls.items():
            with self.subTest(view=name):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                self.assertTemplateUsed(resp, templates[name])

    def test_beekeeper_list_hidden_from_normal_user(self):
        self.client.force_login(self.normal)
        resp = self.client.get(self.urls["admBeekeepers"])
        self.assertNotContains(resp, "staffv_staff", status_code=403)

        self.client.force_login(self.staff)
        resp = self.client.get(self.urls["admBeekeepers"])
        self.assertContains(resp, "staffv_normal")

    def test_normal_user_cannot_update_feedback(self):
        self.client.force_login(self.normal)
        self.client.post(
            self.urls["adminfbMod"], {"status": "C", "devComment": "Hacked"}
        )
        self.feedback.refresh_from_db()
        self.assertNotEqual(self.feedback.devComment, "Hacked")

    def test_feedback_update_button_staff_only(self):
        url = reverse("beedb:userfbView", args=[self.feedback.id])
        self.client.force_login(self.normal)
        self.assertNotContains(self.client.get(url), self.urls["adminfbMod"])
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(url), self.urls["adminfbMod"])

    def test_admin_menu_link_only_for_staff(self):
        self.client.force_login(self.normal)
        resp = self.client.get(reverse("beedb:index"))
        self.assertNotContains(resp, self.urls["adminMenu"])
        self.client.force_login(self.staff)
        resp = self.client.get(reverse("beedb:index"))
        self.assertContains(resp, self.urls["adminMenu"])

    def test_staff_can_open_a_beekeeper_from_the_list(self):
        models.Apiary.objects.create(apiaryID="StaffVApiary", beek=self.normal)
        self.client.force_login(self.staff)
        link = f"{reverse('beedb:index')}?beek={self.normal.id}"
        self.assertContains(self.client.get(self.urls["admBeekeepers"]), link)
        self.assertContains(self.client.get(link), "StaffVApiary")

    def test_django_admin_site_refuses_normal_user(self):
        self.client.force_login(self.normal)
        resp = self.client.get("/admin/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/admin/login/", resp.url)
