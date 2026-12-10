"""Card 505: colony health on the colony page, the inspection pages and the
colony report (score per inspection and a chart over time)."""

import datetime
import json

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import models


class ColonyHealthBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("health_beek")
        cls.admin = User.objects.create_user("health_admin", is_staff=True)
        cls.apiary = models.Apiary.objects.create(apiaryID="HealthAp", beek=cls.beek)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="HealthCol", status="C"
        )

    def setUp(self):
        self.client.force_login(self.beek)

    def _inspect(self, daysAgo, **scores):
        ins = models.Inspection.objects.create(colony=self.colony, **scores)
        # dt is set when the row is made; move it back afterwards.
        ins.dt = timezone.now() - datetime.timedelta(days=daysAgo)
        ins.save()
        return ins


GOOD = {"numbers": 1, "eggs": 1, "varroa": 1, "weight": 1, "disease": 1, "temper": 1}
POOR = {"numbers": 5, "eggs": 5, "varroa": 5, "weight": 5, "disease": 3, "temper": 3}


class ScoredHealthTests(ColonyHealthBase):
    def test_nothing_scored_is_none(self):
        ins = self._inspect(1)
        self.assertEqual(ins.healthScore(), 0)
        self.assertIsNone(ins.scoredHealth())

    def test_whole_number_of_health_score(self):
        ins = self._inspect(1, numbers=2, varroa=3)
        self.assertEqual(ins.scoredHealth(), round(ins.healthScore()))
        self.assertIsInstance(ins.scoredHealth(), int)

    def test_best_scores_are_100(self):
        self.assertEqual(self._inspect(1, **GOOD).scoredHealth(), 100)


class ColonyPageTests(ColonyHealthBase):
    def test_last_inspection_health_and_per_inspection_scores(self):
        older = self._inspect(20, **POOR)
        self._inspect(2, **GOOD)
        resp = self.client.get(reverse("beedb:colDetail", args=[self.colony.id]))
        self.assertContains(resp, 'id="col_health"')
        self.assertContains(resp, "Health at last inspection")
        self.assertContains(resp, "100%")
        self.assertContains(resp, f"{older.scoredHealth()}%")
        self.assertContains(resp, reverse("beedb:colReport", args=[self.colony.id, 3]))

    def test_last_inspection_not_scored(self):
        self._inspect(2)
        resp = self.client.get(reverse("beedb:colDetail", args=[self.colony.id]))
        self.assertContains(resp, "Not scored")

    def test_no_inspections_no_health_row(self):
        resp = self.client.get(reverse("beedb:colDetail", args=[self.colony.id]))
        self.assertNotContains(resp, 'id="col_health"')


class InspectionPageTests(ColonyHealthBase):
    def test_unscored_inspection_not_shown_as_0(self):
        ins = self._inspect(1)
        for name in ("beedb:inspectDetail", "beedb:inspectSummary"):
            resp = self.client.get(reverse(name, args=[ins.id]))
            self.assertContains(resp, "Not scored", msg_prefix=name)

    def test_scored_inspection(self):
        ins = self._inspect(1, **GOOD)
        resp = self.client.get(reverse("beedb:inspectDetail", args=[ins.id]))
        self.assertContains(resp, "100%")


class ColonyReportTests(ColonyHealthBase):
    def _report(self, duration=3, user=None):
        url = reverse("beedb:colReport", args=[self.colony.id, duration])
        if user:
            url += f"?beek={user.id}"
        return self.client.get(url)

    def test_chart_points_oldest_first_and_unscored_left_out(self):
        first = self._inspect(60, **POOR)
        self._inspect(30)  # nothing scored
        self._inspect(5, **GOOD)
        resp = self._report()
        points = resp.context["healthPoints"]
        self.assertEqual([p["score"] for p in points], [first.scoredHealth(), 100])
        self.assertLess(points[0]["t"], points[1]["t"])
        self.assertContains(resp, 'id="health_canvas"')
        self.assertContains(resp, "chart.umd.min.js")
        self.assertContains(resp, "beedb/healthChart.js")
        self.assertContains(resp, "Health: 100%")
        # The chart data is on the page as JSON.
        start = resp.content.decode().index('id="health-data"')
        script = resp.content.decode()[start:]
        data = json.loads(script[script.index(">") + 1 : script.index("</script>")])
        self.assertEqual(data, points)

    def test_period_limits_points(self):
        self._inspect(60, **POOR)
        self._inspect(5, **GOOD)
        resp = self._report(duration=1)  # last 30 days
        self.assertEqual([p["score"] for p in resp.context["healthPoints"]], [100])
        self.assertContains(resp, "Only one scored inspection")
        self.assertNotContains(resp, 'id="health_canvas"')
        self.assertNotContains(resp, "chart.umd.min.js")

    def test_no_scored_inspections(self):
        self._inspect(5)
        resp = self._report()
        self.assertContains(resp, "No scored inspections in this period")

    def test_admin_sees_chart_for_beekeeper(self):
        self._inspect(60, **POOR)
        self._inspect(5, **GOOD)
        self.client.force_login(self.admin)
        resp = self._report(user=self.beek)
        self.assertEqual(len(resp.context["healthPoints"]), 2)

    def test_other_beekeeper_not_authorised(self):
        self.client.force_login(User.objects.create_user("health_nosy"))
        resp = self._report()
        self.assertTemplateUsed(resp, "beedb/not_authorised.html")
