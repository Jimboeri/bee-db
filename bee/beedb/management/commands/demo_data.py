"""Card 749: a demo beekeeper with made-up data, for documentation screenshots.

    python manage.py demo_data                  # (re)build the demo beekeeper
    python manage.py demo_data --session FILE   # ...and write a login session + ids
    python manage.py demo_data --emails DIR     # ...and write the demo's emails as HTML
    python manage.py demo_data --end-sessions   # log the demo beekeeper out
    python manage.py demo_data --delete         # remove the demo beekeeper

Every run deletes the demo beekeeper and everything they own, then builds it
again, so the data always looks current (dates are relative to today). Only
the demo beekeeper is touched; no other user's data is read or changed.

The demo beekeeper has no usable password, so nobody can sign in as them.
Screenshots use a session created with --session instead, which expires
after an hour and is removed with --end-sessions.
"""

import datetime
import io
import json
import math
from pathlib import Path

from django.conf import settings  # type: ignore
from django.contrib.auth import (  # type: ignore
    BACKEND_SESSION_KEY,
    HASH_SESSION_KEY,
    SESSION_KEY,
)
from django.contrib.auth.models import User  # type: ignore
from django.contrib.auth.tokens import default_token_generator  # type: ignore
from django.contrib.sessions.backends.db import SessionStore  # type: ignore
from django.contrib.sessions.models import Session  # type: ignore
from django.core.files.base import ContentFile  # type: ignore
from django.core.management.base import BaseCommand  # type: ignore
from django.db import transaction  # type: ignore
from django.template.loader import render_to_string  # type: ignore
from django.urls import reverse  # type: ignore
from django.utils.encoding import force_bytes  # type: ignore
from django.utils.http import urlsafe_base64_encode  # type: ignore
from django.utils import timezone  # type: ignore
from PIL import Image, ImageDraw, ImageOps  # type: ignore

from beedb.models import (
    Apiary,
    Audit,
    Colony,
    Diary,
    Extraction,
    ExtractionColony,
    Feedback,
    Inspection,
    Picture,
    Queen,
    Transfer,
    Treatment,
    TreatmentType,
    markColourForYear,
)

from beedb.queens import (
    addQueenReminder,
    introduceQueen,
    removeQueen,
    setQueenStatus,
)
from beedb.seasons import honeySeason

DEMO_USERNAME = "demo@example.com"
SESSION_SECONDS = 3600


def _ago(days):
    return timezone.now() - datetime.timedelta(days=days)


# Real photos for the demo, by file name (e.g. kahu.jpg); see
# docs/dev/screenshots.md. A missing one is drawn instead.
PHOTO_DIR = Path(__file__).resolve().parents[4] / "tools" / "screenshots" / "photos"
PHOTO_MAX = 1600  # longest side, in pixels


def _realPhoto(name):
    """The photo PHOTO_DIR/name, upright, shrunk and with no EXIF data
    (which can hold where it was taken), as a JPEG upload; or None."""
    path = PHOTO_DIR / name
    if not path.is_file():
        return None
    with Image.open(path) as src:
        img = ImageOps.exif_transpose(src).convert("RGB")
    img.thumbnail((PHOTO_MAX, PHOTO_MAX))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return ContentFile(buf.getvalue(), name=name)


def _photo(name, colour):
    """A photo from PHOTO_DIR if there is one, otherwise a made-up one:
    an amber honeycomb pattern, as a JPEG upload."""
    real = _realPhoto(name)
    if real:
        return real
    img = Image.new("RGB", (800, 600), colour)
    draw = ImageDraw.Draw(img)
    r = 40
    w, h = math.sqrt(3) * r, 1.5 * r
    for row in range(int(600 / h) + 2):
        for col in range(int(800 / w) + 2):
            cx = col * w + (w / 2 if row % 2 else 0)
            cy = row * h
            pts = [
                (
                    cx + r * math.cos(math.radians(60 * i + 30)),
                    cy + r * math.sin(math.radians(60 * i + 30)),
                )
                for i in range(6)
            ]
            shade = (230, 160 + (row * 7 + col * 3) % 50, 40)
            draw.polygon(pts, fill=shade, outline=(120, 70, 10))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return ContentFile(buf.getvalue(), name=name)


def _picture(title, filename, colour, **targets):
    pic = Picture(title=title, **targets)
    pic.img = _photo(filename, colour)  # type: ignore
    pic.save()
    return pic


def _treatmentType(name, **defaults):
    """Use the existing treatment type of this name, or add it."""
    tt = TreatmentType.objects.filter(name=name).first()
    return tt or TreatmentType.objects.create(name=name, **defaults)


def _deleteDemo():
    """Delete the demo beekeeper and everything that belongs to them.

    Transfers only point at a colony (and are kept if it goes), so they are
    deleted first. Picture files go when the transaction commits.
    """
    Transfer.objects.filter(colony__apiary__beek__username=DEMO_USERNAME).delete()
    User.objects.filter(username=DEMO_USERNAME).delete()


class Command(BaseCommand):
    help = "Build a demo beekeeper with made-up data for documentation screenshots."

    def add_arguments(self, parser):
        parser.add_argument(
            "--session",
            metavar="FILE",
            help="Also log the demo beekeeper in; write the session key and "
            "record ids to FILE as JSON.",
        )
        parser.add_argument(
            "--emails",
            metavar="DIR",
            help="Also write the emails bee-db sends the demo beekeeper, as "
            "HTML files in DIR, for screenshots.",
        )
        parser.add_argument(
            "--end-sessions",
            action="store_true",
            help="Only log the demo beekeeper out (delete their sessions).",
        )
        parser.add_argument(
            "--delete",
            action="store_true",
            help="Only delete the demo beekeeper and their data.",
        )

    def handle(self, *args, **options):
        if options["end_sessions"]:
            self._endSessions()
            return
        if options["delete"]:
            self._endSessions()
            with transaction.atomic():
                _deleteDemo()
            self.stdout.write("Demo beekeeper deleted.")
            return

        with transaction.atomic():
            _deleteDemo()
            ids = self._build()
        self.stdout.write(f"Demo beekeeper {DEMO_USERNAME} built.")

        beek = User.objects.get(pk=ids["user"])
        uid = urlsafe_base64_encode(force_bytes(beek.pk))
        token = default_token_generator.make_token(beek)
        if options["emails"]:
            self._emails(options["emails"], beek, uid, token)
        if options["session"]:
            ids["session"] = self._session(ids["user"])
            ids["sessionCookie"] = settings.SESSION_COOKIE_NAME
            # Links from the sign-up and password-reset emails. Opening them
            # changes nothing: the demo beekeeper is already active, and the
            # reset page only shows the form.
            ids["activatePath"] = reverse("beedb:activate", args=[uid, token])
            ids["resetPath"] = reverse(
                "beedb:password_reset_confirm", args=[uid, token]
            )
            with open(options["session"], "w") as f:
                json.dump(ids, f, indent=2)
            self.stdout.write(f"Session and ids written to {options['session']}.")

    # ------------------------------------------------------------------
    def _emails(self, folder, beek, uid, token):
        """Render the emails a beekeeper gets, addressed to the demo beekeeper.

        Uses the same templates and context as the real emails (see
        CustomUserCreationForm.save), with the public site address.
        """
        Path(folder).mkdir(parents=True, exist_ok=True)
        context = {
            "protocol": "https",
            "domain": "beedb.west.net.nz",
            "uid": uid,
            "token": token,
            "email": beek.email,
            "username": beek.email,
        }
        html = render_to_string("accounts/email/activation_email.html", context)
        (Path(folder) / "activation.html").write_text(html)
        html = render_to_string(
            "accounts/email/password_reset_email.html", {**context, "user": beek}
        )
        (Path(folder) / "password-reset.html").write_text(html)
        self._reminderEmails(folder, beek)
        self.stdout.write(f"Emails written to {folder}.")

    def _reminderEmails(self, folder, beek):
        """The reminder, weekly summary and feedback reply emails, rendered
        the way bee-db renders them (it is never asked to send them:
        the demo's overdue reminder is marked as already emailed, and the
        demo beekeeper has the weekly summary turned off)."""
        from beedb import background, emails  # background sets up logging

        base = "https://beedb.west.net.nz"
        with transaction.atomic():
            # The reminder email shows reminders not yet emailed. Pretend the
            # overdue one hasn't been, just while rendering.
            Diary.objects.filter(
                beek=beek, completed=False, dueDt__lt=timezone.now()
            ).update(notifyDt=None)
            html = render_to_string(
                "beedb/email/reminderSummary.html",
                {"beek": beek, "web_base_url": base},
            )
            transaction.set_rollback(True)
        (Path(folder) / "reminder.html").write_text(html)
        html = render_to_string(
            "beedb/email/weekly_summary.html",
            {
                "apList": background.weeklySummary(beek),
                "queens": background.weeklyQueens(beek),
                "beek": beek,
                "web_base_url": base,
            },
        )
        (Path(folder) / "weekly-summary.html").write_text(html)
        fb = Feedback.objects.filter(beek=beek).exclude(devComment="").first()
        if fb:
            html = emails.feedbackReplyHtml(fb, base)
            (Path(folder) / "feedback-reply.html").write_text(html)

    def _session(self, userId):
        user = User.objects.get(pk=userId)
        s = SessionStore()
        s[SESSION_KEY] = str(user.pk)
        s[BACKEND_SESSION_KEY] = "django.contrib.auth.backends.ModelBackend"
        s[HASH_SESSION_KEY] = user.get_session_auth_hash()
        s.set_expiry(SESSION_SECONDS)
        s.create()
        return s.session_key

    def _endSessions(self):
        user = User.objects.filter(username=DEMO_USERNAME).first()
        if not user:
            return
        for s in Session.objects.filter(expire_date__gte=timezone.now()):
            if s.get_decoded().get(SESSION_KEY) == str(user.pk):
                s.delete()

    # ------------------------------------------------------------------
    def _build(self):
        beek = User.objects.create_user(
            DEMO_USERNAME,
            email=DEMO_USERNAME,
            first_name="Sam",
            last_name="Demo",
        )
        beek.set_unusable_password()
        beek.save()

        prof = beek.profile  # type: ignore
        prof.phoneNumber = "021 000 0000"
        prof.bkRegistration = "D1234"
        prof.address = "1 Example Road\nDemoville 0000"
        # No emails for the demo beekeeper.
        prof.commsWeeklySummary = False
        prof.commsInspectionReminder = False
        prof.trackQueens = True  # queen tracking (card 924)
        prof.save()

        # --- Apiaries --------------------------------------------------
        # Positions are in regional-park bush, so no map points at a home.
        home = Apiary.objects.create(
            beek=beek,
            apiaryID="Home Orchard",
            descr="Hives at the bottom of the orchard, facing north-east.",
            latitude=-37.0760,
            longitude=175.1760,
            ownerResident="Sam Demo",
            residentPhone="021 000 0000",
            address="1 Example Road, Demoville",
            location="Behind the feijoa hedge, on pallets.",
            hazards="Electric fence along the driveway.",
        )
        hill = Apiary.objects.create(
            beek=beek,
            apiaryID="Hilltop Farm",
            descr="Manuka block on a sheep farm.",
            latitude=-37.1050,
            longitude=175.1980,
            ownerResident="A. Farmer",
            residentPhone="09 000 0000",
            address="200 Sample Valley Road",
            location="Top paddock, by the water trough.",
            hazards="Steep track; four-wheel drive only after rain. Bull in "
            "the lower paddock.",
        )
        river = Apiary.objects.create(
            beek=beek,
            apiaryID="Old Riverside",
            descr="Former site by the stream; flooded in autumn.",
            latitude=-37.0600,
            longitude=175.1200,
            location="River flat below the bridge.",
            status="R",
            status_dt=_ago(100),
        )
        # Current but with no hives: the one the guide retires (card 751).
        bush = Apiary.objects.create(
            beek=beek,
            apiaryID="Bush Block",
            descr="Summer site at the forest edge; hives moved off for winter.",
            latitude=-37.0900,
            longitude=175.1500,
            location="Clearing at the end of the forestry road.",
        )
        prof.lastApiary = home
        prof.save()

        # --- Colonies --------------------------------------------------
        def colony(ap, name, descr, size=3, status="C", statusDays=None, **kw):
            col = Colony.objects.create(
                apiary=ap,
                colonyID=name,
                descr=descr,
                size=size,
                status=status,
                **kw,
            )
            if statusDays is not None:
                Colony.objects.filter(pk=col.pk).update(
                    status_dt=_ago(statusDays), lastAction=_ago(statusDays)
                )
                col.refresh_from_db()
            return col

        kahu = colony(home, "Kahu", "Strong double brood box, Carniolan queen.", 4)
        tui = colony(home, "Tui", "Nuc split from Kahu.", 2)
        rata = colony(home, "Rata", "Swarm caught by the gate.", 3)
        miro = colony(home, "Miro", "Lost over winter.", 3, "D", 50)
        miro.notes = "Dead outs found at the March inspection; no stores left."
        miro.save()
        kowhai = colony(hill, "Kowhai", "Gentle bees, good on manuka.", 4)
        pohutukawa = colony(hill, "Pohutukawa", "Bought as a full hive.", 3)
        nikau = colony(hill, "Nikau", "Weak colony, combined into Kowhai.", 2, "M", 30)
        matai = colony(river, "Matai", "Sold when the site closed.", 3, "S", 120)

        # --- History: transfers and audit -------------------------------
        def event(col, code, days, detail, ap=None, **transfer):
            tr = None
            if transfer:
                tr = Transfer.objects.create(colony=col, dt=_ago(days), **transfer)
            Audit.objects.create(
                beek=beek,
                apiary=ap or col.apiary,
                colony=col,
                transaction_cd=code,
                dt=_ago(days),
                detail=detail,
                transfer=tr,
            )

        event(kahu, 5, 400, "Colony Kahu created", transaction=4, outgoing=False)
        event(
            pohutukawa,
            4,
            200,
            "Bought from Sample Honey Co",
            transaction=2,
            outgoing=False,
            beek_name="Sample Honey Co",
            beek_registration="X9999",
            cost=350,
            size=3,
        )
        event(
            rata,
            3,
            90,
            "Swarm caught at Fence post by the gate",
            transaction=3,
            outgoing=False,
            location="Fence post by the gate",
            size=2,
        )
        event(tui, 2, 60, "Tui split from Kahu", transaction=5, outgoing=False)
        event(
            matai,
            1,
            120,
            "Colony Matai sold to J. Example",
            transaction=1,
            beek_name="J. Example",
            beek_email="j.example@example.com",
            cost=300,
            size=3,
        )
        event(miro, 8, 50, "Colony Miro has died. Notes: no stores left.")
        event(nikau, 6, 30, "Colony Nikau combined into Kowhai")
        event(
            kahu,
            15,
            40,
            "Colony Kahu swarmed. Notes: Small cast swarm into the hedge; "
            "Aroha still laying.",
        )
        Audit.objects.create(
            beek=beek,
            apiary=river,
            transaction_cd=9,
            dt=_ago(100),
            detail="Apiary Old Riverside retired",
        )

        # --- Queens (card 924) ------------------------------------------
        # Every colony change goes through beedb.queens, as in the app, so
        # the queen history (Audit codes 11-14) is real. Dates that the
        # rules set to "now" are moved back afterwards.
        today = timezone.localdate()

        def queen(ref, year, **kw):
            kw.setdefault("markColour", markColourForYear(year))
            return Queen.objects.create(
                beek=beek, ref=ref or Queen.defaultRef(beek, year), year=year, **kw
            )

        def statusOn(q, days, code=None):
            """Date her last status change (and its Audit row) days ago."""
            Queen.objects.filter(pk=q.pk).update(statusDt=_ago(days))
            if code:
                Audit.objects.filter(queen=q, transaction_cd=code).update(dt=_ago(days))

        aroha = queen(
            "Aroha",
            today.year - 3,
            source="B",
            supplier="Sample Queens Ltd",
            line="Carniolan",
            clipped=True,
            notes="Gentle and productive. Due for replacing.",
        )
        introduceQueen(beek, kahu, aroha, "L", _ago(400))
        statusOn(aroha, 400)
        # Tui raised its own queen after the walk-away split from Kahu.
        tuiEmerged = today - datetime.timedelta(days=47)
        tuiQueen = queen(
            None,
            tuiEmerged.year,
            emergedDt=tuiEmerged,
            source="A",
            mother=aroha,
            line="Carniolan",
        )
        introduceQueen(beek, tui, tuiQueen, "V", _ago(60))
        setQueenStatus(beek, tuiQueen, "L")
        statusOn(tuiQueen, 25, code=14)
        # Rata's swarm queen was replaced with a queen cell from Kahu.
        swarmQueen = queen(None, today.year - 1, source="W", markColour="")
        introduceQueen(beek, rata, swarmQueen, "L", _ago(90))
        cellDay = today - datetime.timedelta(days=12)
        rataQueen = queen(None, cellDay.year, source="O", mother=aroha, markColour="")
        introduceQueen(beek, rata, rataQueen, "V", _ago(12), oldStatus="R")
        statusOn(swarmQueen, 12)
        statusOn(rataQueen, 12)
        addQueenReminder(beek, rata, rataQueen, "V", _ago(12))
        hine = queen("Hine", today.year - 1, source="B", supplier="Sample Queens Ltd")
        introduceQueen(beek, kowhai, hine, "C", _ago(300))
        setQueenStatus(beek, hine, "L")
        statusOn(hine, 295, code=14)
        pohuQueen = queen(None, today.year - 2, notes="Came with the hive.")
        introduceQueen(beek, pohutukawa, pohuQueen, "L", _ago(200))
        statusOn(pohuQueen, 200)
        # Queens of colonies that are gone.
        for col, days, status, why in (
            (nikau, 30, "R", "taken out when colony Nikau was combined into Kowhai"),
            (miro, 50, "D", "died with colony Miro"),
            (matai, 120, "X", "sold with colony Matai"),
        ):
            q = queen(None, today.year - 2, source="W")
            introduceQueen(beek, col, q, "L", _ago(400))
            removeQueen(beek, q, status, f"Queen {q.ref} {why}", when=_ago(days))
            statusOn(q, days)
            # The rules mark the colony as just changed; put it back.
            Colony.objects.filter(pk=col.pk).update(lastAction=_ago(days))
        spare = queen(
            "Spare",
            today.year,
            source="B",
            supplier="Sample Queens Ltd",
            status="C",
            notes="Banked in a nuc, ready if a colony needs her.",
        )
        statusOn(spare, 20)

        # --- Inspections ------------------------------------------------
        # (days ago, numbers, eggs, varroa, weight, disease, temper, brood, queen seen, notes)
        plans = {
            kahu: [
                (150, 2, 1, 3, 2, 1, 1, 7, True, "Started Bayvarol."),
                (120, 1, 1, 2, 2, 1, 1, 8, False, "Added a super."),
                (90, 1, 1, 2, 1, 1, 1, 9, True, "Queen cells on frame 4; split made."),
                (60, 2, 1, 1, 2, 1, 3, 6, False, "Split taken for Tui."),
                (30, 1, 1, 1, 1, 1, 1, 8, True, "Lots of nectar coming in."),
                (6, 1, 1, 2, 1, 1, 1, 9, True, "Strong. Super nearly full."),
            ],
            tui: [
                (45, 3, 3, 1, 3, 1, 1, 2, False, "New queen not seen yet."),
                (25, 2, 1, 1, 2, 1, 1, 4, True, "Queen laying well."),
                (8, 2, 1, 1, 2, 1, 1, 5, True, "Ready to move into a full box."),
            ],
            rata: [
                (80, 2, 1, 2, 3, 1, 3, 5, True, "Settled in. Fed 1:1 syrup."),
                (40, 2, 2, 3, 3, 1, 3, 5, False, "Spotty brood; check again."),
                (20, 3, 2, 3, 3, 3, 5, 4, False, "Some chalkbrood. Defensive."),
            ],
            kowhai: [
                (100, 2, 1, 2, 2, 1, 1, 7, True, ""),
                (70, 2, 1, 4, 2, 1, 1, 7, False, "Mite count high: Apivar in."),
                (30, 1, 1, 2, 2, 1, 1, 8, True, "Combined with Nikau."),
                (10, 1, 1, 2, 1, 1, 1, 9, False, "Strips due out."),
            ],
            pohutukawa: [
                (190, 2, 1, 1, 3, 1, 1, 6, True, "First look after purchase."),
                (60, 2, 1, 2, 2, 1, 1, 7, False, ""),
                (15, 2, 1, 2, 2, 1, 3, 7, True, "A bit stroppy today."),
            ],
        }
        inspections = {}
        byDay = {}
        for col, rows in plans.items():
            for days, num, egg, var, wt, dis, tmp, brood, qs, notes in rows:
                inspections[col] = byDay[col, days] = Inspection.objects.create(
                    colony=col,
                    dt=_ago(days),
                    numbers=num,
                    eggs=egg,
                    varroa=var,
                    weight=wt,
                    disease=dis,
                    temper=tmp,
                    broodFrames=brood,
                    queen_seen=qs,
                    notes=notes,
                    size=col.size,
                )
            Colony.objects.filter(pk=col.pk).update(lastAction=_ago(rows[-1][0]))
        # Queen fields (card 919): Kahu's and Kowhai's queens are marked.
        Inspection.objects.filter(colony__in=[kahu, kowhai], queen_seen=True).update(
            markedQueenSeen=True
        )
        Inspection.objects.filter(colony=kahu).update(queenCells=1)
        Inspection.objects.filter(pk=byDay[kahu, 90].pk).update(queenCells=2)
        Inspection.objects.filter(pk=byDay[rata, 20].pk).update(queenCells=1)

        # --- Reminders --------------------------------------------------
        overdue = Diary.objects.create(
            beek=beek,
            apiary=home,
            colony=rata,
            subject="Check for chalkbrood",
            details="Look at the brood pattern again and requeen if no better.",
            dueDt=_ago(3),
            notifyDt=_ago(3),  # already 'emailed', so the background sends nothing
        )
        upcoming = Diary.objects.create(
            beek=beek,
            apiary=home,
            colony=kahu,
            subject="Add a second super",
            details="Take a spare super and a queen excluder.",
            dueDt=_ago(-5),
        )
        # A reminder for the whole apiary, not one colony.
        Diary.objects.create(
            beek=beek,
            apiary=home,
            colony=None,
            subject="Cut back the long grass",
            details="Clear around the hive stands before summer.",
            dueDt=_ago(-9),
        )
        Diary.objects.create(
            beek=beek,
            apiary=home,
            colony=kahu,
            subject="Remove Bayvarol strips",
            dueDt=_ago(108),
            notifyDt=_ago(108),
            completed=True,
        )

        # --- Varroa treatments -----------------------------------------
        apivar = _treatmentType(
            "Apivar",
            manufacturer="Véto-pharma",
            requireRemoval=True,
            daysInHive=56,
            description="Amitraz strips.",
            instructions="Two strips per brood box for 6 to 10 weeks.",
        )
        bayvarol = _treatmentType(
            "Bayvarol",
            manufacturer="Bayer",
            requireRemoval=True,
            daysInHive=42,
            description="Flumethrin strips.",
            instructions="Four strips per brood box for 6 weeks.",
        )
        dueOut = Treatment.objects.create(
            treatmentType=apivar,
            colony=kowhai,
            insertDt=_ago(70),
            removeDt=_ago(14),  # past due: shows "Treatment needs removal"
            preVarroa=4,
            trNotes="Two strips in the bottom box.",
        )
        done = Treatment.objects.create(
            treatmentType=bayvarol,
            colony=kahu,
            insertDt=_ago(150),
            removeDt=_ago(108),
            completed=True,
            preVarroa=3,
            postVarroa=1,
            trNotes="Counts well down after treatment.",
        )

        # --- Pictures ---------------------------------------------------
        amber = (240, 190, 60)
        _picture(
            "Hives along the back fence", "home.jpg", amber, beek=beek, apiary=home
        )
        _picture(
            "Painted hives on the stand", "hill.jpg", amber, beek=beek, apiary=hill
        )
        colPic = _picture(
            "Kahu brood frame", "kahu.jpg", amber, beek=beek, apiary=home, colony=kahu
        )
        _picture("Tui new queen", "tui.jpg", amber, beek=beek, apiary=home, colony=tui)
        insPic = _picture(
            "Capped honey",
            "kahu-honey.jpg",
            amber,
            beek=beek,
            apiary=home,
            colony=kahu,
            inspection=inspections[kahu],
        )

        # --- Honey extractions (card 337) ---------------------------------
        def extraction(ap, days, honeyType, totalKg=None, colonies=(), notes=""):
            ex = Extraction.objects.create(
                apiary=ap,
                dt=timezone.localdate() - datetime.timedelta(days=days),
                honeyType=honeyType,
                totalKg=totalKg,
                notes=notes,
            )
            for col, kg in colonies:
                ExtractionColony.objects.create(extraction=ex, colony=col, kg=kg)
            return ex

        # This season: mixed honey from the home apiary, Kowhai and
        # Pohutukawa weighed separately on the hill, and Kahu on its own.
        homeEx = extraction(
            home,
            20,
            "Clover",
            totalKg=38,
            colonies=[(kahu, None), (tui, None), (rata, None)],
            notes="Spun 3 supers in the shed. Light, mild honey.",
        )
        hillEx = extraction(
            hill,
            6,
            "Manuka",
            colonies=[(kowhai, 14.5), (pohutukawa, 9)],
            notes="Sent a sample for testing.",
        )
        extraction(home, 3, "Clover", colonies=[(kahu, 6.5)])
        # Last season, for the reports.
        extraction(
            home,
            300,
            "Bush",
            totalKg=55,
            colonies=[(kahu, None), (tui, None), (miro, None)],
        )
        extraction(hill, 290, "Manuka", colonies=[(kowhai, 21), (pohutukawa, 12)])
        # Earlier seasons, for the honey report's chart.
        extraction(home, 660, "Bush", totalKg=41, colonies=[(kahu, None), (miro, None)])
        extraction(hill, 650, "Manuka", colonies=[(kowhai, 16)])
        extraction(home, 1030, "Clover", totalKg=28, colonies=[(kahu, None)])

        # --- Feedback ---------------------------------------------------
        fb = Feedback.objects.create(
            beek=beek,
            subject="Show the queen's age on the colony page",
            detail="It would help to see how old the queen is at a glance.",
            feedbackType="R",
            status="I",
            devComment="Thanks, good idea. Added to the list of improvements.",
            createdDt=_ago(20),
            lstStatusDt=_ago(18),
            lstCommentDt=_ago(18),
        )

        return {
            "user": beek.pk,
            "apiaries": {
                "home": home.pk,
                "hill": hill.pk,
                "river": river.pk,
                "bush": bush.pk,
            },
            "colonies": {
                c.colonyID.lower(): c.pk
                for c in (kahu, tui, rata, miro, kowhai, pohutukawa, nikau, matai)
            },
            "inspections": {c.colonyID.lower(): i.pk for c, i in inspections.items()},
            "diaries": {"overdue": overdue.pk, "upcoming": upcoming.pk},
            "treatments": {"dueOut": dueOut.pk, "done": done.pk},
            "extractions": {"home": homeEx.pk, "hill": hillEx.pk},
            # Start year of the current honey season, for the honey report.
            "season": honeySeason(home.latitude)["year"],
            "pictures": {"colony": colPic.pk, "inspection": insPic.pk},
            "feedback": fb.pk,
            "queens": {
                "aroha": aroha.pk,
                "tui": tuiQueen.pk,
                "rata": rataQueen.pk,
                "hine": hine.pk,
                "spare": spare.pk,
            },
        }
