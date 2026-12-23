"""Card 752: colony forms found while writing the colony guide."""

import datetime

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import forms, models


class ColonyDeadFormTests(TestCase):
    """The Colony dead page only offers Dead and Absconded."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("coldead_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="DeadAp", beek=cls.owner)

    def setUp(self):
        self.col = models.Colony.objects.create(apiary=self.apiary, colonyID="DeadCol")
        self.url = reverse("beedb:colDead", args=[self.col.id])
        self.client.force_login(self.owner)

    def test_only_dead_and_absconded_offered(self):
        resp = self.client.get(self.url)
        choices = list(resp.context["form"].fields["status"].choices)
        self.assertEqual(choices, [("D", "Dead"), ("A", "Absconded")])
        self.assertEqual(resp.context["form"]["status"].value(), "D")
        self.assertNotContains(resp, ">Current<")

    def test_other_statuses_rejected(self):
        for status in ("C", "S", "M"):
            with self.subTest(status):
                resp = self.client.post(self.url, {"status": status, "notes": ""})
                self.assertEqual(resp.status_code, 200)
                self.col.refresh_from_db()
                self.assertEqual(self.col.status, "C")

    def test_absconded_recorded(self):
        resp = self.client.post(self.url, {"status": "A", "notes": "Empty box"})
        self.assertRedirects(resp, reverse("beedb:colDetail", args=[self.col.id]))
        self.col.refresh_from_db()
        self.assertEqual(self.col.status, "A")
        audit = models.Audit.objects.get(colony=self.col, transaction_cd=8)
        self.assertIn("absconded", audit.detail)


class ColonyFormLabelTests(TestCase):
    """Readable labels instead of model field names."""

    def test_labels(self):
        edit = forms.ColonyModelForm()
        self.assertEqual(edit["colonyID"].label, "Colony name")
        self.assertEqual(edit["descr"].label, "Description")
        swarm = forms.SwarmForm()
        self.assertEqual(swarm["descr"].label, "Description")
        self.assertEqual(swarm["dt"].label, "Date caught")
        self.assertEqual(forms.PurchaseForm()["dt"].label, "Date")
        sell = forms.TransferForm()
        self.assertEqual(sell["dt"].label, "Date")
        self.assertEqual(sell["beek_name"].label, "New owner's name")


class ColonyStatusBadgeTests(TestCase):
    """A colony that is no longer current says so on its page."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("colbadge_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="BadgeAp", beek=cls.owner)

    def test_badge_only_when_not_current(self):
        self.client.force_login(self.owner)
        for status, label in (("D", "Dead"), ("A", "Absconded"), ("S", "Sold/given")):
            with self.subTest(status):
                col = models.Colony.objects.create(
                    apiary=self.apiary, colonyID=f"B{status}", status=status
                )
                resp = self.client.get(reverse("beedb:colDetail", args=[col.id]))
                self.assertContains(resp, f'text-bg-secondary">{label} ')
        col = models.Colony.objects.create(apiary=self.apiary, colonyID="BC")
        resp = self.client.get(reverse("beedb:colDetail", args=[col.id]))
        self.assertNotContains(resp, "text-bg-secondary")


class ColonySizeAndDatesTests(TestCase):
    """The size entered when adding or splitting is the colony's size, and
    selling or combining records when it happened."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("colsize_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="SizeAp", beek=cls.owner)

    def setUp(self):
        self.client.force_login(self.owner)

    def _add(self, addType, **extra):
        data = {"colonyName": f"Add{addType}", "descr": "", "size": 5, "notes": ""}
        data.update(extra)
        self.client.post(reverse("beedb:colAdd", args=[self.apiary.id, addType]), data)
        return models.Colony.objects.get(colonyID=f"Add{addType}")

    def test_size_saved_on_new_colony(self):
        swarm = self._add(1, location="Gate", dt="2026-12-01")
        bought = self._add(
            2,
            beekName="S",
            beekReg="1",
            beekEmail="s@example.com",
            beekPhone="1",
            beekAddress="x",
            dt="2026-12-01",
            cost=0,
        )
        initial = self._add(3)
        for col in (swarm, bought, initial):
            self.assertEqual(col.size, 5, col.colonyID)

    def test_split_saves_size(self):
        parent = models.Colony.objects.create(apiary=self.apiary, colonyID="Parent")
        self.client.post(
            reverse("beedb:colSplit", args=[parent.id]),
            {"colonyName": "Nuc", "descr": "", "size": 2, "notes": ""},
        )
        self.assertEqual(models.Colony.objects.get(colonyID="Nuc").size, 2)

    def test_size_must_be_one_of_the_colony_sizes(self):
        form = forms.ColonyAddForm(data={"colonyName": "X", "size": 6})
        self.assertFalse(form.is_valid())
        self.assertIn("size", form.errors)
        self.assertEqual(
            list(form.fields["size"].choices), list(models.Colony.SIZE_CHOICES)
        )

    def test_sell_and_combine_record_the_date(self):
        old = timezone.now() - datetime.timedelta(days=400)
        sold = models.Colony.objects.create(apiary=self.apiary, colonyID="Sold")
        main = models.Colony.objects.create(apiary=self.apiary, colonyID="Main")
        other = models.Colony.objects.create(apiary=self.apiary, colonyID="Other")
        models.Colony.objects.filter(pk__in=[sold.pk, other.pk]).update(
            status_dt=old, lastAction=old
        )
        self.client.post(
            reverse("beedb:colTransfer", args=[sold.id]),
            {"dt": "2026-12-01", "beek_name": "Buyer", "cost": 100},
        )
        self.client.post(reverse("beedb:colCombine2", args=[main.id, other.id]))
        for col in (sold, other):
            col.refresh_from_db()
            self.assertIn(col.status, ("S", "M"))
            self.assertGreater(
                col.status_dt, timezone.now() - datetime.timedelta(minutes=1)
            )
            self.assertGreater(
                col.lastAction, timezone.now() - datetime.timedelta(minutes=1)
            )


class NoInspectionOfOldColoniesTests(TestCase):
    """Only current colonies offer Inspect, and only they can be inspected."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("colinsp_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="InspAp", beek=cls.owner)

    def setUp(self):
        self.client.force_login(self.owner)

    def test_current_colony_has_inspect(self):
        col = models.Colony.objects.create(apiary=self.apiary, colonyID="Live")
        resp = self.client.get(reverse("beedb:colDetail", args=[col.id]))
        self.assertContains(resp, reverse("beedb:inspectAdd", args=[col.id]))

    def test_old_colonies_have_no_inspect(self):
        for status in ("D", "A", "S", "M"):
            with self.subTest(status):
                col = models.Colony.objects.create(
                    apiary=self.apiary, colonyID=f"Old{status}", status=status
                )
                detail = reverse("beedb:colDetail", args=[col.id])
                add = reverse("beedb:inspectAdd", args=[col.id])
                self.assertNotContains(self.client.get(detail), add)
                self.assertRedirects(self.client.get(add), detail)
                resp = self.client.post(add, {"dt": "2026-12-01", "numbers": 0})
                self.assertRedirects(resp, detail)
                self.assertFalse(models.Inspection.objects.filter(colony=col).exists())
