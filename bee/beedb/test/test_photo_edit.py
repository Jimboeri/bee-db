"""View tests for editing a picture's title / replacing its file (photoEdit)."""

import io
import os
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.db import transaction  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from PIL import Image  # type: ignore

from beedb import models

TEMP_MEDIA = tempfile.mkdtemp()


def _png(name="hive.png", colour="red"):
    """Return a real 1x1 PNG upload so ImageField validation passes."""
    buf = io.BytesIO()
    Image.new("RGB", (1, 1), colour).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PhotoEditTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("photo_edit_owner")
        cls.other = User.objects.create_user("photo_edit_other")
        cls.superuser = User.objects.create_superuser("photo_edit_super")
        cls.apiary = models.Apiary.objects.create(
            apiaryID="PhotoEditAp", beek=cls.owner
        )
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="PhotoEditCol"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _picture(self, level="apiary", title="Original"):
        pic = models.Picture(title=title, beek=self.owner, apiary=self.apiary)
        if level in ("colony", "inspection"):
            pic.colony = self.colony
        if level == "inspection":
            pic.inspection = self.ins
        pic.img = _png("orig.png")  # type: ignore
        pic.save()
        return pic

    def _url(self, pic):
        return reverse("beedb:photoEdit", args=[pic.id])

    # --- access -----------------------------------------------------------

    def test_anonymous_redirected_to_login(self):
        pic = self._picture()
        resp = self.client.get(self._url(pic))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)

    def test_owner_gets_form_with_current_title(self):
        pic = self._picture()
        self.client.force_login(self.owner)
        resp = self.client.get(self._url(pic))
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "beedb/photoEdit.html")
        self.assertEqual(resp.context["form"].initial["title"], "Original")

    def test_non_owner_denied(self):
        pic = self._picture()
        self.client.force_login(self.other)
        resp = self.client.post(self._url(pic), {"title": "Hacked"})
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
        pic.refresh_from_db()
        self.assertEqual(pic.title, "Original")

    def test_superuser_viewing_beek_cannot_edit(self):
        pic = self._picture()
        self.client.force_login(self.superuser)
        resp = self.client.post(
            self._url(pic) + f"?beek={self.owner.id}", {"title": "Admin edit"}
        )
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
        pic.refresh_from_db()
        self.assertEqual(pic.title, "Original")

    def test_missing_picture_404(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:photoEdit", args=[999999]))
        self.assertEqual(resp.status_code, 404)

    # --- editing ----------------------------------------------------------

    def test_owner_edits_title_keeps_file(self):
        pic = self._picture()
        oldName = pic.img.name
        self.client.force_login(self.owner)
        resp = self.client.post(self._url(pic), {"title": "New title"})
        self.assertRedirects(
            resp,
            reverse("beedb:apDetail", args=[self.apiary.id]),
            fetch_redirect_response=False,
        )
        pic.refresh_from_db()
        self.assertEqual(pic.title, "New title")
        self.assertEqual(pic.img.name, oldName)
        self.assertTrue(pic.img.storage.exists(oldName))

    def test_owner_replaces_file_and_old_file_removed(self):
        for level in ("apiary", "colony", "inspection"):
            with self.subTest(level=level):
                pic = self._picture(level)
                oldName = pic.img.name
                self.assertTrue(pic.img.storage.exists(oldName))
                self.client.force_login(self.owner)
                self.client.post(
                    self._url(pic),
                    {"title": "Replaced", "img": _png("new.png", "blue")},
                )
                pic.refresh_from_db()
                self.assertEqual(os.path.basename(pic.img.name), "new.png")
                self.assertTrue(pic.img.storage.exists(pic.img.name))
                self.assertFalse(pic.img.storage.exists(oldName))

    def test_redirects_to_most_specific_parent(self):
        cases = {
            "colony": reverse("beedb:colDetail", args=[self.colony.id]),
            "inspection": reverse("beedb:inspectDetail", args=[self.ins.id]),
        }
        self.client.force_login(self.owner)
        for level, expected in cases.items():
            with self.subTest(level=level):
                pic = self._picture(level)
                resp = self.client.post(self._url(pic), {"title": "x"})
                self.assertRedirects(resp, expected, fetch_redirect_response=False)

    def test_next_param_used_when_safe(self):
        pic = self._picture("inspection")
        target = reverse("beedb:colDetail", args=[self.colony.id])
        self.client.force_login(self.owner)
        resp = self.client.post(self._url(pic), {"title": "x", "next": target})
        self.assertRedirects(resp, target, fetch_redirect_response=False)

    def test_external_next_param_ignored(self):
        pic = self._picture()
        self.client.force_login(self.owner)
        resp = self.client.post(
            self._url(pic), {"title": "x", "next": "https://evil.example.com/"}
        )
        self.assertRedirects(
            resp,
            reverse("beedb:apDetail", args=[self.apiary.id]),
            fetch_redirect_response=False,
        )

    # --- failed replacement ----------------------------------------------

    def test_invalid_upload_keeps_original(self):
        pic = self._picture()
        oldName = pic.img.name
        self.client.force_login(self.owner)
        bad = SimpleUploadedFile("bad.png", b"not an image", content_type="image/png")
        resp = self.client.post(self._url(pic), {"title": "Changed", "img": bad})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors.get("img"))
        pic.refresh_from_db()
        self.assertEqual(pic.title, "Original")
        self.assertEqual(pic.img.name, oldName)
        self.assertTrue(pic.img.storage.exists(oldName))

    def test_failed_save_keeps_original_and_drops_new_file(self):
        pic = self._picture()
        oldName = pic.img.name
        storage = pic.img.storage
        before = set(storage.listdir(os.path.dirname(oldName))[1])
        self.client.force_login(self.owner)
        # Fail at the DB write, after the new file has been stored.
        # The savepoint stops the simulated failure breaking the test transaction.
        with (
            mock.patch(
                "django.db.models.Model._do_update",
                side_effect=RuntimeError("db down"),
            ),
            self.assertRaises(RuntimeError),
            transaction.atomic(),
        ):
            self.client.post(
                self._url(pic), {"title": "x", "img": _png("new.png", "blue")}
            )
        pic.refresh_from_db()
        self.assertEqual(pic.title, "Original")
        self.assertEqual(pic.img.name, oldName)
        self.assertTrue(storage.exists(oldName))
        after = set(storage.listdir(os.path.dirname(oldName))[1])
        self.assertEqual(before, after)
