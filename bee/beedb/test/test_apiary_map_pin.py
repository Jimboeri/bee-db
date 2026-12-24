"""Card 946: set an apiary's latitude and longitude with a pin on a map."""

from decimal import Decimal

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models, views


class ApiaryMapPinTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("pin_owner")
        cls.newbie = User.objects.create_user("pin_newbie")
        cls.home = models.Apiary.objects.create(
            apiaryID="Home orchard",
            beek=cls.owner,
            latitude=Decimal("-36.8485000"),
            longitude=Decimal("174.7633000"),
        )
        cls.nowhere = models.Apiary.objects.create(apiaryID="Unplaced", beek=cls.owner)

    def _get(self, user, url):
        self.client.force_login(user)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        return resp

    def test_add_form_has_the_map(self):
        resp = self._get(self.owner, reverse("beedb:apAdd"))
        html = resp.content.decode()
        self.assertIn('id="ap_map_picker"', html)
        self.assertIn("beedb/apiaryMapPicker.js", html)
        self.assertIn("leaflet@1.9.4/dist/leaflet.js", html)
        self.assertIn('id="map-start"', html)
        self.assertIn("Use my location", html)

    def test_change_form_has_the_map(self):
        resp = self._get(self.owner, reverse("beedb:apMod", args=[self.home.id]))
        self.assertIn('id="ap_map_picker"', resp.content.decode())

    def test_change_form_starts_on_the_apiary_with_a_pin(self):
        resp = self._get(self.owner, reverse("beedb:apMod", args=[self.home.id]))
        self.assertEqual(
            resp.context["mapStart"],
            {"lat": -36.8485, "lng": 174.7633, "zoom": 17, "pin": True},
        )

    def test_unplaced_apiary_starts_over_another_without_a_pin(self):
        resp = self._get(self.owner, reverse("beedb:apMod", args=[self.nowhere.id]))
        self.assertEqual(
            resp.context["mapStart"],
            {"lat": -36.8485, "lng": 174.7633, "zoom": 13, "pin": False},
        )

    def test_add_starts_over_the_beekeepers_apiaries(self):
        resp = self._get(self.owner, reverse("beedb:apAdd"))
        self.assertFalse(resp.context["mapStart"]["pin"])
        self.assertEqual(resp.context["mapStart"]["lat"], -36.8485)

    def test_first_apiary_starts_over_new_zealand(self):
        resp = self._get(self.newbie, reverse("beedb:apAdd"))
        self.assertEqual(resp.context["mapStart"], views.MAP_DEFAULT)

    def test_invalid_post_keeps_the_typed_location(self):
        self.client.force_login(self.newbie)
        resp = self.client.post(
            reverse("beedb:apAdd"),
            {"apiaryID": "", "latitude": "-41.2865", "longitude": "174.7762"},
        )
        self.assertEqual(resp.status_code, 200)  # the name is missing
        self.assertEqual(
            resp.context["mapStart"],
            {"lat": -41.2865, "lng": 174.7762, "zoom": 17, "pin": True},
        )

    def test_nonsense_numbers_dont_break_the_map(self):
        self.client.force_login(self.newbie)
        for lat, lng in [("abc", "174"), ("95", "174"), ("nan", "inf")]:
            resp = self.client.post(
                reverse("beedb:apAdd"),
                {"apiaryID": "", "latitude": lat, "longitude": lng},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.context["mapStart"], views.MAP_DEFAULT)

    def test_saving_a_pinned_location(self):
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("beedb:apMod", args=[self.nowhere.id]),
            {
                "apiaryID": "Unplaced",
                "latitude": "-36.9012345",
                "longitude": "174.8123456",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.nowhere.refresh_from_db()
        self.assertEqual(self.nowhere.latitude, Decimal("-36.9012345"))
        self.assertEqual(self.nowhere.longitude, Decimal("174.8123456"))
