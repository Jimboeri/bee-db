# Developers guide

How bee-db is built, tested and documented.

| Guide | Covers |
|---|---|
| [Testing guide](testing.md) | Running the tests, coverage and lint; how to write tests; the permission rules every page must follow |
| [API guide](api-guide.md) | The REST endpoints under `/beedb/api/` |
| [Shared helpers](utilities.md) | `utils.py`: `usrCheck`, `isAppAdmin`, `@staff_required`, `sizeChoices` |
| [Updating screenshots](screenshots.md) | The demo beekeeper (`manage.py demo_data`) and retaking the user guide's screenshots (`tools/screenshots/take.sh`) |
| [Data model](../erd.md) | Diagram of the tables and how they link |
| [Tips & tricks](tipstricks.md) | Odds and ends |

The overall design (the two processes, models, views and URLs) is
described in `architecture.md` at the top of the repository.

## Where things are

| Path | What |
|---|---|
| `bee/beedb/` | The Django app: models, views, forms, templates, `background.py` |
| `bee/beedb/test/` | Tests (see the [testing guide](testing.md)) |
| `bee/beedb/management/commands/` | `manage.py` commands: `demo_data`, `make_thumbnails` |
| `docs/` | This documentation site (MkDocs Material) |
| `docs/img/<topic>/` | User guide screenshots, made by `tools/screenshots/take.sh` |
| `tools/screenshots/` | The screenshot tool: `take.sh`, `shots.py` and its Dockerfile |

## Static files

CSS, JavaScript and images live in `bee/beedb/static/beedb/`. In
production the web container runs `collectstatic --noinput --clear` when it
starts, which copies them (with Django admin's and DRF's) into
`bee/static/`, and WhiteNoise serves them from there. `bee/static/` is
build output: it is in `.gitignore` and `.dockerignore`, so never commit it.
A committed copy is never replaced, because collectstatic skips files that
don't look older, so prod kept serving old copies of `style.css` and
`basic.js` for months (card 950). `test_static_files` checks for this.

Page templates carry no CSS of their own: put new rules in `style.css`
(or `theme.css` for Bootstrap's colours and type), not in a `<style>`
block or a page's `{% block %}`. Only the printed QR label page (`colQR.html`)
and the emails keep their own, and `test_inline_styles` checks this
(card 963).

## Page titles

Every page starts with one title, in the same style (card 956):

```html
<h1 class="bd-page-title">Add a varroa treatment</h1>
<p class="bd-page-subtitle">Home Orchard &middot; Kahu</p>
```

The grey line under the title is optional; use it to say what the page is
about (the apiary, the colony, a date), rather than putting that in the
title. Sections of the page take `<h4>`. The styles are in `style.css`, and
`test_page_titles` checks that every page has exactly one title.

## Detail pages

The pages that show one thing (an inspection, treatment, reminder, queen,
honey extraction, colony or apiary) share one layout (card 964):

```html
<div class="bd-detail-page">
  <div class="bd-detail-header">
    <h1 class="bd-page-title">Treatment details</h1>
    <div class="btn-group">...the page's actions...</div>
  </div>
  <div class="bd_content_block">
    <dl class="bd-facts">
      <dt>Colony</dt><dd>Kowhai</dd>
    </dl>
  </div>
  <div class="bd_content_block">
    <h4>Inspections in the last year</h4>
    <ul class="bd-rows">
      <li><a class="bd-row-lead" href="...">Sat 19/12/2026</a> <span>...</span></li>
    </ul>
  </div>
</div>
```

The column is no wider than the forms, labels sit beside their values (above
them on a phone), and a `<div>` round a `dt`/`dd` pair can carry an id.
`test_detail_pages` checks every detail page uses it.

## Buttons

Every button takes its colour from what it does (card 960):

| What it does | Class | Examples |
|---|---|---|
| The main action on the page | `btn btn-primary` | Save, Submit, Add apiary, Yes, combine, Done |
| Any other action | `btn btn-warning` | Edit, Update, Inspect, the Actions menus |
| Go back or cancel | `btn btn-outline-secondary` | Cancel, Back, Back to reports, Colony |
| Delete or remove | `btn btn-outline-danger` | Delete, Remove treatment |
| Confirm a deletion | `btn btn-danger` | Confirm deletion |

Don't use `btn-info`, `btn-success`, a `btn-link` inside an outline, or
`btn-outline-warning`: amber text on the cream background is unreadable
(about 1.5:1). `test_buttons` checks the rule.

## Report pages

The apiary and colony reports set the layout for every report (card 958):

- the title, with the subject and the period under it:
  `Kahu · Home Orchard · Last 6 months, since 14 Jun 2026`.
  `views.reportPeriod(duration)` gives the start date and that wording;
- one `<section id="report_…">` per part of the report, each with an `<h4>`;
- tables are `table table-sm` inside `table-responsive`;
- lists of events are Bootstrap rows (`row g-2`), with the date and type in a
  narrow first column that sits on its own line on a phone. Details stay
  visible on a phone, in small text. An inspection's photos show as 60px
  thumbnails under its notes (prefetch them: `prefetch_related("picture_set")`);
- `{% include "beedb/_reportBack.html" %}` at the end, for the
  "Back to reports" button.

`test_report_layout` checks both reports follow it.

Write new layout in plain Bootstrap 5. `theme.css` sets only the site's
colours (cream, the menu bar's grey, brown links and highlight, amber, the
blue main action) as Bootstrap 5 variables (card 961); spacing, gutters,
tables, alerts and forms are Bootstrap 5's own, so classes work as
documented.

## The user guide at /docs/

The user guide is also served by the app at `/docs/` (card 952), so it
always matches the running version. That copy has the user guide only:
`mkdocs-app.yml` builds `mkdocs.yml` without `dev/` and `erd.md`, and has
its own copy of the user guide's `nav`, so add a new user page to both
files (`test_docs` checks they match). This full site, with the developer
notes, stays on GitHub Pages, where a banner points readers to the main
copy and to the app (card 953). User pages must link to developer pages
with their full GitHub Pages address, as the app's copy doesn't have them.

The web image builds it in its first stage, with
[Zensical](https://zensical.org/) (`zensical build --strict --config-file mkdocs-app.yml`), into
`bee/public/docs/`; WhiteNoise serves `bee/public/` from the site root
(`WHITENOISE_ROOT`), with `index.html` for each folder. The app's
**Help** menu item, the front page and the sign-in pages link to it, each
in a new tab (`target="_blank" rel="noopener"`, card 966);
`test_every_guide_link_opens_a_new_tab` checks every link into the guide.

In dev the guide isn't built, so `/docs/` sends you to the same page on
GitHub Pages. To try the real thing, build it (it is ignored by git):

```bash
docker run --rm --user "$(id -u):$(id -g)" -v $PWD:/docs zensical/zensical:0.1.8 build --strict -f mkdocs-app.yml && rm -rf bee/public/docs && mkdir -p bee/public && mv site bee/public/docs
```

Delete `bee/public/` to go back to the GitHub Pages link.

## HTTPS and production settings

In production (`DJANGO_DEBUG` off), Traefik serves the site over HTTPS and
passes requests to gunicorn over plain HTTP, saying the original request
was HTTPS in the `X-Forwarded-Proto` header. `settings.py` (card 932) then
turns on:

| Setting | Production | Environment variable to override |
|---|---|---|
| `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | On: cookies only go over HTTPS | `DJANGO_SESSION_COOKIE_SECURE`, `DJANGO_CSRF_COOKIE_SECURE` |
| `SECURE_SSL_REDIRECT` | On: `http://` redirects to `https://` | `DJANGO_SECURE_SSL_REDIRECT` |
| `SECURE_HSTS_SECONDS` | 3600 (one hour) | `DJANGO_HSTS_SECONDS` |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | On | `DJANGO_HSTS_INCLUDE_SUBDOMAINS` |
| `SECURE_PROXY_SSL_HEADER` | Trusts `X-Forwarded-Proto: https` | |

- With `DJANGO_DEBUG=true` (the dev stack) they are all off, so
  `http://localhost:8005` works.
- To run production mode locally without Traefik, set
  `DJANGO_SECURE_SSL_REDIRECT=false`, or every page redirects to HTTPS.
- `manage.py test` runs with `DEBUG` off but over HTTP, so the redirect and
  HSTS are off while testing.
- **HSTS:** browsers remember it for `SECURE_HSTS_SECONDS`, and refuse
  plain HTTP to the site for that long. Once HTTPS is known to work, raise
  it to a year (`DJANGO_HSTS_SECONDS=31536000`). Don't turn HTTPS off while
  it's in force.
- `security.W021` (HSTS preload) is silenced: preloading needs the whole
  registered domain (`west.net.nz`).
- **Trusting `X-Forwarded-Proto`** is only safe when requests come through
  Traefik. `docker-compose.yml` also publishes port 8005 on the host, so a
  request sent straight to that port could claim to be HTTPS. Keep 8005
  firewalled on the server, or stop publishing it there.
- `DJANGO_SECRET_KEY` must be long and random in production (50 or more
  characters).
- `python manage.py check --deploy` should report no issues in production;
  `test_security_settings` checks that.

## Photos and thumbnails

Each `Picture` has a `thumbnail`: a JPEG at most 600 pixels on its long
side, stored in a `thumbs/` folder next to the photo. It is made when a
photo is uploaded or replaced (`Picture.save()` calls `makeThumbnail()`)
and deleted with the photo. Pages show `picture.thumbnailUrl`, which falls
back to the full image if there is no thumbnail, and link to
`picture.img.url` for the full-size photo.

Photos stored before thumbnails existed have none. After deploying
migration `0012_picture_thumbnail`, run once:

```bash
docker compose run --rm web python manage.py make_thumbnails
```

`make_thumbnails --all` remakes every thumbnail, e.g. after changing
`THUMBNAIL_MAX` in `models.py`.

## Documentation

The docs are built with [Zensical](https://zensical.org/), the successor
to Material for MkDocs (card 954). It reads `mkdocs.yml` as it is. The
version is pinned (it is before 1.0) in the Dockerfile's docs stage and in
`.github/workflows/deploy-mkdocs.yml`; change both together.

The docs are published to GitHub Pages when master changes. Check them
before committing; broken links and anchors fail the build, and
`test_docs` fails if a page is missing from the menu. The build goes into
`site/`, which git ignores:

```bash
docker run --rm --user "$(id -u):$(id -g)" -v $PWD:/docs zensical/zensical:0.1.8 build --strict
docker run --rm --user "$(id -u):$(id -g)" -v $PWD:/docs zensical/zensical:0.1.8 build --strict -f mkdocs-app.yml
```

New pages must be added to `nav:` in `mkdocs.yml`. User guide screenshots
come only from the demo beekeeper; see [Updating screenshots](screenshots.md).
