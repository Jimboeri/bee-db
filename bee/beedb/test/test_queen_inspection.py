"""Card 919 (Queens 7, part of card 18): queen cells and "marked queen seen"
on inspections. They are on the pages only when queen tracking is on, and
an edit with tracking off keeps what they hold."""

from django.contrib.auth.models import User  # type: ignore
from django.test import RequestFactory, TestCase  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore

from beedb import forms, models
from beedb.serializers import inspectionData


class QueenInspectionTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.beek = User.objects.create_user("queen_insp")
        cls.ap = models.Apiary.objects.create(apiaryID="QiAp", beek=cls.beek)
        cls.col = models.Colony.objects.create(
            apiary=cls.ap, colonyID="QiCol", status="C", size=3
        )
        cls.ins = models.Inspection.objects.create(
            colony=cls.col, size=3, queenCells=2, markedQueenSeen=True
        )

    def setUp(self):
        self.client.force_login(self.beek)

    def _track(self, on):
        self.beek.profile.trackQueens = on  # type: ignore
        self.beek.profile.save()  # type: ignore

    def _postData(self, **extra):
        """A valid inspection POST for this colony's size."""
        form = forms.InspectionForm(inColony=self.col)
        data = {
            "dt": timezone.now().strftime("%Y-%m-%d"),
            "numbers": form.fields["numbers"].choices[0][0],
            "weight": form.fields["weight"].choices[0][0],
            "eggs": 1,
            "varroa": 1,
            "disease": 1,
            "temper": 1,
            "broodFrames": 4,
        }
        data.update(extra)
        return data

    # --- the model -------------------------------------------------------

    def test_defaults(self):
        ins = models.Inspection.objects.create(colony=self.col)
        self.assertEqual(ins.queenCells, 0)
        self.assertEqual(ins.get_queenCells_display(), "Not recorded")
        self.assertIs(ins.markedQueenSeen, False)

    # --- the form --------------------------------------------------------

    def test_form_leaves_queen_fields_out_by_default(self):
        form = forms.InspectionForm(inColony=self.col)
        self.assertNotIn("queenCells", form.fields)
        self.assertNotIn("markedQueenSeen", form.fields)

    def test_form_has_queen_fields_when_tracking(self):
        form = forms.InspectionForm(inColony=self.col, trackQueens=True)
        self.assertIn("queenCells", form.fields)
        self.assertIn("markedQueenSeen", form.fields)

    # --- tracking off ----------------------------------------------------

    def test_add_page_hides_fields_when_off(self):
        self._track(False)
        resp = self.client.get(reverse("beedb:inspectAdd", args=[self.col.id]))
        self.assertNotContains(resp, 'name="queenCells"')
        self.assertNotContains(resp, 'name="markedQueenSeen"')
        self.assertNotContains(resp, "Marked queen seen")

    def test_detail_and_summary_hide_fields_when_off(self):
        self._track(False)
        for name in ("inspectDetail", "inspectSummary"):
            resp = self.client.get(reverse(f"beedb:{name}", args=[self.ins.id]))
            self.assertEqual(resp.status_code, 200)
            self.assertNotContains(resp, "Marked queen seen")
            self.assertNotContains(resp, "Queen cells")

    def test_edit_when_off_keeps_queen_values(self):
        self._track(False)
        resp = self.client.post(
            reverse("beedb:inspectMod", args=[self.ins.id]),
            self._postData(queenCells=4),
        )
        self.assertEqual(resp.status_code, 302)
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.broodFrames, 4)  # the edit was saved
        self.assertEqual(self.ins.queenCells, 2)  # but not the queen fields
        self.assertTrue(self.ins.markedQueenSeen)

    def test_add_when_off_ignores_queen_values(self):
        self._track(False)
        self.client.post(
            reverse("beedb:inspectAdd", args=[self.col.id]),
            self._postData(queenCells=3, markedQueenSeen="on"),
        )
        ins = models.Inspection.objects.filter(colony=self.col).latest("id")
        self.assertEqual(ins.queenCells, 0)
        self.assertFalse(ins.markedQueenSeen)

    # --- tracking on -----------------------------------------------------

    def test_add_page_shows_fields_when_on(self):
        self._track(True)
        resp = self.client.get(reverse("beedb:inspectAdd", args=[self.col.id]))
        self.assertContains(resp, 'name="queenCells"')
        self.assertContains(resp, 'name="markedQueenSeen"')
        self.assertContains(resp, "Supersedure cells")

    def test_add_saves_fields_when_on(self):
        self._track(True)
        resp = self.client.post(
            reverse("beedb:inspectAdd", args=[self.col.id]),
            self._postData(queenCells=3, markedQueenSeen="on"),
        )
        self.assertEqual(resp.status_code, 302)
        ins = models.Inspection.objects.filter(colony=self.col).latest("id")
        self.assertEqual(ins.queenCells, 3)
        self.assertTrue(ins.markedQueenSeen)

    def test_edit_saves_fields_when_on(self):
        self._track(True)
        self.client.post(
            reverse("beedb:inspectMod", args=[self.ins.id]),
            self._postData(queenCells=1),  # markedQueenSeen unticked
        )
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.queenCells, 1)
        self.assertFalse(self.ins.markedQueenSeen)

    def test_bad_queen_cells_value_is_refused(self):
        self._track(True)
        resp = self.client.post(
            reverse("beedb:inspectMod", args=[self.ins.id]),
            self._postData(queenCells=9),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("queenCells", resp.context["form"].errors)
        self.ins.refresh_from_db()
        self.assertEqual(self.ins.queenCells, 2)

    def test_detail_and_summary_show_fields_when_on(self):
        self._track(True)
        for name in ("inspectDetail", "inspectSummary"):
            resp = self.client.get(reverse(f"beedb:{name}", args=[self.ins.id]))
            self.assertContains(resp, "Marked queen seen")
            self.assertContains(resp, "Swarm cells")

    # --- the API ---------------------------------------------------------

    def test_api_inspection_data(self):
        data = inspectionData(RequestFactory().get("/"), self.ins)
        self.assertEqual(data["queenCells"], 2)
        self.assertEqual(data["queenCellsText"], "Swarm cells")
        self.assertTrue(data["markedQueenSeen"])
