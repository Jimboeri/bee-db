"""Card 749: take the user-guide screenshots.

Run through take.sh, which builds the demo beekeeper first and runs this in
the Playwright Docker image. To add a screenshot, add a Shot to SHOTS.

    tools/screenshots/take.sh                 # every screenshot
    tools/screenshots/take.sh apiaries/       # only names containing "apiaries/"

Environment (set by take.sh):
    BASE_URL    the running dev site, e.g. http://localhost:8005
    DEMO_JSON   file written by `manage.py demo_data --session`: the
                session key and the demo records' ids
"""

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[2] / "docs" / "img"
# Shots named "landing/..." are for the site's front page (card 951), so
# they go with the app's static files, not the docs.
STATIC_IMG = Path(__file__).resolve().parents[2] / "bee" / "beedb" / "static" / "beedb"
VIEWPORT = {"width": 1280, "height": 800}
# A typical phone, drawn at twice the size so text stays sharp.
PHONE = {
    "viewport": {"width": 390, "height": 844},
    "device_scale_factor": 2,
    "is_mobile": True,
    "has_touch": True,
}


@dataclass
class Shot:
    """One screenshot.

    name:      file under docs/img/, without .png (e.g. "apiaries/detail")
    url:       page address; {apiaries[home]}-style fields come from the
               demo ids (see demo_data.py)
    anonymous: take it signed out (sign-in and sign-up pages)
    click:     CSS selector to click first, e.g. to open a menu
    element:   CSS selector: capture just this part of the page
    fullPage:  capture the whole page, not just the window (otherwise the
               window, trimmed to just below the page footer)
    jpeg:      save as .jpg: much smaller for pages with a satellite map
    clip:      (x, y, width, height): capture just this area of the window
    phone:     take it on a phone-sized screen instead of a desktop one
    fill:      {CSS selector: text} typed into a form before clicking
    local:     url is a file under tools/screenshots/ (e.g. a rendered email)
    """

    name: str
    url: str
    anonymous: bool = False
    click: str | None = None
    element: str | None = None
    fullPage: bool = False
    jpeg: bool = False
    clip: tuple[int, int, int, int] | None = None
    phone: bool = False
    fill: dict[str, str] | None = None
    local: bool = False


ACTIONS = "button.dropdown-toggle"

SHOTS = [
    # Introduction
    Shot("intro/header", "/beedb/", clip=(0, 0, 1280, 100)),
    Shot("intro/phone-colony", "/beedb/colony/{colonies[kahu]}/", phone=True),
    # The site's front page (card 951)
    Shot("landing/apiaries", "/beedb/", jpeg=True),
    Shot(
        "landing/phone-colony", "/beedb/colony/{colonies[kahu]}/", phone=True, jpeg=True
    ),
    Shot("intro/landing", "/", anonymous=True, fullPage=True, jpeg=True),
    Shot(
        "intro/phone-menu",
        "/beedb/",
        phone=True,
        click="button.navbar-toggler",
        jpeg=True,
    ),
    # Registering and signing in (all signed out, except changing password)
    Shot("account/signup", "/beedb/signup/", anonymous=True),
    Shot(
        "account/activation-email",
        ".emails/activation.html",
        local=True,
        clip=(0, 0, 1280, 420),
    ),
    Shot("account/activated", "{activatePath}", anonymous=True),
    Shot("account/login", "/beedb/login/", anonymous=True),
    Shot(
        "account/login-error",
        "/beedb/login/",
        anonymous=True,
        fill={"#id_username": "demo@example.com", "#id_password": "wrong"},
        click="button[type=submit]",
    ),
    Shot("account/logout", "/beedb/logout/", anonymous=True),
    Shot("account/reset-request", "/beedb/password-reset/", anonymous=True),
    Shot(
        "account/reset-sent",
        "/beedb/password-reset/password_reset_done/",
        anonymous=True,
    ),
    Shot(
        "account/reset-email",
        ".emails/password-reset.html",
        local=True,
        clip=(0, 0, 1280, 330),
    ),
    Shot("account/reset-new-password", "{resetPath}", anonymous=True),
    Shot(
        "account/reset-complete",
        "{resetPath}password_reset_complete",
        anonymous=True,
    ),
    Shot("account/profile", "/beedb/profile/"),
    Shot(
        "other/account-menu",
        "/beedb/reports/",
        click="#account_toggle",
        clip=(760, 30, 520, 360),
    ),
    Shot("account/change-password", "/beedb/passwordMod/"),
    # Apiaries
    Shot("apiaries/list", "/beedb/", fullPage=True, jpeg=True),
    Shot(
        "apiaries/detail",
        "/beedb/apiary/{apiaries[home]}/",
        fullPage=True,
        jpeg=True,
    ),
    Shot("apiaries/actions", "/beedb/apiary/{apiaries[home]}/", click=ACTIONS),
    Shot("apiaries/add", "/beedb/apiary/add/", fullPage=True),
    Shot(
        "apiaries/retired-list",
        "/beedb/",
        click="button[data-bs-target='#retired_list']",
        element="#retired_apiaries",
    ),
    Shot(
        "apiaries/actions-retire",
        "/beedb/apiary/{apiaries[bush]}/",
        click=ACTIONS,
        clip=(0, 0, 1280, 360),
    ),
    Shot("apiaries/retire", "/beedb/apiary/retire/{apiaries[bush]}/"),
    Shot("apiaries/retire-blocked", "/beedb/apiary/retire/{apiaries[hill]}/"),
    Shot(
        "apiaries/reinstate",
        "/beedb/apiary/{apiaries[river]}/",
        click=ACTIONS,
        clip=(0, 0, 1280, 360),
    ),
    Shot("apiaries/retired-detail", "/beedb/apiary/{apiaries[river]}/", jpeg=True),
    # Colonies
    Shot("colonies/detail", "/beedb/colony/{colonies[kahu]}/", fullPage=True),
    Shot("colonies/actions", "/beedb/colony/{colonies[kahu]}/", click=ACTIONS),
    Shot(
        "colonies/qr-label", "/beedb/colony/qr/{colonies[kahu]}/", element=".qr_label"
    ),
    Shot(
        "colonies/add-choose",
        "/beedb/colony/add/{apiaries[home]}/0/",
        clip=(0, 0, 1280, 260),
    ),
    Shot("colonies/add-swarm", "/beedb/colony/add/{apiaries[home]}/1/", fullPage=True),
    Shot("colonies/edit", "/beedb/colony/modify/{colonies[kahu]}/"),
    Shot("colonies/move-choose", "/beedb/colony/moveChoose/{colonies[kahu]}/"),
    Shot(
        "colonies/move-confirm",
        "/beedb/colony/moveSelect/{colonies[kahu]}/{apiaries[hill]}/",
    ),
    Shot("colonies/split", "/beedb/colony/split/{colonies[kahu]}/"),
    Shot("colonies/combine", "/beedb/colony/combine/{colonies[kahu]}/"),
    Shot(
        "colonies/combine-confirm",
        "/beedb/colony/combine1/{colonies[kahu]}/{colonies[tui]}/",
    ),
    Shot("colonies/sell", "/beedb/colony/transfer/{colonies[kahu]}/", fullPage=True),
    Shot("colonies/swarmed", "/beedb/colony/swarmed/{colonies[kahu]}/"),
    Shot("colonies/dead", "/beedb/colony/dead/{colonies[kahu]}/"),
    Shot(
        "colonies/dead-actions",
        "/beedb/colony/{colonies[miro]}/",
        click=ACTIONS,
        clip=(0, 0, 1280, 400),
    ),
    # Inspections
    Shot(
        "inspections/detail",
        "/beedb/inspection/{inspections[kahu]}/",
        fullPage=True,
    ),
    Shot(
        "inspections/actions",
        "/beedb/inspection/{inspections[kahu]}/",
        click=ACTIONS,
        clip=(0, 0, 1280, 400),
    ),
    Shot("inspections/add", "/beedb/inspection/add/{colonies[kahu]}/", fullPage=True),
    Shot(
        "inspections/add-phone",
        "/beedb/inspection/add/{colonies[kahu]}/",
        phone=True,
    ),
    Shot(
        "inspections/summary",
        "/beedb/inspection/summary/{inspections[kahu]}/",
        fullPage=True,
    ),
    Shot(
        "inspections/edit",
        "/beedb/inspection/modify/{inspections[kahu]}/",
        fullPage=True,
    ),
    Shot("inspections/delete", "/beedb/inspection/del/{inspections[kahu]}/"),
    Shot(
        "inspections/photos",
        "/beedb/inspection/photoAdd/{inspections[kahu]}/?from=summary",
    ),
    Shot("inspections/preferences", "/beedb/inspectPrefDetail/"),
    # Varroa treatments
    Shot("treatments/detail", "/beedb/treatment/{treatments[dueOut]}/"),
    Shot("treatments/detail-done", "/beedb/treatment/{treatments[done]}/"),
    Shot(
        "treatments/colony",
        "/beedb/colony/{colonies[kowhai]}/",
        element="#col_diary",
    ),
    Shot(
        "treatments/badge",
        "/beedb/apiary/{apiaries[hill]}/",
        element="#ap_colonies",
    ),
    Shot("treatments/add", "/beedb/treatment/add/{colonies[kahu]}/", fullPage=True),
    Shot(
        "treatments/edit",
        "/beedb/treatment/modify/{treatments[dueOut]}/",
        fullPage=True,
    ),
    Shot("treatments/remove", "/beedb/treatment/complete/{treatments[dueOut]}/"),
    # Reminders
    # Honey extraction (card 337)
    Shot(
        "honey/apiary-add", "/beedb/apiary/extraction/{apiaries[home]}/", fullPage=True
    ),
    Shot(
        "honey/apiary-add-weighed",
        "/beedb/apiary/extraction/{apiaries[hill]}/",
        click="#id_perColony",
        fullPage=True,
    ),
    Shot("honey/colony-add", "/beedb/colony/extraction/{colonies[kahu]}/"),
    Shot("honey/detail", "/beedb/extraction/{extractions[hill]}/"),
    Shot("honey/apiary", "/beedb/apiary/{apiaries[home]}/", element="#ap_honey"),
    Shot("honey/colony", "/beedb/colony/{colonies[kahu]}/", element="#col_honey"),
    Shot("reminders/detail", "/beedb/diary/{diaries[overdue]}/"),
    Shot("reminders/add", "/beedb/colony/adddiary/{colonies[kahu]}/"),
    Shot(
        "reminders/apiary",
        "/beedb/apiary/{apiaries[home]}/",
        element="#ap_reminders",
    ),
    Shot("reminders/add-apiary", "/beedb/apiary/adddiary/{apiaries[home]}/"),
    Shot(
        "reminders/colony",
        "/beedb/colony/{colonies[rata]}/",
        element="#col_diary",
    ),
    Shot(
        "reminders/badge",
        "/beedb/apiary/{apiaries[home]}/",
        element="#ap_colonies",
    ),
    Shot("reminders/edit", "/beedb/diary/modify/{diaries[upcoming]}/"),
    Shot("reminders/complete", "/beedb/diary/complete/{diaries[overdue]}/"),
    Shot(
        "reminders/email",
        ".emails/reminder.html",
        local=True,
        clip=(0, 0, 1280, 260),
    ),
    # Reports
    Shot("reports/menu", "/beedb/reports/"),
    # Queens (card 924)
    Shot("queens/preferences", "/beedb/queenPrefDetail/"),
    Shot("queens/list", "/beedb/queens/"),
    Shot("queens/add", "/beedb/queen/add/", fullPage=True),
    Shot("queens/detail", "/beedb/queen/{queens[aroha]}/", fullPage=True),
    Shot("queens/colony", "/beedb/colony/{colonies[rata]}/", element="#col_detail"),
    Shot("queens/introduce", "/beedb/colony/queen/{colonies[rata]}/", fullPage=True),
    Shot(
        "queens/report", "/beedb/colReport/{colonies[rata]}/3", element="#report_queens"
    ),
    Shot("reports/colony-choose", "/beedb/colReportChoose/", fullPage=True),
    Shot("reports/colony", "/beedb/colReport/{colonies[kahu]}/3", fullPage=True),
    Shot("reports/apiary-choose", "/beedb/apReportChoose/", fullPage=True),
    Shot("reports/apiary", "/beedb/apReport/{apiaries[home]}/3", fullPage=True),
    Shot("reports/purchases-sales", "/beedb/purch/", fullPage=True),
    Shot("reports/honey", "/beedb/honeyReport/", fullPage=True),
    Shot(
        "reports/honey-season",
        "/beedb/honeyReport/{apiaries[home]}/{season}/",
        fullPage=True,
    ),
    # Other features: profile, preferences, photos, weekly email
    Shot("other/profile", "/beedb/profile/"),
    Shot("other/profile-edit", "/beedb/profileMod/"),
    Shot("other/inspect-prefs", "/beedb/inspectPrefDetail/"),
    Shot("other/comms-prefs", "/beedb/commsPrefDetail/"),
    Shot("other/api-access", "/beedb/apiAccess/"),
    Shot(
        "other/weekly-email", ".emails/weekly-summary.html", local=True, fullPage=True
    ),
    Shot("other/photo-add-apiary", "/beedb/apiary/photoAdd/{apiaries[home]}/"),
    Shot("other/photo-add-colony", "/beedb/colony/photoAdd/{colonies[kahu]}"),
    Shot(
        "other/colony-photos",
        "/beedb/colony/{colonies[kahu]}/",
        element="#col_pictures",
    ),
    Shot("other/photo-edit", "/beedb/picture/edit/{pictures[colony]}/"),
    Shot("other/photo-delete", "/beedb/picture/delete/{pictures[colony]}/"),
    # Feedback
    Shot("feedback/list", "/beedb/fbIndex/"),
    Shot("feedback/add", "/beedb/fbAdd/"),
    Shot("feedback/view", "/beedb/fbView/{feedback}"),
    Shot(
        "feedback/reply-email",
        ".emails/feedback-reply.html",
        local=True,
        clip=(0, 0, 1280, 400),
    ),
]


def _take(page, shot, ids, base):
    if shot.local:
        url = (Path(__file__).parent / shot.url).resolve().as_uri()
    else:
        url = base + shot.url.format(**ids)
    page.goto(url, wait_until="networkidle")
    for selector, text in (shot.fill or {}).items():
        page.fill(selector, text)
    if shot.click:
        page.click(shot.click)
        page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)  # menus open and map tiles settle
    root = STATIC_IMG if shot.name.startswith("landing/") else OUT
    path = root / f"{shot.name}.{'jpg' if shot.jpeg else 'png'}"
    path.parent.mkdir(parents=True, exist_ok=True)
    opts = {"path": path, "quality": 80} if shot.jpeg else {"path": path}
    if shot.element:
        page.locator(shot.element).screenshot(**opts)
    elif shot.clip:
        x, y, w, h = shot.clip
        page.screenshot(clip={"x": x, "y": y, "width": w, "height": h}, **opts)
    elif shot.fullPage:
        page.screenshot(full_page=True, **opts)
    else:
        # Trim the empty space below the page footer on short pages.
        footer = page.locator("table.bd_footer")
        box = footer.bounding_box() if footer.count() else None
        height = (
            VIEWPORT["height"]
            if shot.phone or not box
            else box["y"] + box["height"] + 10
        )
        width = page.viewport_size["width"]
        clip = {
            "x": 0,
            "y": 0,
            "width": width,
            "height": min(height, page.viewport_size["height"]),
        }
        page.screenshot(clip=clip, **opts)
    print(f"  {path.relative_to(OUT.parents[1])}")


def main(filters):
    base = os.environ["BASE_URL"].rstrip("/")
    ids = json.loads(Path(os.environ["DEMO_JSON"]).read_text())
    shots = [s for s in SHOTS if not filters or any(f in s.name for f in filters)]
    if not shots:
        sys.exit(f"No screenshots match {filters}")

    with sync_playwright() as p:
        # The date box shows dates in the browser's own language, which
        # Chromium takes from LANG, not from the page or context locale:
        # en_NZ gives 30/12/2026 rather than the US 12/30/2026 (card 941).
        browser = p.chromium.launch(
            args=["--lang=en-NZ"], env={**os.environ, "LANG": "en_NZ.UTF-8"}
        )
        cookie = {
            "name": ids["sessionCookie"],
            "value": ids["session"],
            "domain": urlparse(base).hostname,
            "path": "/",
        }
        # (signed in?, phone?) -> browser context
        contexts = {}
        for signedIn in (True, False):
            for phone in (True, False):
                ctx = browser.new_context(
                    locale="en-NZ",
                    **(PHONE if phone else {"viewport": VIEWPORT}),
                )
                if signedIn:
                    ctx.add_cookies([cookie])
                # Keep screenshot runs out of the site's visitor statistics.
                ctx.route("**/webstat.west.net.nz/**", lambda route: route.abort())
                contexts[signedIn, phone] = ctx

        print(f"Taking {len(shots)} screenshot(s) from {base}:")
        for shot in shots:
            page = contexts[not shot.anonymous, shot.phone].new_page()
            _take(page, shot, ids, base)
            if not shot.anonymous and "/login" in page.url:
                sys.exit("Not signed in: the demo session was refused.")
            page.close()
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:])
