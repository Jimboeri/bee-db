"""Card 741: upload checks (size, format) and picture target rules."""

import io
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.core.exceptions import ValidationError  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.db import IntegrityError, transaction  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore
from PIL import Image  # type: ignore

from beedb import models

TEMP_MEDIA = tempfile.mkdtemp()

CONTENT_TYPES = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "GIF": "image/gif",
    "WEBP": "image/webp",
    "BMP": "image/bmp",
    "TIFF": "image/tiff",
}


def _image(fmt="PNG", name=None):
    """A real 1x1 image in the given Pillow format, as an upload."""
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format=fmt)
    name = name or f"pic.{fmt.lower()}"
    return SimpleUploadedFile(name, buf.getvalue(), content_type=CONTENT_TYPES[fmt])


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class UploadValidationTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("upload_val_owner")
        cls.apiary = models.Apiary.objects.create(
            apiaryID="UploadValAp", beek=cls.owner
        )
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="UploadValCol"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)
        cls.addUrls = {
            "apiary": reverse("beedb:apPhotoAdd", args=[cls.apiary.id]),
            "colony": reverse("beedb:colPhotoAdd", args=[cls.colony.id]),
            "inspection": reverse("beedb:inspectPhotoAdd", args=[cls.ins.id]),
        }

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.client.force_login(self.owner)

    def _imgErrors(self, resp):
        return " ".join(resp.context["form"].errors.get("img", []))

    def test_accepted_formats_upload_on_every_level(self):
        for level, url in self.addUrls.items():
            for fmt in ("JPEG", "PNG", "WEBP", "GIF"):
                with self.subTest(level=level, fmt=fmt):
                    resp = self.client.post(
                        url, {"title": f"{level}-{fmt}", "img": _image(fmt)}
                    )
                    self.assertEqual(resp.status_code, 302)
                    self.assertTrue(
                        models.Picture.objects.filter(title=f"{level}-{fmt}").exists()
                    )

    def test_other_formats_rejected_on_add(self):
        for fmt in ("BMP", "TIFF"):
            with self.subTest(fmt=fmt):
                resp = self.client.post(
                    self.addUrls["colony"], {"title": fmt, "img": _image(fmt)}
                )
                self.assertEqual(resp.status_code, 200)
                self.assertIn("Only JPEG, PNG, WebP, GIF", self._imgErrors(resp))
                self.assertFalse(models.Picture.objects.filter(title=fmt).exists())

    def test_oversize_rejected_on_add(self):
        with mock.patch.object(models, "PICTURE_MAX_BYTES", 10):
            resp = self.client.post(
                self.addUrls["apiary"], {"title": "Big", "img": _image()}
            )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("or smaller", self._imgErrors(resp))
        self.assertFalse(models.Picture.objects.filter(title="Big").exists())

    def test_bad_replacement_rejected_and_original_kept(self):
        pic = models.Picture(title="Keep", beek=self.owner, apiary=self.apiary)
        pic.img = _image()  # type: ignore
        pic.save()
        oldName = pic.img.name
        url = reverse("beedb:photoEdit", args=[pic.id])
        cases = {
            "format": ({"title": "x", "img": _image("BMP")}, None),
            "size": ({"title": "x", "img": _image()}, 10),
        }
        for case, (data, limit) in cases.items():
            with self.subTest(case=case):
                if limit:
                    with mock.patch.object(models, "PICTURE_MAX_BYTES", limit):
                        resp = self.client.post(url, data)
                else:
                    resp = self.client.post(url, data)
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(self._imgErrors(resp))
                pic.refresh_from_db()
                self.assertEqual(pic.title, "Keep")
                self.assertEqual(pic.img.name, oldName)

    def test_error_message_shows_limit_and_size(self):
        f = _image()
        f.size = 12 * 1024 * 1024
        with self.assertRaises(ValidationError) as cm:
            models.validate_picture_file(f)
        self.assertIn("10 MB or smaller (this one is 12.0 MB)", str(cm.exception))


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PictureTargetTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("target_owner")
        cls.other = User.objects.create_user("target_other")
        cls.apiary = models.Apiary.objects.create(apiaryID="TargetAp", beek=cls.owner)
        cls.apiary2 = models.Apiary.objects.create(apiaryID="TargetAp2", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="TCol")
        cls.colony2 = models.Colony.objects.create(apiary=cls.apiary, colonyID="TCol2")
        cls.ins = models.Inspection.objects.create(colony=cls.colony)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _pic(self, **kwargs):
        defaults = {"title": "T", "beek": self.owner}
        defaults.update(kwargs)
        return models.Picture(**defaults)

    def test_consistent_links_pass_clean(self):
        for kwargs in (
            {"apiary": self.apiary},
            {"apiary": self.apiary, "colony": self.colony},
            {"apiary": self.apiary, "colony": self.colony, "inspection": self.ins},
        ):
            with self.subTest(levels=list(kwargs)):
                self._pic(**kwargs).clean()  # no error

    def test_no_target_fails_clean(self):
        with self.assertRaises(ValidationError):
            self._pic().clean()

    def test_inconsistent_links_fail_clean(self):
        cases = {
            "colony": {
                "apiary": self.apiary,
                "colony": self.colony2,
                "inspection": self.ins,
            },
            "apiary": {"apiary": self.apiary2, "colony": self.colony},
            "beek": {"apiary": self.apiary, "beek": self.other},
        }
        for field, kwargs in cases.items():
            with self.subTest(field=field):
                with self.assertRaises(ValidationError) as cm:
                    self._pic(**kwargs).clean()
                self.assertIn(field, cm.exception.message_dict)

    def test_db_constraint_blocks_picture_without_target(self):
        pic = self._pic()
        pic.img = _image()  # type: ignore
        with self.assertRaises(IntegrityError), transaction.atomic():
            pic.save()

    def test_ordering_newest_id_first_when_upload_time_equal(self):
        now = timezone.now()
        first = self._pic(apiary=self.apiary2, uploadDt=now, title="first")
        first.img = _image()  # type: ignore
        first.save()
        second = self._pic(apiary=self.apiary2, uploadDt=now, title="second")
        second.img = _image()  # type: ignore
        second.save()
        ids = list(
            models.Picture.objects.filter(apiary=self.apiary2).values_list(
                "id", flat=True
            )
        )
        self.assertEqual(ids, [second.id, first.id])
