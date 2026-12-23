"""Card 588: every private page requires a logged-in user.

The anonymous tests walk *every* route in the beedb namespace, so a page
added later is covered automatically: it must either require login or be
added to PUBLIC_ROUTES on purpose.
"""

import io
import shutil
import tempfile

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import get_resolver, reverse  # type: ignore
from PIL import Image  # type: ignore

from beedb import models

TEMP_MEDIA = tempfile.mkdtemp()

# Pages anyone may open: signing in/up and resetting a password.
PUBLIC_ROUTES = {
    "login",
    "logout",
    "signup",
    "activate",
    "confirmEmail",  # card 778: opened from an email, often signed out; the signed token is the proof
    "password_reset",
    "password_reset_done",
    "password_reset_confirm",
    "password_reset_complete",
}

# Staff-only pages: a normal user is refused with 403 (see test_staff_views).
STAFF_ROUTES = {"adminMenu", "admBeekeepers", "adminfbMod"}

# Pages that change data only on POST; a GET redirects (no change).
POST_ONLY_ROUTES = {"colCombine2", "apReinstate"}

# Old addresses kept so links still work: they redirect to the new page.
REDIRECT_ROUTES = {"inspectPrefMod", "commsPrefMod"}

# GET-only API endpoints answer other methods with 405 instead of redirecting.
API_PREFIX = "api-"

# Extra query strings a page needs to show its normal content.
QUERY = {"api-treatementType-byName": "?name=AuthStrips"}


def _beedbRoutes():
    """(name, parameter names) for every route in the beedb namespace."""
    for p in get_resolver().url_patterns:
        if getattr(p, "namespace", None) == "beedb":
            for q in p.url_patterns:
                yield q.name, list(q.pattern.converters)


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile("auth.png", buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class AuthCoverageTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("auth_cov_owner", password="pw")
        cls.apiary = models.Apiary.objects.create(apiaryID="AuthAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="AuthCol", status="C"
        )
        cls.colony2 = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="AuthCol2", status="C"
        )
        cls.ins = models.Inspection.objects.create(colony=cls.colony)
        cls.diary = models.Diary.objects.create(
            beek=cls.owner, colony=cls.colony, subject="Check"
        )
        cls.treatType = models.TreatmentType.objects.create(
            name="AuthStrips",
            manufacturer="M",
            description="D",
            instructions="I",
        )
        cls.treatment = models.Treatment.objects.create(
            treatmentType=cls.treatType, colony=cls.colony
        )
        cls.extraction = models.Extraction.objects.create(apiary=cls.apiary, totalKg=10)
        models.ExtractionColony.objects.create(
            extraction=cls.extraction, colony=cls.colony
        )
        cls.feedback = models.Feedback.objects.create(
            beek=cls.owner, subject="Hi", detail="D"
        )
        pic = models.Picture(title="P", beek=cls.owner, apiary=cls.apiary)
        pic.img = _png()  # type: ignore
        pic.save()
        cls.pic = pic
        # Queen pages need queen tracking on to show their normal content.
        cls.owner.profile.trackQueens = True  # type: ignore
        cls.owner.profile.save()  # type: ignore
        cls.queen = models.Queen.objects.create(beek=cls.owner, ref="AuthQ", year=2025)
        # Real ids, so a view that forgets the login check would find data.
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
            "treatType_ref": cls.treatType.id,
            "duration": 2,
            "uidb64": "x",
            "token": "x",
        }

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _url(self, name, params):
        return reverse(f"beedb:{name}", kwargs={k: self.params[k] for k in params})

    def _assertSentToLogin(self, resp, allowed=(302, 403)):
        self.assertIn(resp.status_code, allowed)
        if resp.status_code == 302:
            self.assertTrue(resp.url.startswith(reverse("beedb:login").rstrip("/")))

    def test_public_routes_exist(self):
        names = {name for name, _ in _beedbRoutes()}
        self.assertEqual(PUBLIC_ROUTES - names, set())

    def test_anonymous_get_is_sent_to_login_everywhere_private(self):
        for name, params in _beedbRoutes():
            if name in PUBLIC_ROUTES:
                continue
            # The card 141 API answers 401 (JSON) instead of redirecting.
            allowed = (302, 401, 403) if name.startswith(API_PREFIX) else (302, 403)
            with self.subTest(route=name):
                resp = self.client.get(self._url(name, params))
                self._assertSentToLogin(resp, allowed)

    def test_anonymous_post_is_sent_to_login_everywhere_private(self):
        for name, params in _beedbRoutes():
            if name in PUBLIC_ROUTES:
                continue
            allowed = (
                (302, 401, 403, 405) if name.startswith(API_PREFIX) else (302, 403)
            )
            with self.subTest(route=name):
                resp = self.client.post(self._url(name, params), {})
                self._assertSentToLogin(resp, allowed)
        # Nothing was changed or deleted by the anonymous posts.
        self.diary.refresh_from_db()
        self.assertFalse(self.diary.completed)
        self.colony.refresh_from_db()
        self.assertEqual(self.colony.status, "C")
        self.assertTrue(models.Picture.objects.filter(id=self.pic.id).exists())
        self.assertTrue(models.Inspection.objects.filter(id=self.ins.id).exists())

    def test_owner_can_open_their_pages(self):
        self.client.force_login(self.owner)
        skip = PUBLIC_ROUTES | STAFF_ROUTES
        for name, params in _beedbRoutes():
            if name in skip:
                continue
            with self.subTest(route=name):
                url = self._url(name, params) + QUERY.get(name, "")
                resp = self.client.get(url)
                redirects = POST_ONLY_ROUTES | REDIRECT_ROUTES
                expected = 302 if name in redirects else 200
                self.assertEqual(resp.status_code, expected)

    def test_normal_user_turned_away_from_staff_pages(self):
        self.client.force_login(self.owner)
        routes = dict(_beedbRoutes())
        for name in STAFF_ROUTES:
            with self.subTest(route=name):
                resp = self.client.get(self._url(name, routes[name]))
                self.assertEqual(resp.status_code, 403)

    def test_api_by_name_without_name_is_bad_request_not_login(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse("beedb:api-treatementType-byName"))
        self.assertEqual(resp.status_code, 400)
        self.assertIn("name", resp.json()["detail"])
