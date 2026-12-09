"""Card 776: thumbnails made on the server for photos shown small."""

import io
import os
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.core.management import call_command  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from PIL import Image  # type: ignore

from beedb import models

TEMP_MEDIA = tempfile.mkdtemp()


def _jpeg(name="frame.jpg", size=(2000, 1000), orientation=None, colour="green"):
    buf = io.BytesIO()
    kwargs = {}
    if orientation:
        exif = Image.Exif()
        exif[0x0112] = orientation
        kwargs["exif"] = exif
    Image.new("RGB", size, colour).save(buf, format="JPEG", **kwargs)
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


def _transparentPng(name="logo.png"):
    buf = io.BytesIO()
    Image.new("RGBA", (800, 800), (0, 0, 0, 0)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


def _path(name):
    return os.path.join(TEMP_MEDIA, name)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ThumbnailTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("thumb_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="ThumbAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ThumbCol"
        )

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _picture(self, img=None):
        pic = models.Picture(
            title="Brood", beek=self.owner, apiary=self.apiary, colony=self.colony
        )
        pic.img = img or _jpeg()  # type: ignore
        pic.save()
        return pic

    def _thumbImage(self, pic):
        pic.refresh_from_db()
        return Image.open(_path(pic.thumbnail.name))

    # --- made on upload ---------------------------------------------------

    def test_upload_makes_a_small_jpeg_next_to_the_photo(self):
        pic = self._picture()
        pic.refresh_from_db()
        self.assertTrue(pic.thumbnail)
        self.assertEqual(
            os.path.dirname(pic.thumbnail.name),
            os.path.dirname(pic.img.name) + "/thumbs",
        )
        im = self._thumbImage(pic)
        self.assertEqual(im.format, "JPEG")
        self.assertEqual(im.size, (models.THUMBNAIL_MAX, models.THUMBNAIL_MAX // 2))
        self.assertEqual(pic.thumbnailUrl, pic.thumbnail.url)

    def test_thumbnail_is_upright_and_has_no_exif(self):
        # Orientation 6: the camera was turned; the photo shows upright when
        # rotated 90°, so a 2000x1000 file is a 1000x2000 (portrait) photo.
        pic = self._picture(_jpeg(orientation=6))
        im = self._thumbImage(pic)
        self.assertEqual(im.size, (models.THUMBNAIL_MAX // 2, models.THUMBNAIL_MAX))
        self.assertEqual(len(im.getexif()), 0)

    def test_transparent_areas_turn_white(self):
        pic = self._picture(_transparentPng())
        im = self._thumbImage(pic).convert("RGB")
        self.assertEqual(im.getpixel((10, 10)), (255, 255, 255))

    def test_saving_without_a_new_image_keeps_the_thumbnail(self):
        pic = self._picture()
        pic.refresh_from_db()
        name = pic.thumbnail.name
        with mock.patch.object(models.Picture, "makeThumbnail") as make:
            pic.title = "Renamed"
            pic.save()
        make.assert_not_called()
        pic.refresh_from_db()
        self.assertEqual(pic.thumbnail.name, name)

    def test_unreadable_image_falls_back_to_the_full_image(self):
        with mock.patch("PIL.Image.open", side_effect=OSError("bad image")):
            pic = self._picture()
        pic.refresh_from_db()
        self.assertFalse(pic.thumbnail)
        self.assertEqual(pic.thumbnailUrl, pic.img.url)

    # --- replace and delete -----------------------------------------------

    def test_replacing_the_photo_remakes_the_thumbnail(self):
        pic = self._picture()
        pic.refresh_from_db()
        oldThumb = pic.thumbnail.name
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("beedb:photoEdit", args=[pic.id]),
            {"title": "New", "img": _jpeg("new.jpg", size=(1000, 1000))},
        )
        self.assertEqual(resp.status_code, 302)
        pic.refresh_from_db()
        self.assertNotEqual(pic.thumbnail.name, oldThumb)
        self.assertIn("new", pic.thumbnail.name)
        self.assertFalse(os.path.exists(_path(oldThumb)))
        self.assertEqual(self._thumbImage(pic).size, (600, 600))

    def test_deleting_the_photo_removes_its_thumbnail(self):
        pic = self._picture()
        pic.refresh_from_db()
        img, thumb = _path(pic.img.name), _path(pic.thumbnail.name)
        self.assertTrue(os.path.exists(thumb))
        self.client.force_login(self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("beedb:photoDelete", args=[pic.id]))
        self.assertFalse(os.path.exists(img))
        self.assertFalse(os.path.exists(thumb))

    # --- the make_thumbnails command ----------------------------------------

    def test_command_fills_in_missing_thumbnails(self):
        pic = self._picture()
        models.Picture.objects.filter(pk=pic.pk).update(thumbnail=None)
        out = io.StringIO()
        call_command("make_thumbnails", stdout=out)
        pic.refresh_from_db()
        self.assertTrue(pic.thumbnail)
        self.assertTrue(os.path.exists(_path(pic.thumbnail.name)))
        self.assertIn("Thumbnails made: 1", out.getvalue())

    def test_command_leaves_existing_thumbnails_unless_all(self):
        pic = self._picture()
        out = io.StringIO()
        call_command("make_thumbnails", stdout=out)
        self.assertIn("Thumbnails made: 0", out.getvalue())
        call_command("make_thumbnails", "--all", stdout=out)
        self.assertIn("Thumbnails made: 1", out.getvalue())
        pic.refresh_from_db()
        self.assertTrue(os.path.exists(_path(pic.thumbnail.name)))

    # --- pages use the thumbnail --------------------------------------------

    def test_pages_show_the_thumbnail_and_link_the_full_photo(self):
        pic = self._picture()
        ins = models.Inspection.objects.create(colony=self.colony)
        insPic = models.Picture(
            title="Ins",
            beek=self.owner,
            apiary=self.apiary,
            colony=self.colony,
            inspection=ins,
        )
        insPic.img = _jpeg("ins.jpg")  # type: ignore
        insPic.save()
        pic.refresh_from_db()
        insPic.refresh_from_db()
        self.client.force_login(self.owner)
        # (url, picture, whether the page links to the full photo). The small
        # thumbnails in the colony and apiary lists link to the inspection or
        # colony instead.
        pages = [
            (reverse("beedb:colDetail", args=[self.colony.id]), pic, True),
            (reverse("beedb:colDetail", args=[self.colony.id]), insPic, False),
            (reverse("beedb:apDetail", args=[self.apiary.id]), insPic, False),
            (reverse("beedb:inspectDetail", args=[ins.id]), insPic, True),
            (reverse("beedb:inspectSummary", args=[ins.id]), insPic, True),
            (reverse("beedb:photoEdit", args=[pic.id]), pic, True),
            (reverse("beedb:photoDelete", args=[pic.id]), pic, True),
        ]
        for url, p, linksFull in pages:
            resp = self.client.get(url)
            with self.subTest(url=url, pic=p.title):
                self.assertContains(resp, f'src="{p.thumbnail.url}"')
                self.assertNotContains(resp, f'src="{p.img.url}"')
                if linksFull:
                    self.assertContains(resp, f'href="{p.img.url}"')
