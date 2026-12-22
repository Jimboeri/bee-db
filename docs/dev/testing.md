# Testing guide

How to run the tests, and how to write new ones so they match the rest of
the suite.

All commands run from the repository root. The test database is
PostgreSQL 16, the same as production; there is no SQLite option.

## Running the tests

The `web` container runs any command you give it (see `web-entrypoint.sh`),
so tests run through Docker Compose:

```bash
# Everything
docker compose run --rm web python manage.py test --noinput

# One file, one class, or one test
docker compose run --rm web python manage.py test beedb.test.test_workflow
docker compose run --rm web python manage.py test beedb.test.test_workflow.BeekeeperWorkflowTests
docker compose run --rm web python manage.py test beedb.test.test_workflow.BeekeeperWorkflowTests.test_full_journey
```

`--noinput` stops Django asking whether to delete a test database left
over from an interrupted run.

The GitHub workflow `run-tests.yml` runs the same suite on every push,
against a Postgres 16 service and Python 3.14, the same versions as the
Docker images. When you upgrade Python or Postgres, change the workflows in
`.github/workflows` too. Dependabot (`.github/dependabot.yml`) opens one pull
request a month when the GitHub Actions used there have new releases.

!!! note "Rebuild after changing requirements"
    The container uses the packages baked into the image. After editing
    `requirements.txt`, run `docker compose build web` before testing.

### Coverage

```bash
docker compose run --rm web sh -c "coverage run manage.py test --noinput && coverage report"
```

Settings live in `bee/.coveragerc`: it measures the `beedb` app, leaves
out migrations and the tests themselves, and lists the missed line numbers
for each file that is not fully covered.

### Lint and format

CI runs ruff and fails on problems. Ruff is not installed on the host, so
run the pinned version (the same one as `requirements.txt`) in a container:

```bash
docker run --rm -v $PWD:/io -w /io ghcr.io/astral-sh/ruff:0.17.6 format
docker run --rm -v $PWD:/io -w /io ghcr.io/astral-sh/ruff:0.17.6 check
```

## How the suite is set up

### Test data loaded once: `FixtureOnceRunner`

`settings.TEST_RUNNER` is `beedb.test.runner.FixtureOnceRunner`. It loads
`beedb/fixtures/fixture3.json` **once**, when the test database is created,
instead of once per test class. Do not add `fixtures = [...]` to a test
class.

Because the fixture data is shared, a test class that changes the database
sets `serialized_rollback = True`, so the fixture rows are still there for
the next class.

New tests should **create their own users and data** (see below) rather
than rely on the fixture's users. Older tests such as `test_models.py`
still look up fixture users by name.

### Where tests go and what they are called

- Tests live in `bee/beedb/test/`, one file per subject: `test_<subject>.py`.
- Start each file with a docstring saying what it covers, and the Deck card
  number when it came from a card, e.g. `"""Card 590: the main beekeeper
  journey works from start to finish."""`.
- Classes end in `Tests` (`CrossUserTests`); methods read as a sentence
  about the behaviour (`test_other_user_post_is_refused_and_nothing_changes`).
- Give test data distinctive names with a short prefix for the file, e.g.
  `XuOwnerApiary` in `test_cross_user.py`. A page check like
  `assertNotContains(resp, "XuOwnerApiary")` is then reliable.
- `tests.py` and `tests_views.py` are older files kept for their tests;
  don't add to them.
- Don't build test data with the `demo_data` command: it is for
  documentation screenshots and changes as screenshots need. Its own tests
  are in `test_demo_data.py` (see [Updating screenshots](screenshots.md)).

## Writing tests

### Users and owned data

Create everything in `setUpTestData` (runs once per class, rolled back
after). Ownership runs `User → Apiary → Colony → Inspection`, so build it
in that order:

```python
from django.contrib.auth.models import User
from django.test import TestCase

from beedb import models


class ColonyThingTests(TestCase):
    serialized_rollback = True

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user("thing_owner")
        cls.other = User.objects.create_user("thing_other")
        cls.apiary = models.Apiary.objects.create(apiaryID="ThingAp", beek=cls.owner)
        cls.colony = models.Colony.objects.create(
            apiary=cls.apiary, colonyID="ThingCol", status="C"
        )

    def setUp(self):
        self.client.force_login(self.owner)
```

- A `Profile` is created automatically for every new user. Don't create one.
- Use `force_login` unless the test is about logging in.
- **Passwords:** most tests don't need one. If a test logs in through the
  login form, generate the password when the test runs. Never write one
  into the code, because GitGuardian flags it as a leaked secret:

    ```python
    import secrets

    PASSWORD = secrets.token_urlsafe(16)
    cls.beek = User.objects.create_user("wf_beek", password=PASSWORD)
    ```

- Staff: `User.objects.create_user("x", is_staff=True)`. Superuser:
  `User.objects.create_superuser("x")`.

### Pictures and uploaded files

Send uploads to a temporary folder, so tests never write into the real
`MEDIA_ROOT`, and remove it afterwards:

```python
import shutil
import tempfile

from django.test import TestCase, override_settings

TEMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PhotoThingTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
```

Make real images with Pillow (see `_image()` in `test_photo_validation.py`).
A picture must be linked to at least one of beekeeper, apiary, colony or
inspection, or the database refuses it.

Picture files are deleted *after* the transaction commits. To test that,
wrap the action in `self.captureOnCommitCallbacks(execute=True)`.

## The permission model

Every private page follows these rules. Tests must check them for any new
page.

| Who | Can see | Can change |
|---|---|---|
| Anonymous | Only login, sign-up, logout and password-reset pages; everything else redirects to login | Nothing |
| Owner (logged-in beekeeper) | Their own apiaries, colonies, inspections, reminders, treatments, pictures, feedback | Their own data |
| Another beekeeper | Nothing of the owner's: pages show `beedb/not_authorised.html` | Nothing of the owner's |
| Staff or superuser | Any beekeeper's pages, **read-only**, by adding `?beek=<user id>`; all feedback; the app admin pages | Only their own data. Change pages refuse them even with `?beek=` |
| Normal user on an app admin page | Refused with `not_authorised.html` and HTTP 403 | Nothing |

In the code:

- Every private view has `@login_required`. App admin views use
  `@staff_required` from `utils.py`.
- Pages that change data compare the record's owner with `request.user`.
- Read-only pages call `usrCheck(request)` and compare with
  `usrInfo["procBeek"]`, so staff can view with `?beek=`.
- Pages that change data on a button click accept the change only on POST.

The helpers are described in [Shared helpers](utilities.md).

### Tests that cover new pages automatically

Three test files go through **every route** in `beedb/urls.py`, so a new
page is tested as soon as it exists:

- `test_auth_coverage.py`: anonymous users are sent to login on GET and POST;
  the owner can open every page. Pages anyone may open go in `PUBLIC_ROUTES`,
  and staff-only pages go in `STAFF_ROUTES`.
- `test_cross_user.py`: for every route with a record id, a second user's
  GET and POST are refused and the database is unchanged; staff and
  superusers can open the read-only pages with `?beek=` but change nothing.
  Read-only pages go in `ADMIN_READ_ROUTES`.
- `test_urls.py`: every route's address and view. A new route must be added
  to `ROUTES`, or `test_every_route_is_listed` fails.

So when you add a page:

1. Add it to `ROUTES` in `test_urls.py`.
2. If its URL has a new parameter name, add a value for it to `params` in
   `test_auth_coverage.py` and `test_cross_user.py`.
3. If it is read-only and staff should see it with `?beek=`, add it to
   `ADMIN_READ_ROUTES`.
4. Run the suite. A failure names the route and says which rule it breaks.

## Examples

### A view test

```python
def test_owner_sees_colony(self):
    resp = self.client.get(reverse("beedb:colDetail", args=[self.colony.id]))
    self.assertEqual(resp.status_code, 200)
    self.assertContains(resp, "ThingCol")


def test_other_user_is_refused(self):
    self.client.force_login(self.other)
    resp = self.client.post(reverse("beedb:colMod", args=[self.colony.id]), {})
    self.assertTemplateUsed(resp, "beedb/not_authorised.html")
    self.colony.refresh_from_db()
    self.assertEqual(self.colony.colonyID, "ThingCol")
```

Always check the database after a refused change, not only the response.

### A form test

Post the form and check both the errors and that nothing was saved:

```python
def test_invalid_colony_form_saves_nothing(self):
    url = reverse("beedb:colAdd", args=[self.apiary.id, 3])
    resp = self.client.post(url, {"colonyName": "", "size": 9})
    self.assertEqual(resp.status_code, 200)
    self.assertTrue(resp.context["form"].errors)
    self.assertFalse(self.apiary.colony_set.exclude(colonyID="ThingCol").exists())
```

To test a form on its own, without a view:

```python
form = forms.ColonyAddForm(data={"colonyName": "A", "size": 3})
self.assertTrue(form.is_valid(), form.errors)
```

### A workflow test

Use the real pages in order, the way a browser would, and check each
redirect. `test_workflow.py` is the full example: it logs in, adds an
apiary, a colony and a treatment, completes the treatment, sends feedback
and logs out.

```python
resp = self.client.post(reverse("beedb:apAdd"), {"apiaryID": "WfApiary"})
ap = models.Apiary.objects.get(apiaryID="WfApiary")
self.assertRedirects(resp, reverse("beedb:apDetail", args=[ap.id]))
self.assertEqual(ap.beek, self.beek)
```

## Checking that a test can fail

A new test that passes first time may not test anything. For permission
tests, temporarily remove the check from the view (for example the
`@login_required` or owner check), run the test, and confirm it fails.
Then put the check back.
