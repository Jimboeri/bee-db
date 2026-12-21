"""Card 141: the API.

The treatment type lookups (used by the treatment forms), and the read-only
API for a beekeeper's own apiaries and colonies, with its API keys.
"""

import datetime
from decimal import Decimal
import io
import shutil
import tempfile

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore
from PIL import Image  # type: ignore
from rest_framework.authtoken.models import Token  # type: ignore

from beedb import models
from beedb.seasons import honeySeason

TEMP_MEDIA = tempfile.mkdtemp()


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (2, 2)).save(buf, format="PNG")
    return SimpleUploadedFile("p.png", buf.getvalue(), content_type="image/png")


class TreatmentTypeApiTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("api_tt")
        cls.tt = models.TreatmentType.objects.create(
            name="ApiStrips",
            manufacturer="Acme",
            organic=True,
            requireRemoval=True,
            daysInHive=42,
            description="Strips",
            instructions="Hang them",
        )

    def setUp(self):
        self.client.force_login(self.beek)

    def test_list_includes_type_with_short_fields(self):
        resp = self.client.get(reverse("beedb:api-treatementType-list"))
        self.assertEqual(resp.status_code, 200)
        mine = [t for t in resp.json() if t["id"] == self.tt.id]
        self.assertEqual(
            mine,
            [
                {
                    "id": self.tt.id,
                    "name": "ApiStrips",
                    "organic": True,
                    "description": "Strips",
                }
            ],
        )

    def test_view_returns_full_detail(self):
        resp = self.client.get(
            reverse("beedb:api-treatementType-view", args=[self.tt.id])
        )
        self.assertEqual(resp.status_code, 200)
        (data,) = resp.json()
        self.assertEqual(data["manufacturer"], "Acme")
        self.assertEqual(data["daysInHive"], 42)
        self.assertTrue(data["requireRemoval"])
        self.assertEqual(data["instructions"], "Hang them")

    def test_view_missing_is_bad_request(self):
        resp = self.client.get(reverse("beedb:api-treatementType-view", args=[999999]))
        self.assertEqual(resp.status_code, 400)

    def test_by_name(self):
        url = reverse("beedb:api-treatementType-byName")
        resp = self.client.get(url + "?name=ApiStrips")
        self.assertEqual([t["id"] for t in resp.json()], [self.tt.id])
        self.assertEqual(self.client.get(url + "?name=Nope").json(), [])

    def test_signed_out_sent_to_login(self):
        self.client.logout()
        resp = self.client.get(reverse("beedb:api-treatementType-list"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class BeekeeperApiBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user(
            "api_beek", first_name="Pat", email="pat@example.com"
        )
        cls.other = User.objects.create_user("api_other")
        cls.token = Token.objects.create(user=cls.beek)
        cls.apiary = models.Apiary.objects.create(
            apiaryID="ApiHome",
            beek=cls.beek,
            latitude=-36.8,
            longitude=174.7,
            hazards="Bull in paddock",
        )
        cls.retired = models.Apiary.objects.create(
            apiaryID="ApiOld", beek=cls.beek, status="R"
        )
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ApiKahu", status="C", size=4
        )
        cls.dead = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ApiGone", status="D"
        )
        cls.otherAp = models.Apiary.objects.create(apiaryID="NotMine", beek=cls.other)
        cls.otherCol = models.Colony.objects.create(
            apiary=cls.otherAp, colonyID="NotMineCol", status="C"
        )

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def _get(self, name, *args, query="", token=True):
        headers = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"} if token else {}
        return self.client.get(reverse(f"beedb:{name}", args=args) + query, **headers)


class ApiAuthTests(BeekeeperApiBase):
    def test_token_works(self):
        resp = self._get("api-summary")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["username"], "api_beek")

    def test_browser_session_works(self):
        self.client.force_login(self.beek)
        self.assertEqual(self._get("api-summary", token=False).status_code, 200)

    def test_no_or_bad_key_is_401(self):
        self.assertEqual(self._get("api-apiary-list", token=False).status_code, 401)
        resp = self.client.get(
            reverse("beedb:api-apiary-list"), HTTP_AUTHORIZATION="Token nope"
        )
        self.assertEqual(resp.status_code, 401)

    def test_read_only(self):
        headers = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        for name, args in [
            ("api-apiary-list", []),
            ("api-apiary-detail", [self.apiary.id]),
            ("api-colony-detail", [self.colony.id]),
        ]:
            url = reverse(f"beedb:{name}", args=args)
            for method in ("post", "put", "patch", "delete"):
                with self.subTest(route=name, method=method):
                    resp = getattr(self.client, method)(url, {}, **headers)
                    self.assertEqual(resp.status_code, 405)
        self.assertTrue(models.Apiary.objects.filter(pk=self.apiary.pk).exists())

    def test_other_beekeepers_data_is_404(self):
        self.assertEqual(
            self._get("api-apiary-detail", self.otherAp.id).status_code, 404
        )
        self.assertEqual(
            self._get("api-colony-detail", self.otherCol.id).status_code, 404
        )

    def test_lists_only_own_data(self):
        aps = [a["name"] for a in self._get("api-apiary-list").json()]
        self.assertEqual(aps, ["ApiHome", "ApiOld"])  # current first
        cols = [c["name"] for c in self._get("api-colony-list").json()]
        self.assertEqual(cols, ["ApiKahu"])


class ApiContentTests(BeekeeperApiBase):
    def test_summary(self):
        data = self._get("api-summary").json()
        self.assertEqual(data["firstName"], "Pat")
        self.assertEqual(data["email"], "pat@example.com")
        self.assertEqual(data["currentApiaryCount"], 1)
        self.assertEqual(data["currentColonyCount"], 1)
        self.assertIn(data["season"], ["spring", "summer", "autumn", "winter"])
        self.assertTrue(data["apiariesUrl"].startswith("http://testserver/beedb/api/"))

    def test_apiary_list_item(self):
        ap = self._get("api-apiary-list").json()[0]
        self.assertEqual(ap["statusText"], "Current")
        self.assertEqual(ap["hazards"], "Bull in paddock")
        self.assertAlmostEqual(ap["latitude"], -36.8)
        self.assertEqual(ap["currentColonyCount"], 1)
        self.assertEqual([c["name"] for c in ap["colonies"]], ["ApiKahu"])
        self.assertEqual(ap["url"], f"http://testserver/beedb/apiary/{self.apiary.id}/")
        self.assertEqual(
            ap["apiUrl"], f"http://testserver/beedb/api/apiaries/{self.apiary.id}/"
        )
        self.assertNotIn("pastColonies", ap)

    def test_apiary_detail_has_past_colonies_reminders_and_photos(self):
        models.Diary.objects.create(
            beek=self.beek,
            apiary=self.apiary,
            subject="Mow",
            dueDt=timezone.now() - datetime.timedelta(days=1),
        )
        pic = models.Picture(title="Gate", beek=self.beek, apiary=self.apiary)
        pic.img = _png()  # type: ignore
        pic.save()
        data = self._get("api-apiary-detail", self.apiary.id).json()
        self.assertEqual([c["name"] for c in data["pastColonies"]], ["ApiGone"])
        self.assertEqual(data["pastColonies"][0]["statusText"], "Dead")
        self.assertFalse(data["pastColonies"][0]["inspectionOverdue"])
        (rem,) = data["reminders"]
        self.assertEqual(rem["subject"], "Mow")
        self.assertTrue(rem["overdue"])
        self.assertIsNone(rem["colonyId"])
        (photo,) = data["photos"]
        self.assertEqual(photo["title"], "Gate")
        self.assertTrue(photo["imageUrl"].startswith("http://testserver/"))

    def test_colony_without_inspections_is_overdue(self):
        (col,) = self._get("api-colony-list").json()
        self.assertIsNone(col["lastInspectionDate"])
        self.assertIsNone(col["healthScore"])
        self.assertTrue(col["inspectionOverdue"])
        self.assertEqual(col["sizeText"], models.Colony.SIZE_CHOICES[3][1])

    def test_colony_detail(self):
        old = models.Inspection.objects.create(
            colony=self.colony, dt=timezone.now() - datetime.timedelta(days=400)
        )
        ins = models.Inspection.objects.create(
            colony=self.colony,
            dt=timezone.now() - datetime.timedelta(days=2),
            eggs=1,
            varroa=2,
            notes="Good",
            queen_seen=True,
        )
        tt = models.TreatmentType.objects.create(
            name="ApiDetailStrips", manufacturer="x", description="x", instructions="x"
        )
        models.Treatment.objects.create(
            treatmentType=tt,
            colony=self.colony,
            removeDt=timezone.now() - datetime.timedelta(days=1),
        )
        models.Diary.objects.create(
            beek=self.beek, apiary=self.apiary, colony=self.colony, subject="Super"
        )
        data = self._get("api-colony-detail", self.colony.id).json()
        self.assertFalse(data["inspectionOverdue"])
        self.assertEqual(data["daysSinceInspection"], 2)
        last = data["lastInspection"]
        self.assertEqual(last["id"], ins.id)
        self.assertEqual(last["eggsText"], "Lots of eggs & larvae, good brood pattern")
        self.assertEqual(last["varroaText"], "1 - 2 varroa / 300 bees")
        self.assertTrue(last["queenSeen"])
        self.assertIsNotNone(last["healthScore"])
        self.assertEqual(data["healthScore"], last["healthScore"])
        self.assertEqual([i["id"] for i in data["inspectionsLastYear"]], [ins.id])
        self.assertNotIn(old.id, [i["id"] for i in data["inspectionsLastYear"]])
        (tr,) = data["treatmentsInPlace"]
        self.assertEqual(tr["treatmentType"], "ApiDetailStrips")
        self.assertTrue(tr["removalOverdue"])
        self.assertEqual([r["subject"] for r in data["reminders"]], ["Super"])
        self.assertEqual(data["apiaryName"], "ApiHome")

    def test_inspection_with_nothing_scored_has_no_health_score(self):
        models.Inspection.objects.create(colony=self.colony)
        data = self._get("api-colony-detail", self.colony.id).json()
        self.assertIsNone(data["lastInspection"]["healthScore"])

    def test_colony_list_status_all(self):
        cols = self._get("api-colony-list", query="?status=all").json()
        self.assertEqual(sorted(c["name"] for c in cols), ["ApiGone", "ApiKahu"])


class ApiHoneyTests(BeekeeperApiBase):
    """Card 782: honey extractions in the API."""

    def setUp(self):
        self.season = honeySeason(self.apiary.latitude)
        self.mixed = models.Extraction.objects.create(
            apiary=self.apiary,
            dt=self.season["start"],
            honeyType="Clover",
            totalKg=Decimal("40"),
            notes="Spun 3 supers",
        )
        models.ExtractionColony.objects.create(
            extraction=self.mixed, colony=self.colony
        )
        models.ExtractionColony.objects.create(extraction=self.mixed, colony=self.dead)
        self.weighed = models.Extraction.objects.create(
            apiary=self.apiary, dt=self.season["start"] + datetime.timedelta(days=3)
        )
        models.ExtractionColony.objects.create(
            extraction=self.weighed, colony=self.colony, kg=Decimal("6.5")
        )
        self.old = models.Extraction.objects.create(
            apiary=self.apiary,
            dt=self.season["start"] - datetime.timedelta(days=1),
            totalKg=Decimal("10"),
        )
        models.ExtractionColony.objects.create(extraction=self.old, colony=self.colony)
        self.otherEx = models.Extraction.objects.create(apiary=self.otherAp, totalKg=5)

    def test_list_newest_first_own_only(self):
        ids = [e["id"] for e in self._get("api-extraction-list").json()]
        self.assertEqual(ids, [self.weighed.id, self.mixed.id, self.old.id])

    def test_extraction_fields(self):
        data = self._get("api-extraction-detail", self.mixed.id).json()
        self.assertEqual(data["date"], self.season["start"].isoformat())
        self.assertEqual(data["season"], self.season["label"])
        self.assertEqual(data["apiaryName"], "ApiHome")
        self.assertEqual(data["honeyType"], "Clover")
        self.assertEqual(data["kg"], 40.0)
        self.assertTrue(data["mixed"])
        self.assertEqual(data["totalKg"], 40.0)
        self.assertEqual(
            [(c["colonyName"], c["kg"]) for c in data["colonies"]],
            [("ApiGone", None), ("ApiKahu", None)],
        )
        self.assertEqual(
            data["url"], f"http://testserver/beedb/extraction/{self.mixed.id}/"
        )
        weighed = self._get("api-extraction-detail", self.weighed.id).json()
        self.assertFalse(weighed["mixed"])
        self.assertIsNone(weighed["totalKg"])
        self.assertEqual(weighed["kg"], 6.5)
        self.assertEqual(weighed["colonies"][0]["kg"], 6.5)

    def test_filters(self):
        def ids(query):
            return [
                e["id"] for e in self._get("api-extraction-list", query=query).json()
            ]

        self.assertEqual(
            ids(f"?season={self.season['year']}"), [self.weighed.id, self.mixed.id]
        )
        self.assertEqual(ids(f"?season={self.season['year'] - 1}"), [self.old.id])
        self.assertEqual(ids(f"?colony={self.dead.id}"), [self.mixed.id])
        self.assertEqual(ids(f"?apiary={self.retired.id}"), [])
        self.assertEqual(ids(f"?apiary={self.otherAp.id}"), [])
        for query in ("?season=abc", "?apiary=x", "?season=12"):
            with self.subTest(query):
                resp = self._get("api-extraction-list", query=query)
                self.assertEqual(resp.status_code, 400)

    def test_other_beekeepers_extraction_is_404(self):
        resp = self._get("api-extraction-detail", self.otherEx.id)
        self.assertEqual(resp.status_code, 404)

    def test_honey_this_season_on_summary_apiary_and_colony(self):
        summary = self._get("api-summary").json()
        self.assertEqual(summary["honeyThisSeason"]["season"], self.season["label"])
        self.assertEqual(summary["honeyThisSeason"]["kg"], 46.5)
        self.assertTrue(summary["extractionsUrl"].endswith("/beedb/api/extractions/"))

        ap = self._get("api-apiary-detail", self.apiary.id).json()["honeyThisSeason"]
        self.assertEqual(ap["kg"], 46.5)
        self.assertEqual(ap["extractionCount"], 2)
        self.assertEqual(ap["seasonStart"], self.season["start"].isoformat())
        self.assertEqual(ap["seasonEnd"], self.season["last"].isoformat())

        col = self._get("api-colony-detail", self.colony.id).json()["honeyThisSeason"]
        self.assertEqual(col["weighedKg"], 6.5)
        self.assertEqual(col["weighedExtractionCount"], 1)
        self.assertEqual(col["sharedExtractionCount"], 1)
        self.assertEqual(len(col["extractions"]), 2)
        self.assertNotIn("honeyThisSeason", self._get("api-colony-list").json()[0])

    def test_honey_report(self):
        data = self._get("api-honey").json()
        self.assertEqual(len(data["seasons"]), 5)
        self.assertEqual(data["seasons"][-1]["season"], self.season["label"])
        self.assertEqual(data["seasons"][-1]["kg"], 46.5)
        self.assertEqual(data["seasons"][-2]["kg"], 10.0)
        self.assertEqual(data["kg"], 56.5)
        (row,) = data["apiaries"]
        self.assertEqual(row["apiaryName"], "ApiHome")
        self.assertEqual(row["kgBySeason"][self.season["label"]], 46.5)
        types = {t["honeyType"]: t["kg"] for t in data["honeyTypes"]}
        self.assertEqual(types, {"Clover": 40.0, "Not given": 16.5})

    def test_honey_report_seasons_parameter(self):
        data = self._get("api-honey", query="?seasons=2").json()
        self.assertEqual(len(data["seasons"]), 2)
        for query in ("?seasons=0", "?seasons=21", "?seasons=x"):
            with self.subTest(query):
                self.assertEqual(self._get("api-honey", query=query).status_code, 400)

    def test_read_only(self):
        headers = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        for url in (
            reverse("beedb:api-extraction-list"),
            reverse("beedb:api-extraction-detail", args=[self.mixed.id]),
            reverse("beedb:api-honey"),
        ):
            with self.subTest(url):
                self.assertEqual(self.client.post(url, {}, **headers).status_code, 405)
                self.assertEqual(self.client.delete(url, **headers).status_code, 405)


class ApiQueenTests(BeekeeperApiBase):
    """Card 923 (Queens 11): queens in the API, returned whatever the
    beekeeper's queen tracking setting."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from beedb.queens import introduceQueen

        year = timezone.localdate().year
        cls.mum = models.Queen.objects.create(
            beek=cls.beek, ref="Mum", year=year - 3, status="R", markColour="red"
        )
        cls.queen = models.Queen.objects.create(
            beek=cls.beek,
            ref="Kuini",
            year=year - 2,
            markColour="yellow",
            source="B",
            mother=cls.mum,
            clipped=True,
        )
        introduceQueen(
            cls.beek,
            cls.colony,
            cls.queen,
            "L",
            timezone.now() - datetime.timedelta(days=30),
        )
        cls.spare = models.Queen.objects.create(
            beek=cls.beek, ref="Spare", year=year, status="C"
        )
        cls.othersQueen = models.Queen.objects.create(
            beek=cls.other, ref="NotMineQ", year=year
        )

    def test_list_current_queens(self):
        data = self._get("api-queen-list").json()
        self.assertEqual([q["name"] for q in data], ["Spare", "Kuini"])  # newest first
        kuini = data[1]
        self.assertEqual(kuini["status"], "L")
        self.assertEqual(kuini["statusText"], "Laying")
        self.assertEqual(kuini["colonyId"], self.colony.id)
        self.assertEqual(kuini["colonyName"], "ApiKahu")
        self.assertTrue(kuini["markColourText"].startswith("Yellow"))
        self.assertEqual(kuini["sourceText"], dict(models.Queen.SOURCE_CHOICES)["B"])
        self.assertEqual(kuini["ageYears"], 2)
        self.assertTrue(kuini["replacementDue"])  # default replace age is 2
        self.assertTrue(kuini["clipped"])
        self.assertEqual(kuini["motherName"], "Mum")
        self.assertIsNotNone(kuini["introduced"])
        self.assertTrue(kuini["apiUrl"].endswith(f"/beedb/api/queens/{self.queen.id}/"))
        self.assertIsNone(data[0]["colonyId"])  # Spare is caged, not in a colony

    def test_list_all_includes_past_queens(self):
        names = [
            q["name"] for q in self._get("api-queen-list", query="?status=all").json()
        ]
        self.assertEqual(names, ["Spare", "Kuini", "Mum"])
        mum = self._get("api-queen-list", query="?status=all").json()[2]
        self.assertFalse(mum["current"])
        self.assertFalse(mum["replacementDue"])  # not current

    def test_queen_detail(self):
        data = self._get("api-queen-detail", self.queen.id).json()
        (col,) = data["colonies"]
        self.assertEqual(col["colonyName"], "ApiKahu")
        self.assertIsNone(col["to"])
        self.assertEqual(col["inspectionCount"], 0)
        self.assertIsNone(col["averageHealthScore"])
        mum = self._get("api-queen-detail", self.mum.id).json()
        self.assertEqual([d["name"] for d in mum["daughters"]], ["Kuini"])

    def test_other_beekeepers_queen_is_404_and_not_listed(self):
        self.assertEqual(
            self._get("api-queen-detail", self.othersQueen.id).status_code, 404
        )
        names = [
            q["name"] for q in self._get("api-queen-list", query="?status=all").json()
        ]
        self.assertNotIn("NotMineQ", names)

    def test_colony_has_current_queen(self):
        col = self._get("api-colony-detail", self.colony.id).json()
        self.assertEqual(col["queen"]["name"], "Kuini")
        self.assertEqual(col["queen"]["status"], "L")
        self.assertTrue(col["queenRight"])
        (listed,) = self._get("api-colony-list").json()
        self.assertEqual(listed["queen"]["id"], self.queen.id)
        dead = self._get("api-colony-detail", self.dead.id).json()
        self.assertIsNone(dead["queen"])

    def test_summary(self):
        data = self._get("api-summary").json()
        self.assertFalse(data["trackQueens"])
        self.assertEqual(data["queenReplaceYears"], 2)
        self.assertEqual(data["currentQueenCount"], 2)
        self.assertTrue(data["queensUrl"].endswith("/beedb/api/queens/"))

    def test_returned_whatever_the_tracking_setting(self):
        for on in (False, True):
            self.beek.profile.trackQueens = on  # type: ignore
            self.beek.profile.save()  # type: ignore
            with self.subTest(trackQueens=on):
                self.assertEqual(len(self._get("api-queen-list").json()), 2)
                col = self._get("api-colony-detail", self.colony.id).json()
                self.assertEqual(col["queen"]["name"], "Kuini")
                self.assertIs(self._get("api-summary").json()["trackQueens"], on)

    def test_inspection_queen_fields(self):
        models.Inspection.objects.create(
            colony=self.colony, queenCells=3, markedQueenSeen=True
        )
        last = self._get("api-colony-detail", self.colony.id).json()["lastInspection"]
        self.assertEqual(last["queenCells"], 3)
        self.assertEqual(last["queenCellsText"], "Supersedure cells")
        self.assertTrue(last["markedQueenSeen"])

    def test_read_only_and_needs_a_key(self):
        headers = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        for url in (
            reverse("beedb:api-queen-list"),
            reverse("beedb:api-queen-detail", args=[self.queen.id]),
        ):
            with self.subTest(url):
                self.assertEqual(self.client.post(url, {}, **headers).status_code, 405)
                self.assertEqual(self.client.get(url).status_code, 401)


class ApiAccessPageTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("api_page")

    def setUp(self):
        self.client.force_login(self.beek)
        self.url = reverse("beedb:apiAccess")

    def test_no_key_yet(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, "Make an API key")
        self.assertIsNone(resp.context["token"])

    def test_make_replace_and_remove_key(self):
        resp = self.client.post(self.url, {"action": "create"}, follow=True)
        first = Token.objects.get(user=self.beek).key
        self.assertContains(resp, first)
        self.assertContains(resp, "New API key made.")

        self.client.post(self.url, {"action": "create"})
        second = Token.objects.get(user=self.beek).key
        self.assertNotEqual(first, second)
        resp = self.client.get(
            reverse("beedb:api-summary"), HTTP_AUTHORIZATION=f"Token {first}"
        )
        self.assertEqual(resp.status_code, 401)

        resp = self.client.post(self.url, {"action": "remove"}, follow=True)
        self.assertContains(resp, "API key removed.")
        self.assertFalse(Token.objects.filter(user=self.beek).exists())

    def test_menu_link(self):
        resp = self.client.get(reverse("beedb:profileDetail"))
        self.assertContains(resp, self.url)

    def test_signed_out_sent_to_login(self):
        self.client.logout()
        resp = self.client.post(self.url, {"action": "create"})
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)
        self.assertFalse(Token.objects.exists())
