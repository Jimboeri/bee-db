"""Card 958: the apiary and colony reports share one layout: a title with the
subject and period under it, h4 sections, small tables, Bootstrap rows for
the timeline and a "Back to reports" button at the end."""

import datetime
import io
import shutil
import tempfile

from django.contrib.auth.models import User  # type: ignore
from django.core.files.uploadedfile import SimpleUploadedFile  # type: ignore
from django.db import connection  # type: ignore
from django.test import TestCase, override_settings  # type: ignore
from django.test.utils import CaptureQueriesContext  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils import timezone  # type: ignore
from PIL import Image  # type: ignore

from beedb import models, views


class ReportPeriodTests(TestCase):
    def test_each_time_frame(self):
        now = timezone.now()
        for duration, span, label in (
            (1, datetime.timedelta(days=30), "Last 1 month, since "),
            (2, datetime.timedelta(weeks=27), "Last 6 months, since "),
            (3, datetime.timedelta(weeks=52), "Last 1 year, since "),
            (4, datetime.timedelta(weeks=260), "Last 5 years, since "),
        ):
            startDt, period = views.reportPeriod(duration)
            self.assertAlmostEqual(
                startDt, now - span, delta=datetime.timedelta(minutes=1)
            )
            since = timezone.localtime(startDt).strftime("%-d %b %Y")
            self.assertEqual(period, label + since)

    def test_all_information(self):
        startDt, period = views.reportPeriod(5)
        self.assertEqual(period, "All records")
        self.assertLess(startDt, timezone.now() - datetime.timedelta(weeks=999))


class ReportLayoutTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("rl_owner")
        cls.ap = models.Apiary.objects.create(apiaryID="RlApiary", beek=cls.owner)
        cls.col = models.Colony.objects.create(
            apiary=cls.ap, colonyID="RlColony", status="C"
        )
        models.Inspection.objects.create(
            colony=cls.col, notes="RlNotes", varroa=1, numbers=2
        )
        models.Colony.objects.create(
            apiary=cls.ap, colonyID="RlSold", status="S", lastAction=timezone.now()
        )

    def setUp(self):
        self.client.force_login(self.owner)

    def page(self, name, ref, duration=2):
        return self.client.get(reverse(f"beedb:{name}", args=[ref, duration]))

    def test_subtitle_names_subject_and_period(self):
        _, period = views.reportPeriod(2)
        self.assertContains(
            self.page("apReport", self.ap.id),
            f'<p class="bd-page-subtitle">RlApiary &middot; {period}</p>',
            html=True,
        )
        self.assertContains(
            self.page("colReport", self.col.id),
            f'<p class="bd-page-subtitle">RlColony &middot; RlApiary &middot; {period}</p>',
            html=True,
        )

    def test_both_end_with_back_to_reports(self):
        for resp in (
            self.page("apReport", self.ap.id),
            self.page("colReport", self.col.id),
        ):
            html = resp.content.decode()
            self.assertIn('id="report_back"', html)
            self.assertIn(f'href="{reverse("beedb:reports")}"', html)
            # The button is the last thing in the report.
            self.assertGreater(html.index('id="report_back"'), html.rindex("<h4"))

    def test_apiary_report_tables_are_small(self):
        html = self.page("apReport", self.ap.id).content.decode()
        self.assertNotIn('class="table"', html)
        self.assertIn('id="report_current"', html)
        self.assertIn('id="report_sold"', html)
        self.assertNotIn('id="report_dead"', html)  # no dead colonies
        self.assertIn("RlSold", html)

    def test_colony_timeline_uses_bootstrap_rows(self):
        html = self.page("colReport", self.col.id).content.decode()
        self.assertNotIn("w3-", html)
        self.assertIn('id="report_timeline"', html)
        self.assertIn("bd-report-event", html)
        self.assertIn("RlNotes", html)
        # The scores show on a phone too: no longer hidden on small screens.
        self.assertIn("Varroa: ", html)
        self.assertNotIn("w3-hide-small", html)

    def test_empty_timeline_says_so(self):
        empty = models.Colony.objects.create(
            apiary=self.ap, colonyID="RlEmpty", status="C"
        )
        self.assertContains(
            self.page("colReport", empty.id), "Nothing recorded in this period."
        )


TEMP_MEDIA = tempfile.mkdtemp()


def _png(name):
    buf = io.BytesIO()
    Image.new("RGB", (1, 1)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class ReportThumbnailTests(TestCase):
    """Inspection photos show as thumbnails in the colony report's timeline."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("rl_thumb_owner")
        ap = models.Apiary.objects.create(apiaryID="RlThumbAp", beek=cls.owner)
        cls.col = models.Colony.objects.create(apiary=ap, colonyID="RlThumbCol")
        cls.withPics = models.Inspection.objects.create(colony=cls.col, notes="Pics")
        models.Inspection.objects.create(colony=cls.col, notes="NoPics")
        for title in ("RlFrameOne", "RlFrameTwo"):
            pic = models.Picture(
                title=title,
                beek=cls.owner,
                apiary=ap,
                colony=cls.col,
                inspection=cls.withPics,
            )
            pic.img = _png(f"{title}.png")  # type: ignore
            pic.save()
        # A colony photo that isn't from an inspection stays off the timeline.
        pic = models.Picture(title="RlColonyPic", beek=cls.owner, apiary=ap)
        pic.colony = cls.col
        pic.img = _png("col.png")  # type: ignore
        pic.save()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.client.force_login(self.owner)

    def report(self):
        return self.client.get(reverse("beedb:colReport", args=[self.col.id, 2]))

    def test_each_inspection_photo_is_a_thumbnail(self):
        html = self.report().content.decode()
        self.assertEqual(
            html.count('class="d-flex flex-wrap gap-1 mt-1 bd-report-thumbs"'), 1
        )
        for pic in self.withPics.picture_set.all():
            self.assertIn(f'href="{pic.img.url}"', html)
            self.assertIn(f'src="{pic.thumbnailUrl}"', html)
            self.assertIn(f'alt="{pic.title}"', html)
        self.assertNotIn("RlColonyPic", html)

    def test_photos_are_fetched_in_one_query(self):
        # Another inspection with a photo mustn't add a query of its own.
        before = self.queryCount()
        extra = models.Inspection.objects.create(colony=self.col, notes="More")
        pic = models.Picture(
            title="RlExtra",
            beek=self.owner,
            apiary=self.col.apiary,
            colony=self.col,
            inspection=extra,
        )
        pic.img = _png("extra.png")  # type: ignore
        pic.save()
        self.assertEqual(self.queryCount(), before)
        self.assertContains(self.report(), "RlExtra")

    def queryCount(self):
        with CaptureQueriesContext(connection) as ctx:
            self.report()
        return len(ctx.captured_queries)


class OtherReportLayoutTests(TestCase):
    """Card 959: the honey, purchases & sales and queens pages follow the
    same report layout."""

    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("rl_other_owner")
        ap = models.Apiary.objects.create(apiaryID="RlOtherAp", beek=cls.owner)
        col = models.Colony.objects.create(apiary=ap, colonyID="RlOtherCol")
        now = timezone.now()
        for days, name, kind, cost in (
            (300, "RlOldBuy", 2, 100),
            (10, "RlNewBuy", 2, None),
            (50, "RlSale", 1, 250),
        ):
            models.Transfer.objects.create(
                colony=col,
                dt=now - datetime.timedelta(days=days),
                transaction=kind,
                beek_name=name,
                beek_registration="R1" if kind == 1 else None,
                cost=cost,
            )

    def setUp(self):
        self.client.force_login(self.owner)

    def test_purchases_and_sales_are_tables(self):
        html = self.client.get(reverse("beedb:purchSales")).content.decode()
        self.assertIn('id="report_purchases"', html)
        self.assertIn('id="report_sales"', html)
        self.assertEqual(html.count('<table class="table table-sm">'), 2)
        self.assertIn('id="report_back"', html)
        self.assertNotIn("$None", html)
        self.assertIn("Reg R1", html)
        # Newest first.
        self.assertLess(html.index("RlNewBuy"), html.index("RlOldBuy"))

    def test_purchases_and_sales_with_nothing(self):
        other = User.objects.create_user("rl_other_empty")
        self.client.force_login(other)
        resp = self.client.get(reverse("beedb:purchSales"))
        self.assertContains(resp, "No colonies bought.")
        self.assertContains(resp, "No colonies sold or given away.")

    def test_honey_report_has_subtitle_and_back(self):
        html = self.client.get(reverse("beedb:honeyReport")).content.decode()
        self.assertIn(
            '<p class="bd-page-subtitle">All apiaries &middot; last 5 seasons', html
        )
        self.assertIn('id="report_back"', html)

    def test_honey_season_page_ends_with_back_to_honey_report(self):
        ap = models.Apiary.objects.get(apiaryID="RlOtherAp")
        resp = self.client.get(reverse("beedb:honeyApSeason", args=[ap.id, 2026]))
        html = resp.content.decode()
        self.assertIn('id="report_extractions"', html)
        self.assertIn("Back to the honey report", html)

    def test_queen_list_subtitle_counts_queens(self):
        self.owner.profile.trackQueens = True  # type: ignore
        self.owner.profile.save()  # type: ignore
        col = models.Colony.objects.get(colonyID="RlOtherCol")
        models.Queen.objects.create(beek=self.owner, ref="RlQ1", year=2025, colony=col)
        models.Queen.objects.create(beek=self.owner, ref="RlQ2", year=2023, status="D")
        current = self.client.get(reverse("beedb:queenList")).content.decode()
        self.assertIn('<p class="bd-page-subtitle">1 current queen</p>', current)
        self.assertIn('id="report_queens"', current)
        everyQueen = self.client.get(reverse("beedb:queenList") + "?show=all")
        self.assertContains(everyQueen, "2 queens, including past ones")
