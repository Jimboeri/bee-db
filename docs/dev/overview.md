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
| `bee/beedb/management/commands/` | `manage.py` commands: `demo_data` |
| `docs/` | This documentation site (MkDocs Material) |
| `docs/img/<topic>/` | User guide screenshots, made by `tools/screenshots/take.sh` |
| `tools/screenshots/` | The screenshot tool: `take.sh`, `shots.py` and its Dockerfile |

## Documentation

The docs are published to GitHub Pages when master changes. Check them
before committing; broken links and pages missing from the menu fail the
build:

```bash
docker run --rm -v $PWD:/docs squidfunk/mkdocs-material build --strict -d /tmp/site
```

New pages must be added to `nav:` in `mkdocs.yml`. User guide screenshots
come only from the demo beekeeper; see [Updating screenshots](screenshots.md).
