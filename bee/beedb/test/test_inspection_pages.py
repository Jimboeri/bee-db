"""Card 753: the inspection edit and detail pages, tidied for the user guide.

The edit form shares its rows with the add form (inspectFields.html), so it
has the same plain labels; the detail page shows brood frames and Yes/No.
"""

from django.contrib.auth.models import User  # type: ignore
from django.test import TestCase  # type: ignore
from django.urls import reverse  # type: ignore

from beedb import models


class InspectionPageTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("ins_page_owner")
        cls.apiary = models.Apiary.objects.create(apiaryID="PageAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(apiary=cls.apiary, colonyID="PageCol")
        cls.ins = models.Inspection.objects.create(
            colony=cls.colony, broodFrames=7, queen_seen=True
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_edit_and_add_forms_use_the_same_labels(self):
        edit = self.client.get(reverse("beedb:inspectMod", args=[self.ins.id]))
        add = self.client.get(reverse("beedb:inspectAdd", args=[self.colony.id]))
        for resp in (edit, add):
            for label in ("Date:", "Bee numbers:", "Eggs & larvae:", "Brood frames:"):
                self.assertContains(resp, label)
            self.assertNotContains(resp, "BroodFrames")
            self.assertNotContains(resp, "Dt:")
        self.assertContains(edit, 'value="Save changes"')
        self.assertContains(add, 'value="Save inspection"')

    def test_detail_shows_brood_frames_and_yes(self):
        resp = self.client.get(reverse("beedb:inspectDetail", args=[self.ins.id]))
        self.assertContains(resp, "<td>Brood frames : </td><td>7</td>", html=False)
        self.assertContains(resp, "<td>Queen seen : </td><td>Yes</td>", html=False)
        self.assertNotContains(resp, "True")
