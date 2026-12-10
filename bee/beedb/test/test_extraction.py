"""Card 337a (779): record honey extractions from an apiary or a colony,
view, change and delete them, and show this season's honey."""

import datetime
from decimal import Decimal

from django.contrib.auth.models import User  # type: ignore
from django.test import SimpleTestCase, TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import honey, models
from beedb.seasons import honeySeason

NOT_AUTHORISED = "beedb/not_authorised.html"


class HoneySeasonTests(SimpleTestCase):
    def test_south_season_starts_1_july(self):
        s = honeySeason(-36.8, datetime.date(2026, 1, 15))
        self.assertEqual(s["start"], datetime.date(2025, 7, 1))
        self.assertEqual(s["end"], datetime.date(2026, 7, 1))
        self.assertEqual(s["label"], "2025/26")
        self.assertEqual(
            honeySeason(-36.8, datetime.date(2026, 7, 1))["label"], "2026/27"
        )
        self.assertEqual(
            honeySeason(-36.8, datetime.date(2026, 6, 30))["label"], "2025/26"
        )

    def test_north_season_is_calendar_year(self):
        s = honeySeason(51.5, datetime.date(2026, 8, 1))
        self.assertEqual(s["start"], datetime.date(2026, 1, 1))
        self.assertEqual(s["end"], datetime.date(2027, 1, 1))
        self.assertEqual(s["label"], "2026")

    def test_latitude_0_counts_as_south(self):
        self.assertEqual(honeySeason(0, datetime.date(2026, 2, 1))["label"], "2025/26")

    def test_century_label(self):
        self.assertEqual(
            honeySeason(-40, datetime.date(2099, 12, 1))["label"], "2099/00"
        )


class ExtractionBase(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("ex_beek")
        cls.other = User.objects.create_user("ex_other")
        cls.admin = User.objects.create_user("ex_admin", is_staff=True)
        cls.apiary = models.Apiary.objects.create(
            apiaryID="ExHome", beek=cls.beek, latitude=-36.8
        )
        cls.kahu = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="Kahu", status="C"
        )
        cls.tui = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="Tui", status="C"
        )
        cls.dead = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="Gone", status="D"
        )

    def setUp(self):
        self.client.force_login(self.beek)
        self.today = timezone.localdate().isoformat()

    def _post(self, name, ref, data):
        return self.client.post(reverse(f"beedb:{name}", args=[ref]), data)

    def _mixed(self, kg="40", day=None, cols=None):
        ex = models.Extraction.objects.create(
            apiary=self.apiary, totalKg=Decimal(kg), dt=day or timezone.localdate()
        )
        for col in cols or [self.kahu, self.tui]:
            models.ExtractionColony.objects.create(extraction=ex, colony=col)
        return ex


class RecordFromApiaryTests(ExtractionBase):
    def test_form_lists_current_colonies_all_ticked(self):
        resp = self.client.get(reverse("beedb:exAdd", args=[self.apiary.id]))
        self.assertContains(resp, f'name="col_{self.kahu.id}"')
        self.assertContains(resp, f'name="col_{self.tui.id}"')
        self.assertNotContains(resp, f'name="col_{self.dead.id}"')
        self.assertTrue(resp.context["form"].fields[f"col_{self.kahu.id}"].initial)

    def test_mixed_honey(self):
        resp = self._post(
            "exAdd",
            self.apiary.id,
            {
                "dt": self.today,
                "honeyType": "Clover",
                "totalKg": "42.5",
                f"col_{self.kahu.id}": "on",
                f"kg_{self.kahu.id}": "9",  # ignored: honey was mixed
            },
        )
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[self.apiary.id]))
        ex = models.Extraction.objects.get(apiary=self.apiary)
        self.assertEqual(ex.totalKg, Decimal("42.5"))
        self.assertEqual(ex.honeyType, "Clover")
        self.assertTrue(ex.isMixed())
        self.assertEqual(ex.kg(), Decimal("42.5"))
        self.assertEqual(
            [(line.colony, line.kg) for line in ex.lines.all()], [(self.kahu, None)]
        )

    def test_each_colony_weighed(self):
        resp = self._post(
            "exAdd",
            self.apiary.id,
            {
                "dt": self.today,
                "perColony": "on",
                "totalKg": "99",  # ignored: each colony was weighed
                f"col_{self.kahu.id}": "on",
                f"kg_{self.kahu.id}": "12.5",
                f"col_{self.tui.id}": "on",
                f"kg_{self.tui.id}": "8",
            },
        )
        self.assertEqual(resp.status_code, 302)
        ex = models.Extraction.objects.get(apiary=self.apiary)
        self.assertIsNone(ex.totalKg)
        self.assertFalse(ex.isMixed())
        self.assertEqual(ex.kg(), Decimal("20.5"))
        self.assertEqual(
            {line.colony.colonyID: line.kg for line in ex.lines.all()},
            {"Kahu": Decimal("12.5"), "Tui": Decimal("8")},
        )

    def _assertRejected(self, data, field, message):
        resp = self._post("exAdd", self.apiary.id, {"dt": self.today, **data})
        self.assertEqual(resp.status_code, 200)
        self.assertIn(message, " ".join(resp.context["form"].errors.get(field, [])))
        self.assertFalse(models.Extraction.objects.exists())

    def test_needs_a_colony(self):
        self._assertRejected({"totalKg": "5"}, "__all__", "Tick at least one colony")

    def test_mixed_needs_a_total(self):
        self._assertRejected(
            {f"col_{self.kahu.id}": "on"}, "totalKg", "Enter the total honey"
        )

    def test_weighed_needs_every_ticked_colony(self):
        self._assertRejected(
            {
                "perColony": "on",
                f"col_{self.kahu.id}": "on",
                f"kg_{self.kahu.id}": "3",
                f"col_{self.tui.id}": "on",
            },
            f"kg_{self.tui.id}",
            "Enter the honey from this colony",
        )

    def test_kg_must_be_positive(self):
        self._assertRejected(
            {"totalKg": "0", f"col_{self.kahu.id}": "on"},
            "totalKg",
            "greater than or equal",
        )

    def test_apiary_without_current_colonies(self):
        empty = models.Apiary.objects.create(apiaryID="ExEmpty", beek=self.beek)
        resp = self.client.get(reverse("beedb:exAdd", args=[empty.id]))
        self.assertContains(resp, "no current colonies")
        self.assertNotContains(resp, 'id="ex_form"')

    def test_menu_item(self):
        resp = self.client.get(reverse("beedb:apDetail", args=[self.apiary.id]))
        self.assertContains(resp, reverse("beedb:exAdd", args=[self.apiary.id]))


class RecordFromColonyTests(ExtractionBase):
    def test_records_one_weighed_colony(self):
        resp = self._post(
            "colExAdd", self.kahu.id, {"dt": self.today, f"kg_{self.kahu.id}": "7.2"}
        )
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.kahu.id]))
        ex = models.Extraction.objects.get()
        self.assertEqual(ex.apiary, self.apiary)
        self.assertIsNone(ex.totalKg)
        self.assertEqual(
            [(line.colony, line.kg) for line in ex.lines.all()],
            [(self.kahu, Decimal("7.2"))],
        )

    def test_needs_kg(self):
        resp = self._post("colExAdd", self.kahu.id, {"dt": self.today})
        self.assertIn(f"kg_{self.kahu.id}", resp.context["form"].errors)
        self.assertFalse(models.Extraction.objects.exists())

    def test_form_asks_only_for_kg(self):
        resp = self.client.get(reverse("beedb:colExAdd", args=[self.kahu.id]))
        self.assertNotContains(resp, 'name="perColony"')
        self.assertNotContains(resp, 'name="totalKg"')
        self.assertContains(resp, f'name="kg_{self.kahu.id}"')

    def test_menu_item(self):
        resp = self.client.get(reverse("beedb:colDetail", args=[self.kahu.id]))
        self.assertContains(resp, reverse("beedb:colExAdd", args=[self.kahu.id]))


class ChangeAndDeleteTests(ExtractionBase):
    def test_change_mixed_to_weighed_and_drop_a_colony(self):
        ex = self._mixed()
        resp = self._post(
            "exMod",
            ex.id,
            {
                "dt": self.today,
                "perColony": "on",
                f"col_{self.kahu.id}": "on",
                f"kg_{self.kahu.id}": "30",
            },
        )
        self.assertRedirects(resp, reverse("beedb:exDetail", args=[ex.id]))
        ex.refresh_from_db()
        self.assertIsNone(ex.totalKg)
        self.assertEqual(
            [(line.colony, line.kg) for line in ex.lines.all()],
            [(self.kahu, Decimal("30"))],
        )

    def test_change_form_keeps_a_colony_that_has_since_died(self):
        ex = self._mixed(cols=[self.kahu, self.dead])
        form = self.client.get(reverse("beedb:exMod", args=[ex.id])).context["form"]
        self.assertTrue(form.fields[f"col_{self.dead.id}"].initial)
        self.assertFalse(form.fields[f"col_{self.tui.id}"].initial)
        self.assertFalse(form.fields["perColony"].initial)

    def test_delete_asks_first(self):
        ex = self._mixed()
        url = reverse("beedb:exDel", args=[ex.id])
        self.assertContains(self.client.get(url), "Confirm deletion")
        self.assertTrue(models.Extraction.objects.filter(pk=ex.id).exists())
        resp = self.client.post(url)
        self.assertRedirects(resp, reverse("beedb:apDetail", args=[self.apiary.id]))
        self.assertFalse(models.Extraction.objects.exists())
        self.assertFalse(models.ExtractionColony.objects.exists())

    def test_detail_page(self):
        ex = self._mixed()
        resp = self.client.get(reverse("beedb:exDetail", args=[ex.id]))
        self.assertContains(resp, "40.0 kg")
        self.assertContains(resp, "colonies mixed")
        self.assertContains(resp, reverse("beedb:exMod", args=[ex.id]))

    def test_admin_reads_without_change_buttons(self):
        ex = self._mixed()
        self.client.force_login(self.admin)
        resp = self.client.get(
            reverse("beedb:exDetail", args=[ex.id]) + f"?beek={self.beek.id}"
        )
        self.assertContains(resp, "40.0 kg")
        self.assertNotContains(resp, reverse("beedb:exMod", args=[ex.id]))

    def test_other_beekeeper_refused(self):
        ex = self._mixed()
        self.client.force_login(self.other)
        for name in ("exDetail", "exMod", "exDel"):
            with self.subTest(name):
                resp = self.client.get(reverse(f"beedb:{name}", args=[ex.id]))
                self.assertTemplateUsed(resp, NOT_AUTHORISED)


class ThisSeasonTests(ExtractionBase):
    def test_apiary_total_this_season_only(self):
        self._mixed("40")
        weighed = models.Extraction.objects.create(apiary=self.apiary)
        models.ExtractionColony.objects.create(
            extraction=weighed, colony=self.kahu, kg=Decimal("5")
        )
        lastSeason = honeySeason(self.apiary.latitude)["start"] - datetime.timedelta(
            days=1
        )
        self._mixed("100", day=lastSeason)
        season = honey.apiarySeason(self.apiary)
        self.assertEqual(season["kg"], Decimal("45"))
        self.assertEqual(len(season["extractions"]), 2)
        resp = self.client.get(reverse("beedb:apDetail", args=[self.apiary.id]))
        self.assertContains(resp, f"Honey this season ({season['label']})")
        self.assertContains(resp, "45.0 kg</strong> from 2 extractions")

    def test_apiary_with_none_yet(self):
        resp = self.client.get(reverse("beedb:apDetail", args=[self.apiary.id]))
        self.assertContains(resp, "No honey extracted yet this season")

    def test_colony_weighed_and_shared(self):
        self._mixed("40")
        weighed = models.Extraction.objects.create(apiary=self.apiary)
        models.ExtractionColony.objects.create(
            extraction=weighed, colony=self.kahu, kg=Decimal("6")
        )
        models.ExtractionColony.objects.create(
            extraction=weighed, colony=self.tui, kg=Decimal("9")
        )
        season = honey.colonySeason(self.kahu)
        self.assertEqual(season["kg"], Decimal("6"))
        self.assertEqual(season["weighed"], 1)
        self.assertEqual(len(season["shared"]), 1)
        resp = self.client.get(reverse("beedb:colDetail", args=[self.kahu.id]))
        self.assertContains(resp, 'id="col_honey"')
        self.assertContains(resp, "6.0 kg</strong> weighed from this colony")
        self.assertContains(resp, "Shared: 40.0 kg from ExHome, 2 colonies")

    def test_colony_without_extractions_has_no_section(self):
        resp = self.client.get(reverse("beedb:colDetail", args=[self.kahu.id]))
        self.assertNotContains(resp, 'id="col_honey"')
