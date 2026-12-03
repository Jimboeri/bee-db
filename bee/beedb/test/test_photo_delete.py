"""Deleting pictures: the photoDelete view, file cleanup, and cascades."""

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
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PhotoDeleteTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("photo_del_owner")
        cls.other = User.objects.create_user("photo_del_other")
        cls.superuser = User.objects.create_superuser("photo_del_super")
        cls.apiary = models.Apiary.objects.create(apiaryID="PhotoDelAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="PhotoDelCol"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _picture(self, level="apiary", apiary=None, colony=None, ins=None):
        apiary = apiary or self.apiary
        pic = models.Picture(title="Pic", beek=self.owner, apiary=apiary)
        if level in ("colony", "inspection"):
            pic.colony = colony or self.colony
        if level == "inspection":
            pic.inspection = ins or self.ins
        pic.img = _png()  # type: ignore
        pic.save()
        return pic

    def _url(self, pic):
        return reverse("beedb:photoDelete", args=[pic.id])

    def _post(self, pic, data=None):
        # Run on_commit callbacks so the file cleanup happens inside the test.
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self._url(pic), data or {})

    # --- access -----------------------------------------------------------

    def test_anonymous_redirected_to_login(self):
        pic = self._picture()
        resp = self.client.post(self._url(pic))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)
        self.assertTrue(models.Picture.objects.filter(id=pic.id).exists())

    def test_non_owner_denied(self):
        pic = self._picture()
        self.client.force_login(self.other)
        resp = self._post(pic)
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
        self.assertTrue(models.Picture.objects.filter(id=pic.id).exists())
        self.assertTrue(pic.img.storage.exists(pic.img.name))

    def test_superuser_viewing_beek_cannot_delete(self):
        pic = self._picture()
        self.client.force_login(self.superuser)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(self._url(pic) + f"?beek={self.owner.id}")
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
        self.assertTrue(models.Picture.objects.filter(id=pic.id).exists())

    def test_get_shows_confirmation_and_does_not_delete(self):
        pic = self._picture()
        self.client.force_login(self.owner)
        resp = self.client.get(self._url(pic))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/photoDelete.html")
        self.assertTrue(models.Picture.objects.filter(id=pic.id).exists())
        self.assertTrue(pic.img.storage.exists(pic.img.name))

    # --- deleting ---------------------------------------------------------

    def test_owner_deletes_row_and_file_at_each_level(self):
        expected = {
            "apiary": reverse("beedb:apDetail", args=[self.apiary.id]),
            "colony": reverse("beedb:colDetail", args=[self.colony.id]),
            "inspection": reverse("beedb:inspectDetail", args=[self.ins.id]),
        }
        self.client.force_login(self.owner)
        for level, parentUrl in expected.items():
            with self.subTest(level=level):
                pic = self._picture(level)
                name = pic.img.name
                resp = self._post(pic)
                self.assertRedirects(resp, parentUrl, fetch_redirect_response=False)
                self.assertFalse(models.Picture.objects.filter(id=pic.id).exists())
                self.assertFalse(pic.img.storage.exists(name))

    def test_next_param_used_when_safe(self):
        pic = self._picture("inspection")
        target = reverse("beedb:colDetail", args=[self.colony.id])
        self.client.force_login(self.owner)
        resp = self._post(pic, {"next": target})
        self.assertRedirects(resp, target, fetch_redirect_response=False)

    def test_missing_file_does_not_crash(self):
        pic = self._picture()
        pic.img.storage.delete(pic.img.name)
        self.client.force_login(self.owner)
        resp = self._post(pic)
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(models.Picture.objects.filter(id=pic.id).exists())

    # --- cascades from parents --------------------------------------------

    def test_deleting_inspection_deletes_its_pictures_and_files(self):
        ins = models.Inspection.objects.create(colony=self.colony)
        insPic = self._picture("inspection", ins=ins)
        colPic = self._picture("colony")
        insName = insPic.img.name
        self.client.force_login(self.owner)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("beedb:inspectDel", args=[ins.id]))
        self.assertFalse(models.Picture.objects.filter(id=insPic.id).exists())
        self.assertFalse(insPic.img.storage.exists(insName))
        # The colony's own picture is untouched.
        self.assertTrue(models.Picture.objects.filter(id=colPic.id).exists())
        self.assertTrue(colPic.img.storage.exists(colPic.img.name))

    def test_inspection_delete_page_warns_about_photos(self):
        ins = models.Inspection.objects.create(colony=self.colony)
        self._picture("inspection", ins=ins)
        self._picture("inspection", ins=ins)
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:inspectDel", args=[ins.id]))
        self.assertEqual(resp.context["photoCount"], 2)
        self.assertContains(resp, "has 2 photos")

    def test_deleting_apiary_cascades_to_all_its_pictures(self):
        ap = models.Apiary.objects.create(apiaryID="PhotoDelAp2", beek=self.owner)
        col = models.Colony.objects.create(apiary=ap, colonyID="PhotoDelCol2")
        ins = models.Inspection.objects.create(colony=col)
        pics = [
            self._picture("apiary", apiary=ap),
            self._picture("colony", apiary=ap, colony=col),
            self._picture("inspection", apiary=ap, colony=col, ins=ins),
        ]
        names = [p.img.name for p in pics]
        with self.captureOnCommitCallbacks(execute=True):
            ap.delete()
        self.assertFalse(
            models.Picture.objects.filter(id__in=[p.id for p in pics]).exists()
        )
        storage = pics[0].img.storage
        for name in names:
            self.assertFalse(storage.exists(name))


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class InspectDetailPicturesTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("ins_pics_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="InsPicsAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="InsPicsCol"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def test_inspection_page_lists_pictures_with_actions(self):
        pic = models.Picture(
            title="Frame",
            beek=self.owner,
            apiary=self.apiary,
            colony=self.colony,
            inspection=self.ins,
        )
        pic.img = _png()  # type: ignore
        pic.save()
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:inspectDetail", args=[self.ins.id]))
        self.assertEqual(list(resp.context["insPics"]), [pic])
        self.assertContains(resp, reverse("beedb:photoEdit", args=[pic.id]))
        self.assertContains(resp, reverse("beedb:photoDelete", args=[pic.id]))
