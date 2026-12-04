"""View tests for adding a photo to an inspection (inspectPhotoAdd)."""

import io
import shutil
import tempfile

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from PIL import Image  # type: ignore

from beedb import models

TEMP_MEDIA = tempfile.mkdtemp()


def _png(name="hive.png"):
    """Return a real 1x1 PNG upload so ImageField validation passes."""
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class InspectPhotoAddTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("insp_photo_owner")
        cls.other = User.objects.create_user("insp_photo_other")
        cls.apiary = models.Apiary.objects.create(
            apiaryID="InspPhotoAp", beek=cls.owner
        )
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="InspPhotoCol"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)
        cls.url = reverse("beedb:inspectPhotoAdd", args=[cls.ins.id])

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)

    def test_owner_gets_form(self):
        self.client.force_login(self.owner)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/inspectPhotoAdd.html")

    def test_owner_upload_creates_linked_picture(self):
        self.client.force_login(self.owner)
        resp = self.client.post(self.url, {"title": "Brood frame", "img": _png()})
        self.assertRedirects(
            resp,
            reverse("beedb:inspectDetail", args=[self.ins.id]),
            fetch_redirect_response=False,
        )
        pic = models.Picture.objects.get(title="Brood frame")
        self.assertEqual(pic.inspection, self.ins)
        self.assertEqual(pic.colony, self.colony)
        self.assertEqual(pic.apiary, self.apiary)
        self.assertEqual(pic.beek, self.owner)
        self.assertEqual(
            pic.img.name,
            f"images/{self.owner.id}/{self.apiary.id}/{self.colony.id}"
            f"/{self.ins.id}/hive.png",
        )

    def test_non_owner_get_denied(self):
        self.client.force_login(self.other)
        resp = self.client.get(self.url)
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")

    def test_non_owner_post_creates_nothing(self):
        self.client.force_login(self.other)
        resp = self.client.post(self.url, {"title": "Sneaky", "img": _png()})
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
        self.assertFalse(models.Picture.objects.filter(title="Sneaky").exists())

    def test_invalid_upload_rerenders_form(self):
        self.client.force_login(self.owner)
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        resp = self.client.post(self.url, {"title": "Bad", "img": bad})
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/inspectPhotoAdd.html")
        self.assertFalse(models.Picture.objects.filter(title="Bad").exists())

    def test_inspection_page_shows_link_to_owner(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:inspectDetail", args=[self.ins.id]))
        self.assertContains(resp, self.url)

    def test_missing_inspection_404(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:inspectPhotoAdd", args=[999999]))
        self.assertEqual(resp.status_code, 404)
