# Bee-DB Django architecture

## Top-level layout

- **Project:** [bee/bee/](bee/bee/) (Django settings, root URLconf, ASGI/WSGI). `ROOT_URLCONF = "bee.urls"` mounts everything under `/beedb/`.
- **Single app:** `beedb` ([bee/beedb/](bee/beedb/)) — there is no per-feature app split. ~3,000 lines of Python across `views.py`, `forms.py`, `models.py`, `background.py`.
- **Two Python processes** share the same Postgres DB:
  1. `web` — standard Django (`runserver` or `gunicorn`), built from [Dockerfile](Dockerfile). [`HeadNoBodyMiddleware`](bee/beedb/middleware.py), first in `MIDDLEWARE`, sends no body in answer to a HEAD request (as runserver does), so Gunicorn doesn't log "sent body bytes on a no-body response" for uptime monitors (card 947).
  2. `background` — long-running script [bee/beedb/background.py](bee/beedb/background.py) bootstrapped with `django.setup()`, built from [script-dockerfile](script-dockerfile). It owns all outbound email and time-based scheduling.
- **Images:** both are `python:3.14-slim` plus pip packages, with no compilers or extra system packages; every package installs from a wheel (card 937). [.dockerignore](.dockerignore) keeps `.env`, `bee/media`, database dumps, `.git`, docs and tools out of them.

## Models ([bee/beedb/models.py](bee/beedb/models.py))

Ownership chain: `User → Apiary → Colony → Inspection`. Profile is created automatically.

| Model | Role |
|---|---|
| [Apiary](bee/beedb/models.py#L59) | Beekeeper's site; lat/long drive hemisphere-aware season detection. Status Current/Retired (`status`, `status_dt`): retired apiaries are hidden from the apiary list and map and can't receive colonies, but keep their history. `Apiary.objects.forReports(beek)` gives current apiaries plus those retired within `RETIRED_REPORT_DAYS` (365), used by the report choosers. `canRetire()` is true only when there are no current colonies. |
| [Profile](bee/beedb/models.py#L78) | Extends `User`. Holds inspection cadence per season and comms prefs. Auto-created via [`post_save` receiver](bee/beedb/models.py#L121). |
| [Colony](bee/beedb/models.py#L127) | A hive. Status: Current/Dead/Absconded/Sold/Combined. Helpers `lastInspection()`, `diaryDue()`, `diaryDueNew()`. |
| [Inspection](bee/beedb/models.py#L193) | Hive inspection with eggs/varroa/weight/disease/temper scores. [`healthScore()`](bee/beedb/models.py#L305) is the canonical hive-health formula. |
| [Diary](bee/beedb/models.py#L406) | Per-colony reminders with `dueDt`/`notifyDt`/`completed`. |
| [Treatment / TreatmentType](bee/beedb/models.py#L502-L545) | Varroa treatments with pre/post counts. |
| [Transfer](bee/beedb/models.py#L342) | Buy/sell/swarm/split/new colony event records. |
| [Audit](bee/beedb/models.py#L373) | Append-only log of colony and apiary lifecycle (codes 1–10 documented in the docstring; 9/10 = apiary retired/reinstated). |
| [Message](bee/beedb/models.py#L442) | **Outbox table** — views/signals insert rows; background process drains them. |
| [Config](bee/beedb/models.py#L432) | KV store for cross-process scheduling state (`lstDaily`, `lstWeekly`, `commsWeeklyDay`). |
| [SizeChoice](bee/beedb/models.py#L563) | DB-driven display text for Inspection counts/weight, reloaded from `sizeChoice.json` on every background restart. |
| [Feedback](bee/beedb/models.py#L454) | User-submitted bug/feature/suggestion items. |
| [Picture](bee/beedb/models.py#L592) | Image upload routed by [`user_directory()`](bee/beedb/models.py#L576) under `MEDIA_ROOT/images/<beek>/<apiary>/<colony>/...`. Upload forms marked `data-shrink-photos` are shrunk in the browser first by [photoShrink.js](bee/beedb/static/beedb/photoShrink.js) (JPEG/WebP/HEIC over 500 KB → max 2000 px, JPEG 85%, upright; falls back to the original file), card 775. |

## Views (43 view functions, all FBV)

Split across four modules — no class-based views, no DRF ViewSets.

- **[views.py](bee/beedb/views.py) (1196 lines)** — CRUD for apiary/colony/inspection/diary/treatment, plus colony lifecycle workflows (split, combine across two steps `colCombine1`→`colCombine2`, transfer, move between apiaries, mark dead), reports (`colReport`, `apReport`, `purchSales`), and auth (`signup` + `activate_account` with token-based email activation).
  Adding an inspection (`inspectAdd`) saves only the inspection, then goes to `inspectSummary`, a phone-first page with buttons to add a treatment, reminder or photo or edit the inspection (card 772). `treatmentAdd` and `colDiaryAdd` take `?ins=<id>` (ignored unless it is that colony's inspection) to return there, and `treatmentAdd` then pre-fills the insert date and "before" varroa from the inspection; `inspectPhotoAdd` and `inspectMod` take `?from=summary`. The summary also lists the colony's treatments still in place and open reminders; `treatComplete` and `colDiaryComplete` take `?ins=<id>` too, and `treatComplete` then uses the inspection's date and varroa as the removal date and "after" count (card 773). `inspectPhotoAdd` uses `InspectionPhotosForm`: up to `INSPECTION_PHOTOS_MAX` (10) photos per upload through `MultipleImageField` (each file gets the usual image checks; any error names the file and nothing is saved), `accept="image/*"` so phones offer the camera, and an optional title (default: colony and inspection date). The summary lists the inspection's photos with Edit/Delete (`?next=` back to the summary) (card 774).
- **[profile.py](bee/beedb/profile.py)** — profile, inspection prefs, comms prefs (3× detail/mod pairs). Changing the email address (card 778) emails a signed link (`confirmEmail`, 3 days) to the new address (`Message.toEmail`) and a notice to the old one; clicking it sets `User.email`, and `User.username` (the sign-in name) too when that is an email address, as sign-up makes it (`signInFollowsEmail`); a plain admin name like `jim` is left alone.
- **[adminViews.py](bee/beedb/adminViews.py)** — `admin_menu`, `admBeekeepers` (custom admin pages distinct from Django admin).
- **[apiViews.py](bee/beedb/apiViews.py)** — DRF `@api_view` functions for `TreatmentType` lookups (list, by id, by name). Auth-gated by `request.user.is_authenticated` rather than DRF permission classes.

## URL structure

Everything is under `/beedb/` ([bee/beedb/urls.py](bee/beedb/urls.py)), grouped:

```
/beedb/                            index
/beedb/apiary/{add,modify/<id>,<id>,photoAdd/<id>,retire/<id>,reinstate/<id>}
/beedb/colony/{add,modify,<id>,moveChoose,moveSelect,transfer,split,combine,combine1,combine2,dead,adddiary,photoAdd}
/beedb/inspection/{add,modify,del,summary,<id>}
/beedb/diary/{<id>,modify,complete}
/beedb/treatment/{add,<id>,modify,complete}
/beedb/profile/, /beedb/inspectPref{Detail,Mod}/, /beedb/commsPref{Detail,Mod}/, /beedb/passwordMod/
/beedb/reports/, /beedb/purch/, /beedb/{col,ap}Report{,Choose}/
/beedb/fb{Index,Add,View,Mod}/     feedback
/beedb/adminIndex/, /beedb/adminBeekeepers/
/beedb/login,signup,logout,activate,password-reset/...
/beedb/api/treatmentType/{,/view/<id>,/viewByName/}
/admin/                            Django admin (root URLconf)
```

Auth uses Django's built-in `auth_views.PasswordChangeView`/`PasswordResetView` family rebound to custom templates under `templates/accounts/`. `PasswordResetView` uses [`MessagePasswordResetForm`](bee/beedb/forms.py), which queues the reset email as a `Message` instead of sending it over SMTP from the web process (the web container has no SMTP settings). Sign-up (`CustomUserCreationForm`) applies `AUTH_PASSWORD_VALIDATORS`, like changing or resetting a password.

## Management commands ([bee/beedb/management/commands/](bee/beedb/management/commands/))

- **`demo_data`** — builds the demo beekeeper `demo@example.com` with made-up apiaries, colonies, history, inspections, reminders, treatments, photos and feedback, for documentation screenshots. Deletes and rebuilds only that user on every run (dates relative to today); no usable password and no emails. `--session FILE` writes a one-hour login session plus record ids as JSON, `--end-sessions` signs out, `--delete` removes it. See [docs/dev/screenshots.md](docs/dev/screenshots.md).

## Forms

26 form classes in [forms.py](bee/beedb/forms.py) — mix of `ModelForm` (most CRUD) and plain `Form` (multi-step flows like `ColonyAddForm`, `SwarmForm`, `PurchaseForm`, `InspectionOptionsForm`, and report parameter pickers). `CustomUserCreationForm` is a hand-rolled signup form (not Django's built-in).

## Background process ([background.py](bee/beedb/background.py))

A single `while True` loop; each pass is [`runOnce(state)`](bee/beedb/background.py), run through `runSafely()`:

1. Every second: drain unprocessed `Message` rows via `sendMessage()`, which builds an Apprise `mailtos://` URL from the `SMTP_*` settings. It never raises: a bad setting (e.g. blank `SMTP_USER`) or an Apprise error counts as a failed attempt (logged without the password), retried after `MESSAGE_RETRY_BACKOFF_SECONDS` and given up after `MESSAGE_MAX_ATTEMPTS`, so one bad message can't crash-loop the process.
2. Every 15 seconds: call [`checkIfWeeklyReminders()`](bee/beedb/background.py#L366) (gated on `Config.commsWeeklyDay` + `lstWeekly`).
3. On hour rollover: [`procHourlyDiary()`](bee/beedb/background.py#L239) — emails each user whose colonies have newly-overdue diary entries, then stamps `Diary.notifyDt`.
4. On startup: [`check_config()`](bee/beedb/background.py#L63) seeds Config keys, [`loadSizeChoices()`](bee/beedb/background.py#L96) upserts from `sizeChoice.json`.

**Losing the database** (card 770): the process keeps one connection for its whole life, so a Postgres restart used to raise an uncaught `OperationalError` and kill it. `runSafely()` now catches `OperationalError`/`InterfaceError` from the startup work and from each pass, logs one line, closes the broken connection (Django opens a new one on the next query) and tries again after `DB_RETRY_SECONDS`. Any other exception still stops the process, so real bugs aren't hidden. The hourly diary job is only marked done for the hour once it has finished, so a pass that fails part way through runs it again.

Hemisphere logic lives in [`seasonCheck(latitude, dt)`](bee/beedb/background.py#L167) — used by [`currentInspectionCycle()`](bee/beedb/background.py#L206) which picks the user's first current apiary's latitude to choose between `inspectPeriod{Spring,Summer,Autumn,Winter}` from their `Profile`.

## Third-party integrations

| Package | Purpose |
|---|---|
| **Django 6.1** | The web framework (requirements.txt and background-requirements.txt; card 942). 6.1 gets security fixes only until about December 2027, so move to Django 6.2 LTS (due April 2027, supported to 2030) before then. |
| **Apprise** | Outbound email transport in `background.py` (the only sender). It reads the `SMTP_*` environment variables itself; there are no Django `EMAIL_*` settings, because Django's mail is never used (card 942). |
| **Django REST Framework** + `authtoken` | The `/beedb/api/treatmentType/` endpoints. |
| **geopy** | Imported in `views.py` (`geopy.distance.distance`) — used for proximity/distance between apiaries. |
| **Pillow** | Image storage via `Picture.img = ImageField(...)`. |
| **psycopg 3** | Postgres driver (binary wheel); production keeps connections for 60 s (`CONN_MAX_AGE`) (no SQLite fallback — CI also runs against Postgres 16). |
| **Bootstrap 5.3.9** | Page layout and menus (the Bootstrap bundle includes Popper), from a CDN with integrity hashes (`webbase.html`). [theme.css](bee/beedb/static/beedb/theme.css), loaded straight after Bootstrap, sets the site's colours as Bootstrap 5 variables (card 961); spacing, tables and forms are Bootstrap 5's own. No jQuery. Dates use the browser's own date box, `NativeDateInput` in [widgets.py](bee/beedb/widgets.py) (`type="date"`, always written YYYY-MM-DD) (card 941). W3.CSS 4.15 is served from `static/beedb/w3.css` for the report pages. |
| **Matomo** | `MATOMO_SITE_ID` injected into every template by [`beedb.context_processors.global_settings`](bee/beedb/context_processors.py). |
| **ruff** | Linter + formatter; CI auto-commits fixes via `lint.yml`. |
| **MkDocs (material)** | Docs site in [docs/](docs/), deployed to GitHub Pages by `deploy-mkdocs.yml`. |
| **Playwright** (dev only) | Headless Chromium for the user-guide screenshots ([tools/screenshots/](tools/screenshots/)). Runs in its own Docker image, not in the app containers. |

## Testing

`TEST_RUNNER = "beedb.test.runner.FixtureOnceRunner"` — a `DiscoverRunner` subclass that **pre-loads `fixture3.json` once per test DB** rather than per-class. Tests under [bee/beedb/test/](bee/beedb/test/) assume fixture users (e.g. `rod@west.net.nz`) exist and use `serialized_rollback = True` with `setUpTestData`. CI ([.github/workflows/run-tests.yml](.github/workflows/run-tests.yml)) spins up a Postgres 16 service container and runs `migrate` + `test`.

## Documentation tooling

User-guide screenshots are generated, not taken by hand. [tools/screenshots/take.sh](tools/screenshots/take.sh) builds a Playwright image, runs `manage.py demo_data --session`, then [shots.py](tools/screenshots/shots.py) signs in with that session cookie against the dev site (`localhost:8005`, host network) and saves each `Shot` to `docs/img/<topic>/`. The session is removed afterwards. Matomo requests are blocked so runs don't count as visits.

## Notable architectural traits

- **Outbox pattern via `Message` table** — the web tier never touches SMTP; the only way to send is to insert a row.
- **Cross-process scheduling via DB** — no Celery, no cron. The `Config` table is the lock + last-run state.
- **Hemisphere-aware everywhere** — season logic guards against northern-hemisphere assumptions (default tz is `Pacific/Auckland`).
- **Function-based views only**, including the API — no CBV, no DRF ViewSets/Routers, no serializer-driven URL generation.
- **Single Django app** holds the whole domain — splits are by file (`views.py`, `adminViews.py`, `apiViews.py`, `profile.py`) rather than by app.
