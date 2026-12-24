# Updating screenshots

The user guide's screenshots are taken automatically from the running dev
site, signed in as a **demo beekeeper** with made-up data. Run one command
after changing a page, and every screenshot is retaken the same way.

!!! warning "Never use real data"
    The docs are public. Only take screenshots as the demo beekeeper. Don't
    add screenshots taken by hand from your own account.

## Taking the screenshots

With the dev stack running (`docker compose up`, site on
`http://localhost:8005`):

```bash
# Every screenshot
tools/screenshots/take.sh

# Only some: any part of the name
tools/screenshots/take.sh apiaries/
tools/screenshots/take.sh colonies/detail inspections/
```

Screenshots are saved as `docs/img/<topic>/<name>.png` (or `.jpg`, see
below), replacing the old ones. Check them with `git diff --stat docs/img`, look at any that changed,
and commit them with the page change.

The exception is shots named `landing/...`: they are the pictures on the
site's front page (card 951), so they go to
`bee/beedb/static/beedb/landing/` with the app's static files. Run
`tools/screenshots/take.sh landing/` to retake them.

Each run:

1. Builds the `bee-db-screenshots` Docker image (headless Chromium with
   Playwright) if needed. Later runs use the cached image.
2. Rebuilds the demo beekeeper (`manage.py demo_data --session`) and signs
   them in for up to an hour.
3. Takes the screenshots in that image.
4. Signs the demo beekeeper out and deletes the session file, even if a
   step failed.

Map tiles come from Mapbox, so the computer needs internet access.

## The demo beekeeper

`bee/beedb/management/commands/demo_data.py` builds `demo@example.com`
("Sam Demo"). Every run deletes the demo beekeeper and everything they own,
then builds them again, so dates are always relative to today. No other
user's data is read or changed.

| What | Demo data |
|---|---|
| Apiaries | Home Orchard and Hilltop Farm (current, with colonies); Bush Block (current, no colonies, so it can be retired); Old Riverside (retired 100 days ago) |
| Colonies | Current: Kahu, Tui, Rata, Kowhai, Pohutukawa. Also Miro (dead), Nikau (combined), Matai (sold) |
| History | Colony created, bought, swarm caught, split, sold, died, combined; apiary retired |
| Inspections | 3 to 6 per current colony over the last 6 months |
| Reminders | An overdue one (Rata), an upcoming one and a completed one (Kahu) |
| Treatments | Apivar due for removal (Kowhai); a completed Bayvarol treatment (Kahu) |
| Photos | Two apiary photos, two colony photos and one inspection photo. Drawn honeycomb, unless a real photo of the same name is in `tools/screenshots/photos/` (see the README there) |
| Feedback | One feature request with a reply |
| Queens | Queen tracking is on. Aroha heads Kahu and is due for replacing; Tui raised its own queen (Aroha's daughter) after the split; Rata's swarm queen was replaced with a queen cell 12 days ago, so Rata is not queen-right and has an egg-check reminder; Hine heads Kowhai; Pohutukawa's queen came with the hive; the queens of Nikau, Miro and Matai were replaced, died and were sold with their colonies; Spare is banked. Kahu's and Kowhai's inspections record the marked queen, and one Kahu inspection found swarm cells |

So that the badges appear in screenshots, Rata shows *Overdue reminder* and
Kowhai shows *Treatment needs removal*.

The demo beekeeper:

- has **no usable password**, so nobody can sign in as them. Screenshot
  runs use a session made by the command instead.
- never gets email: the weekly summary and inspection reminders are off,
  and overdue reminders are marked as already sent.
- has apiaries in regional-park bush, so no map points at someone's home.
- uses the existing *Apivar* and *Bayvarol* treatment types, adding them
  only if they don't exist.

Other options:

```bash
docker compose run --rm web python manage.py demo_data                 # rebuild only
docker compose run --rm web python manage.py demo_data --end-sessions  # sign out
docker compose run --rm web python manage.py demo_data --delete        # remove
```

## Adding a screenshot

Add a `Shot` to `SHOTS` in `tools/screenshots/shots.py`:

```python
SHOTS = [
    ...,
    Shot("colonies/split", "/beedb/colony/split/{colonies[kahu]}/", fullPage=True),
]
```

| Field | Meaning |
|---|---|
| `name` | File under `docs/img/`, without `.png`. Start with the topic folder |
| `url` | Page address. `{apiaries[home]}`, `{colonies[kahu]}`, `{inspections[kahu]}`, `{diaries[overdue]}`, `{treatments[dueOut]}`, `{pictures[colony]}`, `{queens[aroha]}` and `{feedback}` are replaced by the demo record's id |
| `anonymous` | Take it signed out, for the sign-in and sign-up pages |
| `click` | CSS selector to click first, e.g. `ACTIONS` opens a page's Actions menu |
| `element` | CSS selector: capture only that part of the page |
| `fullPage` | Capture the whole page. Otherwise the 1280 × 800 window is captured, trimmed to just below the page footer |
| `fill` | `{CSS selector: text}` typed into a form before `click`, e.g. a wrong password to show the error |
| `local` | `url` is a file under `tools/screenshots/`, e.g. `.emails/activation.html` (see below) |
| `clip` | `(x, y, width, height)`: capture only that area of the window, e.g. the page header |
| `phone` | Take it on a phone-sized screen (390 × 844, drawn at double size) |
| `jpeg` | Save as `.jpg`. Use it for pages with a satellite map: a quarter of the PNG size or less |

The `url` can also use `{activatePath}` and `{resetPath}`: the links from
the demo beekeeper's sign-up and password-reset emails. Opening them
changes nothing (the account is already active; the reset page only shows
the form). `take.sh` also writes the emails bee-db sends as HTML files in
`tools/screenshots/.emails/` (`demo_data --emails`), so they can be
screenshotted with `local=True`. Both are deleted after the run.

If the page needs data the demo beekeeper doesn't have, add it in
`demo_data.py` and return its id from `_build()`. `test_demo_data.py`
checks the command; run it after changing the data.

Then use the screenshot in a user guide page:

```markdown
![The colony page](../img/colonies/detail.png)
```
