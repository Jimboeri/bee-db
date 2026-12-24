"""Card 949: a printable QR label for a colony that opens the colony page."""

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models, views


class ColonyQRTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            "qr_owner@example.com", first_name="Pat", last_name="Hive"
        )
        cls.owner.profile.bkRegistration = "AB1234"  # type: ignore
        cls.owner.profile.save()  # type: ignore
        cls.other = User.objects.create_user("qr_other@example.com")
        cls.apiary = models.Apiary.objects.create(apiaryID="QR yard", beek=cls.owner)
        cls.col = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="Kowhai", status="C"
        )

    def _get(self, user, **extra):
        self.client.force_login(user)
        return self.client.get(reverse("beedb:colQR", args=[self.col.id]), **extra)

    def test_owner_gets_the_label(self):
        resp = self._get(self.owner)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/colQR.html")
        html = resp.content.decode()
        self.assertIn('<div class="qr_reg">AB1234</div>', html)
        self.assertIn("Colony Kowhai", html)
        self.assertIn('<div class="qr_beek">Pat Hive</div>', html)
        self.assertIn("<svg", html)

    def test_code_opens_the_colony_page(self):
        resp = self._get(self.owner)
        url = f"http://testserver/beedb/colony/{self.col.id}/"
        self.assertEqual(resp.context["qrUrl"], url)
        self.assertEqual(resp.context["qrSvg"], views._qrSvg(url))

    @override_settings(SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"))
    def test_code_uses_https_behind_the_proxy(self):
        resp = self._get(self.owner, HTTP_X_FORWARDED_PROTO="https")
        self.assertTrue(resp.context["qrUrl"].startswith("https://"))

    def test_label_is_165mm_tall(self):
        html = self._get(self.owner).content.decode()
        self.assertIn("height: 165mm;", html)

    def test_svg_has_no_fixed_size(self):
        # Sized by the page's CSS (100 mm square), so it prints at that size.
        svg = views._qrSvg("https://example.com/beedb/colony/1/")
        self.assertTrue(svg.startswith("<svg viewBox="))
        self.assertNotIn("width=", svg.split(">")[0])

    def test_other_beekeeper_is_turned_away(self):
        resp = self._get(self.other)
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
        self.assertNotIn("Kowhai", resp.content.decode())

    def test_anonymous_is_sent_to_login(self):
        resp = self.client.get(reverse("beedb:colQR", args=[self.col.id]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("beedb:login").rstrip("/"), resp.url)

    def test_no_registration_number(self):
        self.owner.profile.bkRegistration = ""  # type: ignore
        self.owner.profile.save()  # type: ignore
        html = self._get(self.owner).content.decode()
        self.assertNotIn("Beekeeper registration</div>", html)
        self.assertIn("registration number isn't set", html)
        self.assertIn(reverse("beedb:profileMod"), html)

    def test_no_name_never_prints_the_email(self):
        self.owner.first_name = self.owner.last_name = ""
        self.owner.save()
        html = self._get(self.owner).content.decode()
        self.assertNotIn('class="qr_beek"', html)
        self.assertNotIn("qr_owner@example.com", html)

    def test_names_are_escaped(self):
        models.Colony.objects.filter(pk=self.col.pk).update(colonyID="<b>K</b>")
        html = self._get(self.owner).content.decode()
        self.assertNotIn("<b>K</b>", html)
        self.assertIn("&lt;b&gt;K&lt;/b&gt;", html)

    def test_colony_menu_links_to_the_label(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:colDetail", args=[self.col.id]))
        self.assertContains(resp, reverse("beedb:colQR", args=[self.col.id]))
