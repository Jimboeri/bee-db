"""Card 745: one beekeeper cannot see or change another beekeeper's data.

Like test_auth_coverage, the tests walk *every* route in the beedb
namespace that takes an object id, so a page added later is covered
automatically.
"""

import io
import shutil
import tempfile

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from PIL import Image  # type: ignore

from beedb import models
from beedb.test.test_auth_coverage import PUBLIC_ROUTES, _beedbRoutes

TEMP_MEDIA = tempfile.mkdtemp()

NOT_AUTHORISED = "beedb/not_authorised.html"

# URL parameters that point at one beekeeper's data.
OBJECT_PARAMS = {
    "ap_ref",
    "col_ref",
    "col1_ref",
    "col2_ref",
    "ins_ref",
    "pic_ref",
    "diary_ref",
    "treat_ref",
    "fb_ref",
    "ex_ref",
    "queen_ref",
}

# Feedback is shared with staff, so the staff/superuser checks leave it out.
FEEDBACK_ROUTES = {"userfbView", "adminfbMod"}

# Pages staff and superusers may open read-only for another beekeeper (?beek=).
ADMIN_READ_ROUTES = {
    "apDetail",
    "apPhotos",
    "colDetail",
    "colPhotos",
    "inspectDetail",
    "inspectSummary",
    "diaryDetail",
    "treatDetail",
    "exDetail",
    "honeyApSeason",
    "colReport",
    "apReport",
}

# Pages without an id that list the logged-in user's own data.
LIST_ROUTES = [
    "index",
    "colReportChoose",
    "apReportChoose",
    "honeyReport",
    "purchSales",
    "fbIndex",
]

# Every table a stray request could change.
WATCHED_MODELS = [
    models.Apiary,
    models.Colony,
    models.Inspection,
    models.Diary,
    models.Treatment,
    models.Feedback,
    models.Picture,
    models.Audit,
    models.Transfer,
    models.Extraction,
    models.ExtractionColony,
    models.Queen,
]


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile("xuser.png", buf.getvalue(), content_type="image/png")


def _idRoutes():
    """(name, parameter names) for every private route that takes an object id."""
    for name, params in _beedbRoutes():
        if name in PUBLIC_ROUTES or name.startswith("api-"):
            continue
        if OBJECT_PARAMS & set(params):
            yield name, params


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CrossUserTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("xuser_owner", password="pw")
        cls.intruder = User.objects.create_user("xuser_intruder", password="pw")
        cls.superuser = User.objects.create_superuser("xuser_super", password="pw")
        cls.staff = User.objects.create_user("xuser_staffer", is_staff=True)

        cls.apiary = models.Apiary.objects.create(
            apiaryID="XuOwnerApiary", beek=cls.owner
        )
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="XuOwnerCol", status="C"
        )
        cls.colony2 = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="XuOwnerCol2", status="C"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)
        cls.diary = models.Diary.objects.create(
            beek=cls.owner, apiary=cls.apiary, colony=cls.colony, subject="XuDiary"
        )
        treatType = models.TreatmentType.objects.create(
            name="XuStrips", manufacturer="M", description="D", instructions="I"
        )
        cls.treatment = models.Treatment.objects.create(
            treatmentType=treatType, colony=cls.colony
        )
        cls.feedback = models.Feedback.objects.create(
            beek=cls.owner, subject="XuOwnerFeedback", detail="D"
        )
        pic = models.Picture(title="XuPic", beek=cls.owner, apiary=cls.apiary)
        pic.img = _png()  # type: ignore
        pic.save()
        cls.pic = pic
        cls.extraction = models.Extraction.objects.create(apiary=cls.apiary, totalKg=40)
        models.ExtractionColony.objects.create(
            extraction=cls.extraction, colony=cls.colony
        )

        cls.queen = models.Queen.objects.create(
            beek=cls.owner, ref="XuOwnerQueen", year=2025
        )

        # The intruder has data of their own, e.g. an apiary to move into.
        cls.intruderAp = models.Apiary.objects.create(
            apiaryID="XuIntruderApiary", beek=cls.intruder
        )
        cls.intruderCol = models.Colony.objects.create(
            apiary=cls.intruderAp, colonyID="XuIntruderCol", status="C"
        )

        cls.params = {
            "ap_ref": cls.apiary.id,
            "col_ref": cls.colony.id,
            "col1_ref": cls.colony.id,
            "col2_ref": cls.colony2.id,
            "col_add_type": 0,
            "ins_ref": cls.ins.id,
            "pic_ref": cls.pic.id,
            "diary_ref": cls.diary.id,
            "treat_ref": cls.treatment.id,
            "fb_ref": cls.feedback.id,
            "ex_ref": cls.extraction.id,
            "queen_ref": cls.queen.id,
            "year": 2025,
            "duration": 2,
        }

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    # --- helpers -------------------------------------------------------

    def _url(self, name, params, **override):
        values = {**self.params, **override}
        return reverse(f"beedb:{name}", kwargs={k: values[k] for k in params})

    def _snapshot(self):
        return {
            m.__name__: list(m.objects.order_by("pk").values()) for m in WATCHED_MODELS
        }

    def _assertRefused(self, resp, name):
        self.assertTemplateUsed(resp, NOT_AUTHORISED)

    # --- another normal user ---------------------------------------------

    def test_route_list_is_not_empty(self):
        self.assertGreater(len(list(_idRoutes())), 30)

    def test_other_user_get_is_refused_everywhere(self):
        self.client.force_login(self.intruder)
        before = self._snapshot()
        for name, params in _idRoutes():
            with self.subTest(route=name):
                self._assertRefused(self.client.get(self._url(name, params)), name)
        self.assertEqual(self._snapshot(), before)

    def test_other_user_post_is_refused_and_nothing_changes(self):
        self.client.force_login(self.intruder)
        before = self._snapshot()
        for name, params in _idRoutes():
            with self.subTest(route=name):
                resp = self.client.post(self._url(name, params), {})
                self._assertRefused(resp, name)
        self.assertEqual(self._snapshot(), before)

    def test_other_user_with_valid_data_changes_nothing(self):
        """Forms that would pass validation still don't reach the owner's data."""
        self.client.force_login(self.intruder)
        before = self._snapshot()
        posts = {
            "colMod": {"colonyID": "Hacked", "descr": "x", "size": "N"},
            "diaryMod": {"subject": "Hacked", "dueDt": "2030-01-01 10:00"},
            "colDiaryAdd": {"subject": "Hacked", "dueDt": "2030-01-01 10:00"},
            "apDiaryAdd": {"subject": "Hacked", "dueDt": "2030-01-01 10:00"},
            "userfbView": {"subject": "Hacked"},
            "exAdd": {
                "dt": "2026-01-10",
                "totalKg": "5",
                f"col_{self.colony.id}": "on",
            },
            "colExAdd": {"dt": "2026-01-10", f"kg_{self.colony.id}": "5"},
            "exMod": {
                "dt": "2026-01-10",
                "totalKg": "1",
                f"col_{self.colony.id}": "on",
            },
        }
        posts["colQueen"] = {
            "ref": "Hacked",
            "year": 2025,
            "arrival": "L",
            "introducedDt": "2026-01-10",
        }
        posts["queenMod"] = {
            "ref": "Hacked",
            "year": 2025,
            "source": "U",
            "status": "D",
        }
        routes = dict(_idRoutes())
        for name, data in posts.items():
            with self.subTest(route=name):
                resp = self.client.post(self._url(name, routes[name]), data)
                self._assertRefused(resp, name)
        # Moving or combining the owner's colonies from the intruder's side.
        resp = self.client.post(
            self._url(
                "colMoveSelect", routes["colMoveSelect"], ap_ref=self.intruderAp.id
            )
        )
        self._assertRefused(resp, "colMoveSelect")
        resp = self.client.post(
            self._url(
                "colCombine2", routes["colCombine2"], col2_ref=self.intruderCol.id
            )
        )
        self._assertRefused(resp, "colCombine2")
        self.assertEqual(self._snapshot(), before)

    def test_owner_cannot_move_colony_into_another_users_apiary(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:colMoveSelect", args=[self.colony.id, self.intruderAp.id])
        self.assertTemplateUsed(self.client.post(url), NOT_AUTHORISED)
        self.colony.refresh_from_db()
        self.assertEqual(self.colony.apiary, self.apiary)

    def test_owner_cannot_combine_with_another_users_colony(self):
        self.client.force_login(self.owner)
        for name in ("colCombine1", "colCombine2"):
            with self.subTest(route=name):
                url = reverse(
                    f"beedb:{name}", args=[self.colony.id, self.intruderCol.id]
                )
                self.assertTemplateUsed(self.client.post(url), NOT_AUTHORISED)
        self.intruderCol.refresh_from_db()
        self.assertEqual(self.intruderCol.status, "C")

    def test_combine_happens_only_on_post(self):
        self.client.force_login(self.owner)
        url = reverse("beedb:colCombine2", args=[self.colony.id, self.colony2.id])
        resp = self.client.get(url)
        self.assertRedirects(
            resp, reverse("beedb:colCombine1", args=[self.colony.id, self.colony2.id])
        )
        self.colony2.refresh_from_db()
        self.assertEqual(self.colony2.status, "C")

        resp = self.client.post(url)
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.colony.id]))
        self.colony2.refresh_from_db()
        self.assertEqual(self.colony2.status, "M")

    def test_reminder_without_colony_or_apiary_is_owner_only(self):
        diary = models.Diary.objects.create(beek=self.owner, subject="Loose")
        self.client.force_login(self.intruder)
        for name in ("diaryDetail", "diaryMod", "colDiaryComplete"):
            with self.subTest(route=name):
                url = reverse(f"beedb:{name}", args=[diary.id])
                self.assertTemplateUsed(self.client.get(url), NOT_AUTHORISED)

    def test_list_pages_show_only_own_data(self):
        self.client.force_login(self.intruder)
        for name in LIST_ROUTES:
            with self.subTest(route=name):
                resp = self.client.get(reverse(f"beedb:{name}"))
                self.assertEqual(resp.status_code, 200)
                self.assertNotContains(resp, "XuOwnerApiary")
                self.assertNotContains(resp, "XuOwnerFeedback")
        resp = self.client.get(reverse("beedb:index"))
        self.assertContains(resp, "XuIntruderApiary")

    def test_staff_see_any_feedback(self):
        staff = User.objects.create_user("xuser_staff", is_staff=True)
        self.client.force_login(staff)
        resp = self.client.get(reverse("beedb:userfbView", args=[self.feedback.id]))
        self.assertContains(resp, "XuOwnerFeedback")

    # --- staff / superuser read-only view (?beek=) -----------------------

    def _adminRoutes(self):
        for name, params in _idRoutes():
            if name not in FEEDBACK_ROUTES:
                yield name, params

    def _admins(self):
        return {"superuser": self.superuser, "staff": self.staff}

    def test_admin_can_view_with_beek_param(self):
        query = f"?beek={self.owner.id}"
        for who, admin in self._admins().items():
            self.client.force_login(admin)
            for name, params in self._adminRoutes():
                if name not in ADMIN_READ_ROUTES:
                    continue
                with self.subTest(admin=who, route=name):
                    resp = self.client.get(self._url(name, params) + query)
                    self.assertEqual(resp.status_code, 200)
                    self.assertTemplateNotUsed(resp, NOT_AUTHORISED)

    def test_admin_without_beek_param_is_refused(self):
        routes = dict(_idRoutes())
        for who, admin in self._admins().items():
            self.client.force_login(admin)
            for name in ADMIN_READ_ROUTES:
                with self.subTest(admin=who, route=name):
                    resp = self.client.get(self._url(name, routes[name]))
                    self.assertTemplateUsed(resp, NOT_AUTHORISED)

    def test_admin_cannot_change_with_beek_param(self):
        query = f"?beek={self.owner.id}"
        before = self._snapshot()
        for who, admin in self._admins().items():
            self.client.force_login(admin)
            for name, params in self._adminRoutes():
                if name in ADMIN_READ_ROUTES:
                    continue
                with self.subTest(admin=who, route=name):
                    url = self._url(name, params) + query
                    self.assertTemplateUsed(self.client.get(url), NOT_AUTHORISED)
                    self.assertTemplateUsed(self.client.post(url, {}), NOT_AUTHORISED)
        self.assertEqual(self._snapshot(), before)

    def test_normal_user_beek_param_is_ignored(self):
        self.client.force_login(self.intruder)
        url = reverse("beedb:apDetail", args=[self.apiary.id])
        resp = self.client.get(f"{url}?beek={self.owner.id}")
        self.assertTemplateUsed(resp, NOT_AUTHORISED)
        resp = self.client.get(reverse("beedb:index") + f"?beek={self.owner.id}")
        self.assertNotContains(resp, "XuOwnerApiary")
