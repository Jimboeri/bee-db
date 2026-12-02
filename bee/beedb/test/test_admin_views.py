from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class AdminViewAuthorizationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.normal_user = User.objects.create_user(
            username="admin-view-normal",
            password="password",
        )
        cls.staff_user = User.objects.create_user(
            username="admin-view-staff",
            password="password",
            is_staff=True,
        )

    def test_admin_views_redirect_anonymous_users_to_login(self):
        for url_name in ("beedb:adminMenu", "beedb:admBeekeepers"):
            with self.subTest(url_name=url_name):
                url = reverse(url_name)
                response = self.client.get(url)

                self.assertRedirects(
                    response,
                    f"{settings.LOGIN_URL}?next={url}",
                    fetch_redirect_response=False,
                )

    def test_admin_views_redirect_authenticated_non_staff_users(self):
        self.client.force_login(self.normal_user)

        for url_name in ("beedb:adminMenu", "beedb:admBeekeepers"):
            with self.subTest(url_name=url_name):
                url = reverse(url_name)
                response = self.client.get(url)

                self.assertEqual(response.status_code, 302)
                self.assertEqual(
                    response.url,
                    f"{settings.LOGIN_URL}?next={url}",
                )

    def test_admin_views_allow_staff_users(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("beedb:adminMenu"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "beedb/admin/adminMenu.html")

        response = self.client.get(reverse("beedb:admBeekeepers"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "beedb/admin/admBeekeepers.html")
