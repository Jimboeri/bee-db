"""Card 743: all-photos pages; card 738: apiary/colony photo add and galleries."""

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
NOT_AUTHORISED = "beedb/not_authorised.html"


def _png(name="pic.png"):
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PhotoPagesBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("photo_list_owner")
        cls.other = User.objects.create_user("photo_list_other")
        cls.admin = User.objects.create_user("photo_list_admin", is_staff=True)
        cls.apiary = models.Apiary.objects.create(apiaryID="ListAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ListCol", status="C"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony, dt=timezone.now())

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _pic(self, title, daysAgo=0, colony=None, inspection=None):
        pic = models.Picture(
            title=title,
            beek=self.owner,
            apiary=self.apiary,
            colony=colony,
            inspection=inspection,
            uploadDt=timezone.now() - datetime.timedelta(days=daysAgo),
        )
        pic.img = _png(f"{title}.png")  # type: ignore
        pic.save()
        return pic

    def _apPics(self, n):
        return [self._pic(f"Ap{i}", daysAgo=i) for i in range(n)]

    def _colPics(self, n):
        return [self._pic(f"Col{i}", daysAgo=i, colony=self.colony) for i in range(n)]


class ShowAllLinkTests(PhotoPagesBase):
    def _get(self, name, ref):
        self.client.force_login(self.owner)
        return self.client.get(reverse(f"beedb:{name}", args=[ref]))

    def test_no_link_with_three_or_fewer(self):
        self._apPics(3)
        self._colPics(3)
        self.assertNotContains(self._get("apDetail", self.apiary.id), "Show all photos")
        self.assertNotContains(
            self._get("colDetail", self.colony.id), "Show all photos"
        )

    def test_link_with_count_above_three(self):
        self._apPics(4)
        self._colPics(5)
        resp = self._get("apDetail", self.apiary.id)
        self.assertContains(resp, "Show all photos (4)")
        self.assertContains(resp, reverse("beedb:apPhotos", args=[self.apiary.id]))
        resp = self._get("colDetail", self.colony.id)
        self.assertContains(resp, "Show all photos (5)")
        self.assertContains(resp, reverse("beedb:colPhotos", args=[self.colony.id]))

    def test_count_ignores_lower_level_photos(self):
        # Colony photos don't count for the apiary, inspection ones not for the colony.
        self._apPics(2)
        self._colPics(2)
        for i in range(3):
            self._pic(f"Ins{i}", colony=self.colony, inspection=self.ins)
        self.assertNotContains(self._get("apDetail", self.apiary.id), "Show all photos")
        self.assertNotContains(
            self._get("colDetail", self.colony.id), "Show all photos"
        )

    def test_admin_link_keeps_beek_param(self):
        self._apPics(4)
        self.client.force_login(self.admin)
        resp = self.client.get(
            reverse("beedb:apDetail", args=[self.apiary.id]) + f"?beek={self.owner.id}"
        )
        self.assertContains(
            resp,
            reverse("beedb:apPhotos", args=[self.apiary.id]) + f"?beek={self.owner.id}",
        )


class AllPhotosPageTests(PhotoPagesBase):
    def test_apiary_page_lists_every_apiary_photo_newest_first(self):
        self._apPics(5)
        self._pic("ColonyOnly", colony=self.colony)
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:apPhotos", args=[self.apiary.id]))
        self.assertEqual(resp.status_code, 200)
        titles = [p.title for p in resp.context["pics"]]
        self.assertEqual(titles, ["Ap0", "Ap1", "Ap2", "Ap3", "Ap4"])
        self.assertContains(resp, "Photos of apiary ListAp")

    def test_colony_page_lists_every_colony_photo_newest_first(self):
        self._colPics(4)
        self._pic("InsOnly", colony=self.colony, inspection=self.ins)
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:colPhotos", args=[self.colony.id]))
        titles = [p.title for p in resp.context["pics"]]
        self.assertEqual(titles, ["Col0", "Col1", "Col2", "Col3"])

    def test_edit_and_delete_return_to_all_photos_page(self):
        pic = self._apPics(4)[3]
        url = reverse("beedb:apPhotos", args=[self.apiary.id])
        self.client.force_login(self.owner)
        resp = self.client.get(url)
        self.assertContains(
            resp, f"{reverse('beedb:photoEdit', args=[pic.id])}?next={url}"
        )
        self.assertContains(
            resp, f"{reverse('beedb:photoDelete', args=[pic.id])}?next={url}"
        )
        # Deleting the oldest photo (not shown on the apiary page) works.
        resp = self.client.post(
            reverse("beedb:photoDelete", args=[pic.id]), {"next": url}
        )
        self.assertRedirects(resp, url)
        self.assertFalse(models.Picture.objects.filter(pk=pic.id).exists())

    def test_empty_state(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:colPhotos", args=[self.colony.id]))
        self.assertContains(resp, "No photos yet.")

    def test_other_user_denied(self):
        self._apPics(1)
        self.client.force_login(self.other)
        for name, ref in [("apPhotos", self.apiary.id), ("colPhotos", self.colony.id)]:
            with self.subTest(route=name):
                resp = self.client.get(reverse(f"beedb:{name}", args=[ref]))
                self.assertTemplateUsed(resp, NOT_AUTHORISED)

    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(reverse("beedb:apPhotos", args=[self.apiary.id]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)

    def test_admin_sees_photos_without_edit_or_delete(self):
        self._apPics(4)
        self.client.force_login(self.admin)
        resp = self.client.get(
            reverse("beedb:apPhotos", args=[self.apiary.id]) + f"?beek={self.owner.id}"
        )
        self.assertEqual(len(resp.context["pics"]), 4)
        self.assertNotContains(resp, "/beedb/picture/edit/")
        self.assertNotContains(resp, "/beedb/picture/delete/")
        # The back button keeps the admin on this beekeeper.
        self.assertContains(
            resp,
            reverse("beedb:apDetail", args=[self.apiary.id]) + f"?beek={self.owner.id}",
        )


class DetailGalleryReadOnlyTests(PhotoPagesBase):
    def test_admin_sees_galleries_without_edit_or_delete(self):
        self._apPics(1)
        self._colPics(1)
        self.client.force_login(self.admin)
        for name, ref in [("apDetail", self.apiary.id), ("colDetail", self.colony.id)]:
            with self.subTest(route=name):
                resp = self.client.get(
                    reverse(f"beedb:{name}", args=[ref]) + f"?beek={self.owner.id}"
                )
                self.assertContains(resp, 'class="gallery"')
                self.assertNotContains(resp, "/beedb/picture/edit/")
                self.assertNotContains(resp, "/beedb/picture/delete/")

    def test_owner_sees_edit_and_delete(self):
        pic = self._colPics(1)[0]
        self.client.force_login(self.owner)
        url = reverse("beedb:colDetail", args=[self.colony.id])
        resp = self.client.get(url)
        self.assertContains(
            resp, f"{reverse('beedb:photoEdit', args=[pic.id])}?next={url}"
        )


class PhotoAddTests(PhotoPagesBase):
    """Adding apiary- and colony-level photos (inspection: test_inspect_photo)."""

    def _routes(self):
        return [
            ("apPhotoAdd", self.apiary.id, "apDetail", self.apiary.id),
            ("colPhotoAdd", self.colony.id, "colDetail", self.colony.id),
        ]

    def test_anonymous_redirected_to_login(self):
        for name, ref, _, _ in self._routes():
            with self.subTest(route=name):
                resp = self.client.get(reverse(f"beedb:{name}", args=[ref]))
                self.assertEqual(resp.status_code, 302)
                self.assertIn("login", resp.url)

    def test_owner_gets_form(self):
        self.client.force_login(self.owner)
        for name, ref, _, _ in self._routes():
            with self.subTest(route=name):
                resp = self.client.get(reverse(f"beedb:{name}", args=[ref]))
                self.assertEqual(resp.status_code, 200)
                self.assertIn("form", resp.context)

    def test_apiary_upload_links_apiary_only(self):
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("beedb:apPhotoAdd", args=[self.apiary.id]),
            {"title": "Gate", "img": _png()},
        )
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[self.apiary.id]))
        pic = models.Picture.objects.get(title="Gate")
        self.assertEqual(pic.beek, self.owner)
        self.assertEqual(pic.apiary, self.apiary)
        self.assertIsNone(pic.colony)
        self.assertIsNone(pic.inspection)

    def test_colony_upload_links_colony_and_apiary(self):
        self.client.force_login(self.owner)
        resp = self.client.post(
            reverse("beedb:colPhotoAdd", args=[self.colony.id]),
            {"title": "Hive front", "img": _png()},
        )
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.colony.id]))
        pic = models.Picture.objects.get(title="Hive front")
        self.assertEqual(pic.beek, self.owner)
        self.assertEqual(pic.apiary, self.apiary)
        self.assertEqual(pic.colony, self.colony)
        self.assertIsNone(pic.inspection)

    def test_new_photo_shows_first_in_gallery(self):
        self._apPics(3)
        self.client.force_login(self.owner)
        self.client.post(
            reverse("beedb:apPhotoAdd", args=[self.apiary.id]),
            {"title": "Newest", "img": _png()},
        )
        resp = self.client.get(reverse("beedb:apDetail", args=[self.apiary.id]))
        self.assertEqual(
            [p.title for p in resp.context["apPics"]], ["Newest", "Ap0", "Ap1"]
        )
        self.assertContains(resp, "Show all photos (4)")

    def test_missing_file_rerenders_form(self):
        self.client.force_login(self.owner)
        for name, ref, _, _ in self._routes():
            with self.subTest(route=name):
                resp = self.client.post(
                    reverse(f"beedb:{name}", args=[ref]), {"title": "No file"}
                )
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(resp.context["form"].errors)
        self.assertFalse(models.Picture.objects.filter(title="No file").exists())

    def test_other_user_cannot_add(self):
        self.client.force_login(self.other)
        for name, ref, _, _ in self._routes():
            with self.subTest(route=name):
                resp = self.client.post(
                    reverse(f"beedb:{name}", args=[ref]),
                    {"title": "Intruder", "img": _png()},
                )
                self.assertTemplateUsed(resp, NOT_AUTHORISED)
        self.assertFalse(models.Picture.objects.filter(title="Intruder").exists())

    def test_admin_viewing_beek_cannot_add(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("beedb:apPhotoAdd", args=[self.apiary.id])
            + f"?beek={self.owner.id}",
            {"title": "Admin", "img": _png()},
        )
        self.assertTemplateUsed(resp, NOT_AUTHORISED)
        self.assertFalse(models.Picture.objects.filter(title="Admin").exists())
