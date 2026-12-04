"""Apiary and colony detail pages: photo galleries and row thumbnails."""

import datetime
import io
import shutil
import tempfile

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore
from PIL import Image  # type: ignore

from beedb import models

TEMP_MEDIA = tempfile.mkdtemp()


def _png(name):
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ApDetailImagesTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("ap_img_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="ApImgAp", beek=cls.owner)
        cls.colA = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ApImgColA", status="C"
        )
        cls.colB = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ApImgColB", status="C"
        )
        cls.url = reverse("beedb:apDetail", args=[cls.apiary.id])

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _pic(self, title, daysAgo, colony=None):
        pic = models.Picture(
            title=title,
            beek=self.owner,
            apiary=self.apiary,
            colony=colony,
            uploadDt=timezone.now() - datetime.timedelta(days=daysAgo),
        )
        pic.img = _png(f"{title}.png")  # type: ignore
        pic.save()
        return pic

    def _get(self):
        self.client.force_login(self.owner)
        return self.client.get(self.url)

    def test_no_pictures(self):
        resp = self._get()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context["apPics"]), [])
        self.assertNotContains(resp, 'id="ap_pictures"')
        for c in resp.context["liveCol"]:
            self.assertIsNone(c["thumb"])

    def test_shows_three_newest_apiary_pictures(self):
        for i in range(5):
            self._pic(f"ap{i}", daysAgo=i)
        resp = self._get()
        titles = [p.title for p in resp.context["apPics"]]
        self.assertEqual(titles, ["ap0", "ap1", "ap2"])
        self.assertContains(resp, 'id="ap_pictures"')

    def test_colony_pictures_not_in_apiary_gallery(self):
        self._pic("apOnly", daysAgo=5)
        self._pic("colPic", daysAgo=0, colony=self.colA)
        resp = self._get()
        titles = [p.title for p in resp.context["apPics"]]
        self.assertEqual(titles, ["apOnly"])

    def test_colony_thumbnail_is_newest_colony_picture(self):
        self._pic("old", daysAgo=10, colony=self.colA)
        newest = self._pic("new", daysAgo=1, colony=self.colA)
        resp = self._get()
        thumbs = {c["colony"].id: c["thumb"] for c in resp.context["liveCol"]}
        self.assertEqual(thumbs[self.colA.id], newest)
        self.assertIsNone(thumbs[self.colB.id])
        self.assertContains(resp, 'class="col-thumb"', count=1)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ColDetailImagesTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("col_img_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="ColImgAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ColImgCol", status="C"
        )
        cls.insA = models.Inspection.objects.create(colony=cls.colony)
        cls.insB = models.Inspection.objects.create(colony=cls.colony)
        cls.url = reverse("beedb:colDetail", args=[cls.colony.id])

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _pic(self, title, daysAgo, inspection=None):
        pic = models.Picture(
            title=title,
            beek=self.owner,
            apiary=self.apiary,
            colony=self.colony,
            inspection=inspection,
            uploadDt=timezone.now() - datetime.timedelta(days=daysAgo),
        )
        pic.img = _png(f"{title}.png")  # type: ignore
        pic.save()
        return pic

    def _get(self):
        self.client.force_login(self.owner)
        return self.client.get(self.url)

    def test_no_pictures(self):
        resp = self._get()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context["colPics"]), [])
        self.assertNotContains(resp, 'id="col_pictures"')
        self.assertNotContains(resp, 'class="col-thumb"')

    def test_shows_three_newest_colony_pictures_only(self):
        for i in range(4):
            self._pic(f"col{i}", daysAgo=i + 1)
        self._pic("insPic", daysAgo=0, inspection=self.insA)
        resp = self._get()
        titles = [p.title for p in resp.context["colPics"]]
        self.assertEqual(titles, ["col0", "col1", "col2"])

    def test_inspection_thumbnail_is_newest_inspection_picture(self):
        self._pic("old", daysAgo=10, inspection=self.insA)
        newest = self._pic("new", daysAgo=1, inspection=self.insA)
        resp = self._get()
        thumbs = {i.id: i.thumb for i in resp.context["pastInspections"]}
        self.assertEqual(thumbs[self.insA.id], newest)
        self.assertIsNone(thumbs[self.insB.id])
        self.assertContains(resp, 'class="col-thumb"', count=1)
