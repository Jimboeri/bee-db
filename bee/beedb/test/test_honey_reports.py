"""Cards 337b (780) and 337c (781): honey in the apiary and colony reports,
and the honey report over the last 5 seasons."""

import datetime
import json
from decimal import Decimal

from django.contrib.auth.models import User  # type: ignore
from django.test import SimpleTestCase, TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import honey, models
from beedb.seasons import honeySeason, honeySeasonFor, recentHoneySeasons

NOT_AUTHORISED = "beedb/not_authorised.html"


class SeasonHelperTests(SimpleTestCase):
    def test_season_for_year(self):
        self.assertEqual(honeySeasonFor(-37, 2024)["label"], "2024/25")
        self.assertEqual(honeySeasonFor(-37, 2024)["start"], datetime.date(2024, 7, 1))
        self.assertEqual(honeySeasonFor(51, 2024)["start"], datetime.date(2024, 1, 1))
        self.assertEqual(honeySeasonFor(-37, 2024)["last"], datetime.date(2025, 6, 30))
        self.assertEqual(honeySeasonFor(51, 2024)["last"], datetime.date(2024, 12, 31))

    def test_recent_seasons_oldest_first(self):
        labels = [
            s["label"] for s in recentHoneySeasons(-37, 3, datetime.date(2026, 12, 10))
        ]
        self.assertEqual(labels, ["2024/25", "2025/26", "2026/27"])

    def test_type_totals_ignore_case_and_spaces(self):
        totals = honey.typeTotals(
            [("Manuka", Decimal("5")), (" manuka ", Decimal("2")), ("", Decimal("9"))]
        )
        self.assertEqual(
            totals, [("Not given", Decimal("9")), ("Manuka", Decimal("7"))]
        )


class HoneyReportBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("hr_beek")
        cls.other = User.objects.create_user("hr_other")
        cls.admin = User.objects.create_user("hr_admin", is_staff=True)
        cls.home = models.Apiary.objects.create(
            apiaryID="HrHome", beek=cls.beek, latitude=-36.8
        )
        cls.hill = models.Apiary.objects.create(
            apiaryID="HrHill", beek=cls.beek, latitude=-37
        )
        cls.kahu = models.Colony.objects.create(
            apiary=cls.home, colonyID="HrKahu", status="C"
        )
        cls.tui = models.Colony.objects.create(
            apiary=cls.home, colonyID="HrTui", status="C"
        )
        cls.kowhai = models.Colony.objects.create(
            apiary=cls.hill, colonyID="HrKowhai", status="C"
        )
        cls.season = honeySeason(-36.8)

    def setUp(self):
        self.client.force_login(self.beek)

    def _ex(self, ap, day, honeyType="", totalKg=None, colonies=()):
        ex = models.Extraction.objects.create(
            apiary=ap, dt=day, honeyType=honeyType, totalKg=totalKg
        )
        for col, kg in colonies:
            models.ExtractionColony.objects.create(extraction=ex, colony=col, kg=kg)
        return ex

    def _daysAgo(self, days):
        return timezone.localdate() - datetime.timedelta(days=days)


class ApiaryReportHoneyTests(HoneyReportBase):
    def test_honey_in_period_at_top(self):
        self._ex(
            self.home,
            self._daysAgo(10),
            "Clover",
            40,
            [(self.kahu, None), (self.tui, None)],
        )
        self._ex(
            self.home, self._daysAgo(20), "Manuka", None, [(self.kahu, Decimal("6"))]
        )
        self._ex(self.home, self._daysAgo(60), "Old", 99, [(self.kahu, None)])
        resp = self.client.get(
            reverse("beedb:apReport", args=[self.home.id, 1])
        )  # 30 days
        info = resp.context["honey"]
        self.assertEqual(info["kg"], Decimal("46"))
        self.assertEqual(len(info["extractions"]), 2)
        self.assertContains(resp, 'id="report_honey"')
        self.assertContains(resp, "46.0 kg</strong> from 2 extractions")
        self.assertContains(resp, "honey-by-type")
        self.assertContains(resp, "HrKahu (6.0)")
        self.assertNotContains(resp, "Old")

    def test_no_honey(self):
        resp = self.client.get(reverse("beedb:apReport", args=[self.home.id, 3]))
        self.assertContains(resp, "No honey extracted in this period")


class ColonyReportHoneyTests(HoneyReportBase):
    def test_summary_and_events(self):
        mixed = self._ex(
            self.home,
            self._daysAgo(10),
            "Clover",
            40,
            [(self.kahu, None), (self.tui, None)],
        )
        weighed = self._ex(
            self.home, self._daysAgo(5), "", None, [(self.kahu, Decimal("6.5"))]
        )
        resp = self.client.get(reverse("beedb:colReport", args=[self.kahu.id, 3]))
        self.assertEqual(resp.context["honey"]["kg"], Decimal("6.5"))
        self.assertContains(
            resp, "6.5 kg</strong> weighed from this colony in 1 extraction"
        )
        self.assertContains(resp, "Also part of 1 mixed extraction")
        honeyEvents = [e for e in resp.context["events"] if e["type"] == "H"]
        self.assertEqual([e["obj"] for e in honeyEvents], [weighed, mixed])
        self.assertContains(resp, "Shared: 40.0 kg from HrHome, 2 colonies")
        self.assertContains(resp, reverse("beedb:exDetail", args=[weighed.id]))

    def test_events_sort_with_other_events(self):
        self._ex(self.home, self._daysAgo(10), "", None, [(self.kahu, Decimal("3"))])
        ins = models.Inspection.objects.create(colony=self.kahu)
        ins.dt = timezone.now() - datetime.timedelta(days=20)
        ins.save()
        resp = self.client.get(reverse("beedb:colReport", args=[self.kahu.id, 3]))
        self.assertEqual([e["type"] for e in resp.context["events"]], ["H", "I"])

    def test_no_honey(self):
        resp = self.client.get(reverse("beedb:colReport", args=[self.kahu.id, 3]))
        self.assertContains(resp, "No honey extracted in this period")


class HoneyReportTests(HoneyReportBase):
    def test_tables_and_totals(self):
        lastSeason = self.season["start"] - datetime.timedelta(days=30)
        self._ex(self.home, self.season["start"], "Clover", 40, [(self.kahu, None)])
        self._ex(
            self.hill,
            self.season["start"],
            "manuka",
            None,
            [(self.kowhai, Decimal("12"))],
        )
        self._ex(self.home, lastSeason, "Manuka", 30, [(self.kahu, None)])
        # Six seasons back: outside the report.
        self._ex(
            self.home,
            self.season["start"].replace(year=self.season["year"] - 6),
            "",
            500,
            [(self.kahu, None)],
        )

        report = honey.honeyReport(self.beek)
        self.assertEqual(len(report["seasons"]), 5)
        self.assertEqual(report["seasons"][-1]["label"], self.season["label"])
        self.assertEqual(
            [s["kg"] for s in report["seasons"]][-2:], [Decimal("30"), Decimal("52")]
        )
        self.assertEqual(report["kg"], Decimal("82"))
        rows = {
            r["apiary"].apiaryID: [c["kg"] for c in r["cells"]]
            for r in report["apiaries"]
        }
        self.assertEqual(rows["HrHome"][-2:], [Decimal("30"), Decimal("40")])
        self.assertEqual(rows["HrHill"][-1], Decimal("12"))
        types = [(r["label"], r["kg"]) for r in report["types"]]
        self.assertEqual(types, [("Manuka", Decimal("42")), ("Clover", Decimal("40"))])

        resp = self.client.get(reverse("beedb:honeyReport"))
        self.assertContains(resp, 'id="honey_canvas"')
        self.assertContains(resp, "beedb/honeyChart.js")
        self.assertContains(
            resp,
            reverse("beedb:honeyApSeason", args=[self.home.id, self.season["year"]]),
        )
        start = resp.content.decode().index('id="honey-data"')
        script = resp.content.decode()[start:]
        bars = json.loads(script[script.index(">") + 1 : script.index("</script>")])
        self.assertEqual(len(bars), 5)
        self.assertEqual(bars[-1], {"label": self.season["label"], "kg": 52.0})

    def test_no_honey(self):
        resp = self.client.get(reverse("beedb:honeyReport"))
        self.assertContains(resp, "No honey extracted in the last 5 seasons")
        self.assertNotContains(resp, "chart.umd.min.js")

    def test_only_own_apiaries(self):
        otherAp = models.Apiary.objects.create(apiaryID="HrNotMine", beek=self.other)
        otherCol = models.Colony.objects.create(
            apiary=otherAp, colonyID="HrX", status="C"
        )
        self._ex(otherAp, self.season["start"], "", 10, [(otherCol, None)])
        resp = self.client.get(reverse("beedb:honeyReport"))
        self.assertNotContains(resp, "HrNotMine")

    def test_reports_menu_link(self):
        resp = self.client.get(reverse("beedb:reports"))
        self.assertContains(resp, reverse("beedb:honeyReport"))

    def test_admin_views_beekeeper(self):
        self._ex(self.home, self.season["start"], "", 10, [(self.kahu, None)])
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("beedb:honeyReport") + f"?beek={self.beek.id}")
        self.assertContains(resp, "HrHome")
        self.assertContains(resp, f"?beek={self.beek.id}")


class ApiarySeasonListTests(HoneyReportBase):
    def test_lists_that_seasons_extractions(self):
        inSeason = self._ex(
            self.home, self.season["start"], "Clover", 40, [(self.kahu, None)]
        )
        self._ex(
            self.home,
            self.season["start"] - datetime.timedelta(days=1),
            "",
            5,
            [(self.kahu, None)],
        )
        resp = self.client.get(
            reverse("beedb:honeyApSeason", args=[self.home.id, self.season["year"]])
        )
        self.assertEqual(resp.context["season"]["extractions"], [inSeason])
        self.assertContains(resp, "40.0 kg</strong> from 1 extraction")
        self.assertContains(
            resp,
            f'<h1 class="bd-page-title">Honey {self.season["label"]}</h1>',
            html=True,
        )
        self.assertContains(resp, '<p class="bd-page-subtitle">HrHome &middot;')

    def test_other_beekeeper_refused(self):
        self.client.force_login(self.other)
        resp = self.client.get(
            reverse("beedb:honeyApSeason", args=[self.home.id, 2025])
        )
        self.assertTemplateUsed(resp, NOT_AUTHORISED)

    def test_silly_year_is_404(self):
        resp = self.client.get(
            reverse("beedb:honeyApSeason", args=[self.home.id, 99999])
        )
        self.assertEqual(resp.status_code, 404)
