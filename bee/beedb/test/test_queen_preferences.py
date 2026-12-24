"""Card 913 (Queens 1, part of card 18): queen tracking is an option each
beekeeper turns on in their Queen preferences."""

from django.contrib.auth.models import AnonymousUser, User  # type: ignore
from django.test import RequestFactory, TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import context_processors, models
from beedb.queens import queensEnabled


class QueenPrefBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_pref", first_name="Pat")

    def setUp(self):
        self.client.force_login(self.beek)

    def _profile(self):
        return models.Profile.objects.get(user=self.beek)

    def _turnOn(self):
        p = self._profile()
        p.trackQueens = True
        p.save()


class QueenPrefDefaultsTests(QueenPrefBase):
    def test_off_by_default(self):
        p = self._profile()
        self.assertIs(p.trackQueens, False)
        self.assertEqual(p.queenReplaceYears, 2)


class QueenPrefPageTests(QueenPrefBase):
    url = reverse("beedb:queenPrefDetail")

    def test_page_is_the_form_with_current_values(self):
        resp = self.client.get(self.url)
        self.assertContains(
            resp, '<h1 class="bd-page-title">Queen preferences</h1>', html=True
        )
        self.assertContains(resp, 'name="trackQueens"')
        self.assertIs(resp.context["form"]["trackQueens"].value(), False)
        self.assertContains(resp, 'name="queenReplaceYears"')
        self.assertContains(resp, 'value="2"')
        self.assertContains(resp, 'value="Save changes"')

    def test_turn_on_and_says_so(self):
        resp = self.client.post(
            self.url, {"trackQueens": "on", "queenReplaceYears": 3}, follow=True
        )
        self.assertRedirects(resp, self.url)
        self.assertContains(resp, "Queen preferences saved.")
        p = self._profile()
        self.assertIs(p.trackQueens, True)
        self.assertEqual(p.queenReplaceYears, 3)

    def test_turn_off(self):
        self._turnOn()
        self.client.post(self.url, {"queenReplaceYears": 2})
        self.assertIs(self._profile().trackQueens, False)

    def test_replace_years_must_be_1_to_10(self):
        for years in (0, 11):
            with self.subTest(years=years):
                resp = self.client.post(
                    self.url, {"trackQueens": "on", "queenReplaceYears": years}
                )
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(resp.context["form"].errors["queenReplaceYears"])
                self.assertIs(self._profile().trackQueens, False)

    def test_in_profile_menu(self):
        resp = self.client.get(reverse("beedb:profileDetail"))
        self.assertContains(resp, f'href="{self.url}"')
        self.assertContains(resp, "Queen preferences")

    def test_anonymous_redirected_to_login(self):
        self.client.logout()
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)


class QueensEnabledTests(QueenPrefBase):
    def test_follows_the_preference(self):
        self.assertFalse(queensEnabled(self.beek))
        self._turnOn()
        self.assertTrue(queensEnabled(User.objects.get(pk=self.beek.pk)))

    def test_anonymous_and_missing_user(self):
        self.assertFalse(queensEnabled(AnonymousUser()))
        self.assertFalse(queensEnabled(None))


class QueenContextTests(QueenPrefBase):
    def _context(self, user):
        request = RequestFactory().get("/")
        request.user = user
        return context_processors.queen_settings(request)

    def test_signed_in(self):
        self.assertEqual(self._context(self.beek), {"trackQueens": False})
        self._turnOn()
        user = User.objects.get(pk=self.beek.pk)
        self.assertEqual(self._context(user), {"trackQueens": True})

    def test_anonymous(self):
        self.assertEqual(self._context(AnonymousUser()), {"trackQueens": False})

    def test_templates_get_it(self):
        self._turnOn()
        resp = self.client.get(reverse("beedb:reports"))
        self.assertIs(resp.context["trackQueens"], True)
