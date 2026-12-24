"""Card 514: the shared helpers in utils.py, tested directly."""

from django.contrib.auth.models import AnonymousUser, User  # type: ignore
from django.http import HttpResponse  # type: ignore
from django.test import RequestFactory, TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models
from beedb.utils import isAppAdmin, sizeChoices, staff_required, usrCheck


class IsAppAdminTests(TestCase):
    def test_who_is_an_app_admin(self):
        cases = {
            "normal": (User(username="n"), False),
            "staff": (User(username="s", is_staff=True), True),
            "superuser": (User(username="su", is_superuser=True), True),
            "anonymous": (AnonymousUser(), False),
        }
        for who, (user, expected) in cases.items():
            with self.subTest(user=who):
                self.assertIs(isAppAdmin(user), expected)


class UsrCheckTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.normal = User.objects.create_user("uc_normal")
        cls.other = User.objects.create_user("uc_other")
        cls.staff = User.objects.create_user("uc_staff", is_staff=True)
        cls.superuser = User.objects.create_superuser("uc_super")

    def _check(self, user, query=""):
        request = RequestFactory().get("/beedb/" + query)
        request.user = user
        return usrCheck(request)

    def _assertOwn(self, info, user):
        self.assertEqual(info, {"procBeek": user, "getParams": "", "isOwner": True})

    def test_without_beek_param_shows_own_data(self):
        for user in (self.normal, self.staff, self.superuser):
            with self.subTest(user=user.username):
                self._assertOwn(self._check(user), user)

    def test_admin_with_beek_param_views_that_beekeeper(self):
        for admin in (self.staff, self.superuser):
            with self.subTest(admin=admin.username):
                info = self._check(admin, f"?beek={self.other.id}")
                self.assertEqual(info["procBeek"], self.other)
                self.assertEqual(info["getParams"], f"?beek={self.other.id}")
                self.assertFalse(info["isOwner"])

    def test_normal_user_beek_param_is_ignored(self):
        info = self._check(self.normal, f"?beek={self.other.id}")
        self._assertOwn(info, self.normal)

    def test_bad_beek_values_are_ignored(self):
        # Used to crash with ValueError (a server error) for "abc" and "".
        for value in ("abc", "", "-1", "1.5", "999999"):
            with self.subTest(beek=value):
                self._assertOwn(self._check(self.staff, f"?beek={value}"), self.staff)

    def test_admin_choosing_themselves_is_owner(self):
        info = self._check(self.staff, f"?beek={self.staff.id}")
        self._assertOwn(info, self.staff)

    def test_bad_beek_value_on_a_real_page(self):
        self.client.force_login(self.staff)
        resp = self.client.get(reverse("beedb:index") + "?beek=abc")
        self.assertEqual(resp.status_code, 200)


class StaffRequiredTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.normal = User.objects.create_user("sr_normal")
        cls.staff = User.objects.create_user("sr_staff", is_staff=True)

    def setUp(self):
        @staff_required
        def adminPage(request):
            """An admin page."""
            return HttpResponse("admin page")

        self.view = adminPage

    def _call(self, user):
        request = RequestFactory().get("/beedb/somewhere/")
        request.user = user
        return self.view(request)

    def test_anonymous_redirected_to_login(self):
        resp = self._call(AnonymousUser())
        self.assertEqual(resp.status_code, 302)
        self.assertIn("next=/beedb/somewhere/", resp.url)

    def test_normal_user_refused(self):
        resp = self._call(self.normal)
        self.assertEqual(resp.status_code, 403)
        self.assertContains(resp, "Not authorised", status_code=403)

    def test_staff_get_the_page(self):
        resp = self._call(self.staff)
        self.assertEqual(resp.content, b"admin page")

    def test_keeps_view_name_and_docstring(self):
        self.assertEqual(self.view.__name__, "adminPage")
        self.assertEqual(self.view.__doc__, "An admin page.")


class SizeChoicesTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        for value, text in ((2, "Two"), (1, "One")):
            models.SizeChoice.objects.create(
                size=97, type="Number", value=value, text=text
            )
        models.SizeChoice.objects.create(size=97, type="Weight", value=1, text="W")
        models.SizeChoice.objects.create(size=98, type="Number", value=1, text="X")

    def test_choices_for_size_and_type_in_value_order(self):
        self.assertEqual(sizeChoices(97, "Number"), [(1, "One"), (2, "Two")])
        self.assertEqual(sizeChoices(97, "Weight"), [(1, "W")])

    def test_type_ignores_letter_case(self):
        self.assertEqual(sizeChoices(97, "number"), sizeChoices(97, "Number"))

    def test_no_match_gives_empty_list(self):
        self.assertEqual(sizeChoices(96, "Number"), [])
