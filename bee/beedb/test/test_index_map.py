"""Card 944: apiaries on the home-page map link to the apiary."""

from decimal import Decimal

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models


class IndexMapLinkTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("map_owner")
        cls.admin = User.objects.create_user("map_admin", is_staff=True)
        cls.home = models.Apiary.objects.create(
            apiaryID="Home orchard",
            beek=cls.owner,
            latitude=Decimal("-36.8485000"),
            longitude=Decimal("174.7633000"),
        )
        cls.odd = models.Apiary.objects.create(
            apiaryID='Bob\'s "top" <b>field</b>',
            beek=cls.owner,
            latitude=Decimal("-36.9000000"),
            longitude=Decimal("174.8000000"),
        )
        cls.nowhere = models.Apiary.objects.create(
            apiaryID="NoLocation", beek=cls.owner
        )
        cls.retired = models.Apiary.objects.create(
            apiaryID="OldSite",
            beek=cls.owner,
            status="R",
            latitude=Decimal("-37.0000000"),
            longitude=Decimal("175.0000000"),
        )

    def _page(self, user, query=""):
        self.client.force_login(user)
        resp = self.client.get(reverse("beedb:index") + query)
        self.assertEqual(resp.status_code, 200)
        return resp.content.decode()

    def test_marker_links_to_apiary(self):
        html = self._page(self.owner)
        url = reverse("beedb:apDetail", args=[self.home.id])
        self.assertIn(
            f'apiaryMarker("{self.home.id}", -36.8485000, 174.7633000,\n'
            f'          "Home orchard", "{url}");',
            html,
        )

    def test_marker_and_label_open_the_apiary(self):
        html = self._page(self.owner)
        self.assertIn('.on("click", function () { window.location.href = url; })', html)
        self.assertIn('marker.getTooltip().on("click"', html)
        self.assertIn("interactive: true", html)

    def test_name_is_escaped_for_javascript_and_set_as_text(self):
        html = self._page(self.owner)
        self.assertIn(
            "Bob\\u0027s \\u0022top\\u0022 \\u003Cb\\u003Efield\\u003C/b\\u003E", html
        )
        self.assertNotIn("<b>field</b>", html)
        self.assertIn("label.textContent = name;", html)

    def test_apiary_without_location_has_no_marker(self):
        html = self._page(self.owner)
        self.assertNotIn(f'apiaryMarker("{self.nowhere.id}"', html)
        self.assertNotIn("None, None", html)

    def test_retired_apiary_has_no_marker(self):
        html = self._page(self.owner)
        self.assertNotIn(f'apiaryMarker("{self.retired.id}"', html)

    def test_admin_viewing_keeps_beekeeper_in_link(self):
        html = self._page(self.admin, f"?beek={self.owner.id}")
        url = reverse("beedb:apDetail", args=[self.home.id])
        # escapejs writes "=" as \u003D; JavaScript reads it back as "="
        self.assertIn(f'"{url}?beek\\u003D{self.owner.id}");', html)
