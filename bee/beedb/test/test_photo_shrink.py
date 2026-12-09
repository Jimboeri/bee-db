"""Card 775: photos are shrunk in the browser before upload; card 360:
photos can be dragged onto the same forms.

The shrinking (static/beedb/photoShrink.js) and drag and drop
(static/beedb/photoDrop.js) are JavaScript and were checked in Chromium.
These tests make sure every photo upload form is marked for them and that
the scripts are on the page.
"""

from django.contrib.auth.models import User  # type: ignore
from django.contrib.staticfiles import finders  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models


class PhotoShrinkTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("shrink_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="ShrinkAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ShrinkCol"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)
        cls.pic = models.Picture.objects.create(
            title="p", beek=cls.owner, apiary=cls.apiary, img="images/x.jpg"
        )

    def test_script_exists(self):
        self.assertTrue(finders.find("beedb/photoShrink.js"))
        # Card 360: drag and drop onto the same forms.
        self.assertTrue(finders.find("beedb/photoDrop.js"))

    def test_every_photo_form_is_marked_and_loads_the_script(self):
        self.client.force_login(self.owner)
        pages = {
            "apPhotoAdd": [self.apiary.id],
            "colPhotoAdd": [self.colony.id],
            "inspectPhotoAdd": [self.ins.id],
            "photoEdit": [self.pic.id],
        }
        for name, args in pages.items():
            with self.subTest(name):
                resp = self.client.get(reverse(f"beedb:{name}", args=args))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, "data-shrink-photos", count=1)
                self.assertContains(resp, "beedb/photoShrink.js")
                self.assertContains(resp, "beedb/photoDrop.js")
