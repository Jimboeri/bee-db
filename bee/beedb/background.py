# import re
import django  # type: ignore
import sys
import os
from django.conf import settings  # type: ignore
import json
import datetime
import time
from django.utils import timezone  # type: ignore
from django.db import InterfaceError, OperationalError, connection  # type: ignore
from django.db.models import Q  # type: ignore
from django import template  # type: ignore
import logging
import apprise  # type: ignore

MESSAGE_MAX_ATTEMPTS = 5
MESSAGE_RETRY_BACKOFF_SECONDS = 60
# How long to wait before trying again when the database can't be reached.
DB_RETRY_SECONDS = 5

# from email.mime.text import MIMEText

# need this to access django models and templates
sys.path.append("/code/bee")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bee.settings")
django.setup()

from django.contrib.auth.models import User  # type: ignore # noqa: E402

from beedb.models import (  # noqa: E402
    Apiary,
    # Profile,
    Colony,
    Message,
    SizeChoice,
    Config,
)

# all config parameters are set as environment variables, best practice in docker environment

eWeb_Base_URL = os.getenv("BEEDB_WEB_BASE_URL", "http://beedb.west.net.nz")

testFlagEnv = os.getenv("BEEDB_TESTING", "N")
testDailyFlag = os.getenv("BEEDB_TEST_DAILY", False)

if testFlagEnv.upper() == "TRUE" or testFlagEnv == "T" or testFlagEnv == "Y":
    testFlag = True
    logging.basicConfig(level=logging.DEBUG)
else:
    testFlag = False
    logging.basicConfig(level=logging.INFO)

enVironment = os.getenv("ENVIRONMENT", "")

logging.debug(f"Environment is {enVironment}")
logging.debug(f"Django debug is {settings.DEBUG}")


# ********************************************************************


def testPr(tStr):
    if testFlag:
        logging.debug(tStr)
    return


# ******************************************************************
def check_config():
    """
    Checks config table and creates any config enties needed
    """
    # last daily update
    cfg, created = Config.objects.get_or_create(key="lstDaily")
    if created:
        logging.info("Config entry lstDaily created")
        cfg.configDt = timezone.now()
        cfg.configValue = 8  # lets do 8:00 am
        cfg.lastUpdate = timezone.now()
    cfg.save()

    # last weekly update
    cfg, created = Config.objects.get_or_create(key="lstWeekly")
    if created:
        logging.info("Config entry lstWeekly created")
        cfg.configDt = timezone.now()
        cfg.configValue = 8  # lets do 8:00 am
        cfg.lastUpdate = timezone.now()
    cfg.save()

    # Day of week for weekly emails
    cfg, created = Config.objects.get_or_create(key="commsWeeklyDay")
    if created:
        logging.info("Config entry commsWeeklyDay created")
        cfg.configDt = timezone.now()
        cfg.configValue = 4  # Mon = 0, Fri = 4, Sun = 6
        cfg.lastUpdate = timezone.now()
    cfg.save()


# ******************************************************************
def loadSizeChoices():
    """Loads model data from JSON file"""

    try:
        with open("beedb/sizeChoice.json") as f:
            data = json.load(f)
            for t in data:
                logging.debug(t["Type"])
                for rec in t["Records"]:
                    # logging.debug(rec['Value'])
                    sizeChoice, created = SizeChoice.objects.get_or_create(
                        size=rec["Size"],
                        type=t["Type"],
                        value=rec["Value"],
                    )
                    sizeChoice.text = rec["Text"]
                    sizeChoice.save()
                logging.debug("-----")
    except Exception as e:
        logging.error(f"Error loading sizeChoice.json - {e}")


# ******************************************************************
def _mailUrl(msg):
    """The apprise URL that sends msg to its beekeeper by email.

    Raises ValueError if SMTP_USER isn't an email address (e.g. it is empty
    because .env leaves it blank). docker-compose passes unset SMTP_*
    variables as empty strings, so empty values also fall back to defaults.
    """
    smtp_host = os.environ.get("SMTP_HOST") or "smtp.gmail.com"
    smtp_user = os.environ.get("SMTP_USER") or ""
    smtp_from = os.environ.get("SMTP_FROM") or smtp_user
    smtp_from_name = "Bee database system"

    cUsr, at, cDomain = smtp_user.partition("@")
    if not (cUsr and at and cDomain):
        raise ValueError(
            "SMTP_USER must be an email address (user@domain); "
            "it is empty or not an address, so no email can be sent"
        )
    return f"mailtos://{cUsr}:{settings.EMAIL_HOST_PASSWORD}@{cDomain}/{msg.beek.email}/?smtp={smtp_host}&from={smtp_from}&name={smtp_from_name}&user={smtp_user}"


def sendMessage(msg):
    """Send one Message by email.

    Never raises: any problem (bad settings, apprise errors) counts as a
    failed attempt, so one bad message or setting can't crash the
    background loop. pendingMessages() stops retrying after
    MESSAGE_MAX_ATTEMPTS.
    """
    try:
        apobj = apprise.Apprise()
        apobj.add(_mailUrl(msg))
        sent = apobj.notify(body=msg.html, title=msg.subject)
        reason = "apprise could not send it"
    except Exception as e:
        # Only the type and text: the apprise URL holds the SMTP password.
        sent = False
        reason = f"{type(e).__name__}: {e}"

    if sent:
        msg.processed = True
        msg.processedDt = timezone.now()
        msg.save()
        return

    msg.attempts += 1
    msg.lastTryDt = timezone.now()
    msg.save()
    if msg.attempts >= MESSAGE_MAX_ATTEMPTS:
        logging.error(
            f"Message {msg.id} to {msg.beek.email} failed after {msg.attempts} attempts; giving up ({reason})"
        )
    else:
        logging.warning(
            f"Message {msg.id} to {msg.beek.email} send failed (attempt {msg.attempts}/{MESSAGE_MAX_ATTEMPTS}): {reason}"
        )


# ******************************************************************
def seasonCheck(latitude, inDt):
    """Returns season based on Date & latitude (north / south hemisphere)
    1 - Spring
    2 - Summer
    3 - Autumn
    4 - Winter
    """
    if inDt.month < 3 or (inDt.month == 3 and inDt.day < 22):  # before March 21
        if latitude > 0:  # Northern hemisphere
            return 4
        else:
            return 2

    if inDt.month < 6 or (inDt.month == 6 and inDt.day < 22):  # before June 21
        if latitude > 0:  # Northern hemisphere
            return 1
        else:
            return 3

    if inDt.month < 9 or (inDt.month == 9 and inDt.day < 22):  # before Sept 21
        if latitude > 0:  # Northern hemisphere
            return 2
        else:
            return 4

    if inDt.month < 12 or (inDt.month == 12 and inDt.day < 22):  # before Dec 21
        if latitude > 0:  # Northern hemisphere
            return 3
        else:
            return 1

    # Any thing left is after Dec 21
    if latitude > 0:  # Northern hemisphere
        return 4
    else:
        return 2


# ******************************************************************
def currentInspectionCycle(beek):
    """
    Checks for first apiary in N or S hemisphere, then reviews profile
    """
    # Prefer a current apiary; a retired one may be somewhere else entirely.
    apList = beek.apiary_set.order_by("status", "apiaryID")
    if len(apList) > 0:
        season = seasonCheck(apList[0].latitude, timezone.now())
    else:
        season = 1  # Make spring the default
    if season == 1:  # Spring
        return beek.profile.inspectPeriodSpring
    elif season == 2:
        return beek.profile.inspectPeriodSummer
    elif season == 3:
        return beek.profile.inspectPeriodAutumn
    else:
        return beek.profile.inspectPeriodWinter


# ******************************************************************
def sendEmail(inDict, inTemplate, inBeek, subject=""):
    t = template.loader.get_template(inTemplate)  # type: ignore
    emailMessage = Message(beek=inBeek)
    emailMessage.html = t.render(inDict)
    # emailMessage.subject = "Weekly summary from Bee-db"
    emailMessage.subject = subject
    if enVironment:
        emailMessage.subject = f"[{enVironment}] {emailMessage.subject}"
    emailMessage.save()
    return


# ******************************************************************
def procHourlyDiary():
    """
    This module looks to see if any diary entries have recently become due
    """

    # get all the users
    beeks = User.objects.all()

    for beek in beeks:
        logging.info(f"Processing beek: {beek.username}")

        beekNewReminder = False

        apiaries = Apiary.objects.filter(beek=beek)
        for ap in apiaries:
            logging.info(f"Processing apiary: {ap.apiaryID}")
            if ap.diaryDueNew().exists():
                logging.info(f"New diary entry due for apiary: {ap.apiaryID}")
                beekNewReminder = True
            colonies = Colony.objects.filter(apiary=ap).filter(status="C")
            for colony in colonies:
                logging.info(f"Processing colony: {colony.colonyID}")

                if colony.diaryDueNew().count() > 0:
                    logging.info(f"New diary entry due for colony: {colony.colonyID}")
                    beekNewReminder = True  # at least one new reminder for this beek

        if beekNewReminder:
            context = {
                "beek": beek,
                "web_base_url": eWeb_Base_URL,
            }

            sendEmail(
                context,
                "beedb/email/reminderSummary.html",
                inBeek=beek,
                subject="Reminders from Bee-db",
            )
            for ap in apiaries:
                logging.debug(f"Post Processing apiary: {ap.apiaryID}")
                for diary in ap.diaryDueNew():
                    logging.info(f"Updating Diary entry {diary.id} as notified")
                    diary.notifyDt = timezone.now()
                    diary.save()
                colonies = Colony.objects.filter(apiary=ap)
                for colony in colonies:
                    logging.debug(f"Post Processing colony: {colony.colonyID}")

                    for diary in colony.diaryDueNew():
                        logging.info(f"Updating Diary entry {diary.id} as notified")
                        diary.notifyDt = timezone.now()
                        diary.save()

    return


# ******************************************************************
def weeklySummary(beek):
    """The apiaries, current colonies, last inspections and open reminders
    for a beekeeper's weekly summary email. Only apiaries with current
    colonies or open apiary reminders are included. Also used by demo_data to show the email."""
    apiaryDets = []
    apiaries = Apiary.objects.filter(beek=beek)
    for ap in apiaries:
        logging.info(f"Processing apiary: {ap.apiaryID}")
        apDet = {"apID": ap.apiaryID, "element": ap}
        colonies = Colony.objects.filter(apiary=ap)
        liveApiary = False
        colonyDets = []
        for colony in colonies:
            logging.info(f"Processing colony: {colony.colonyID}")
            if colony.status == "C":  # only send details on current colonies
                liveApiary = True
                colDet = {"element": colony}
                # get last inspection
                # i1 = colony.lastInspection()
                insp = colony.inspection_set.order_by("-dt")[:1]  # type: ignore
                if len(insp) > 0:
                    logging.info(
                        f"Colony: {colony.colonyID}, last inspection dt : {insp[0].dt}"
                    )
                    colDet["lstInspection"] = insp[0]
                    if (timezone.now() - insp[0].dt) / datetime.timedelta(
                        days=1
                    ) > currentInspectionCycle(beek):
                        logging.info("Inspection is late")
                        colDet["lateInspectionWarning"] = "True"  # type: ignore
                else:
                    colDet["inspectionWarning"] = (  # type: ignore
                        "This colony has no recorded inspections"  # type: ignore
                    )

                reminders = colony.diary_set.order_by("dueDt").filter(  # type: ignore
                    completed=False
                )
                logging.info(f"{len(reminders)} reminders found")
                colDet["reminders"] = reminders

                colonyDets.append(colDet)

        apDet["colonies"] = colonyDets
        # Open reminders for the apiary itself (not one colony).
        apDet["reminders"] = list(
            ap.apiaryReminders().filter(completed=False).order_by("dueDt")
        )
        # Only send info for apiaries with live colonies or apiary reminders.
        if liveApiary or apDet["reminders"]:
            apiaryDets.append(apDet)
    return apiaryDets


# ******************************************************************
def procWeeklyReminders():
    """Sends weekly summary emails"""
    beeks = User.objects.all()

    for beek in beeks:
        if beek.profile.commsWeeklySummary:  # type: ignore
            logging.info(f"Processing weekly summary for {beek.username}")
            apiaryDets = weeklySummary(beek)
            logging.info(apiaryDets)
            if len(apiaryDets) > 0:
                context = {
                    "apList": apiaryDets,
                    "beek": beek,
                    "web_base_url": eWeb_Base_URL,
                }
                sendEmail(
                    context,
                    "beedb/email/weekly_summary.html",
                    beek,
                    subject="Weekly summary from Bee-db",
                )
                # Shown on the communication preferences page.
                beek.profile.commsLstWeeklyEmail = timezone.now()  # type: ignore
                beek.profile.save(update_fields=["commsLstWeeklyEmail"])  # type: ignore

    # update the last run date
    logging.info("Finished processing weekly emails")
    cfgWeeklyReminderWeekday, created = Config.objects.get_or_create(
        key="commsWeeklyDay"
    )
    cfgWeeklyReminderWeekday.configDt = timezone.now()
    cfgWeeklyReminderWeekday.save()
    logging.info(f"Config updated - now is {cfgWeeklyReminderWeekday.configDt}")

    return


# ******************************************************************
def checkIfWeeklyReminders():
    """True when the weekly summary emails are due.

    Config "commsWeeklyDay" holds the day (Mon = 0 ... Sun = 6) and the
    last run time; config "lstWeekly" holds the hour. Both are in local
    time (settings.TIME_ZONE, Pacific/Auckland). Runs at most once a day,
    on that day, from that hour on.
    """
    cfgWeeklyReminderWeekday, created = Config.objects.get_or_create(
        key="commsWeeklyDay"
    )
    cfgWeeklyReminderHour, created = Config.objects.get_or_create(key="lstWeekly")

    now = timezone.localtime()

    # only run on the correct day of the week
    if now.weekday() != cfgWeeklyReminderWeekday.configValue:
        return False

    # ignore if already run today
    lastRun = cfgWeeklyReminderWeekday.configDt
    if lastRun and timezone.localtime(lastRun).date() == now.date():
        return False

    # only run after the magic hour
    if now.hour >= (cfgWeeklyReminderHour.configValue or 0):
        logging.debug("After the magic hour")
        return True

    return False


# ******************************************************************
def pendingMessages():
    """Messages still to send: unsent, under the attempt limit, and not
    tried within the last MESSAGE_RETRY_BACKOFF_SECONDS."""
    retry_cutoff = timezone.now() - datetime.timedelta(
        seconds=MESSAGE_RETRY_BACKOFF_SECONDS
    )
    return Message.objects.filter(
        processed=False, attempts__lt=MESSAGE_MAX_ATTEMPTS
    ).filter(Q(lastTryDt__isnull=True) | Q(lastTryDt__lt=retry_cutoff))


# ******************************************************************
def sys_background():
    """The main program that cecks for back ground tasks"""

    global scriptID

    logging.info(" ")
    logging.info(" ")
    logging.info("---------------------------------")
    logging.info("Start function - Background script")
    logging.info("---------------------------------")

    # Start-up work needs the database; wait for it rather than crash.
    while not runSafely(_startup):
        time.sleep(DB_RETRY_SECONDS)

    if testFlag:
        logging.info("Testing - run weekly summary proc")
        logging.info("---------------------------------")

    state = {"checkTimer": timezone.now(), "lastHour": None}
    logging.info(f"About to start loop, time is {timezone.now()}")
    while True:
        time.sleep(1)
        if not runSafely(runOnce, state):
            time.sleep(DB_RETRY_SECONDS)


def _startup():
    # lets ensure the needed config parameters are available
    check_config()
    # Do initial table load
    loadSizeChoices()


def runOnce(state):
    """One pass of the background loop.

    Every 15 seconds: weekly summaries if due, and the hourly diary job
    when the hour changes. Every pass: send pending messages. state holds
    "checkTimer" and "lastHour" between passes.
    """
    # this section runs regularly (every 15 sec) and does a number of functions
    if (timezone.now() - state["checkTimer"]) > datetime.timedelta(0, 15):
        state["checkTimer"] = timezone.now()  # reset timer
        testPr("Time check")

        # Check for weekly email summaries
        if checkIfWeeklyReminders():
            procWeeklyReminders()

        hour = timezone.now().hour
        if state["lastHour"] != hour:
            testPr("New hour")
            logging.info("New hour - run hourly diary proc")
            logging.info("---------------------------------")
            procHourlyDiary()
            logging.info("---------------------------------")
            # Only once it has run: if the database failed part way, the
            # next pass tries this hour again.
            state["lastHour"] = hour

    for msg in pendingMessages():
        sendMessage(msg)


def runSafely(func, *args):
    """Run func; return False instead of crashing if the database is lost.

    The background process keeps one database connection for its whole
    life. When Postgres restarts or the connection drops (card 770), the
    next query raises OperationalError or InterfaceError. Close the broken
    connection so the next query opens a new one, log one line and let the
    caller wait DB_RETRY_SECONDS. Other errors still raise.
    """
    try:
        func(*args)
        return True
    except (OperationalError, InterfaceError) as e:
        firstLine = (str(e).strip().splitlines() or [type(e).__name__])[0]
        logging.error(
            f"Database unavailable ({type(e).__name__}: {firstLine}); "
            f"retrying in {DB_RETRY_SECONDS}s"
        )
        try:
            connection.close()
        except Exception:
            pass  # already broken; Django reconnects on the next query
        return False


# ********************************************************************
if __name__ == "__main__":
    sys_background()
