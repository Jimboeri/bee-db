# Shared helpers (`utils.py`)

`bee/beedb/utils.py` holds small helpers used by the views and forms. Their
tests are in `bee/beedb/test/test_utils.py`.

| Helper | Use it for |
|---|---|
| [`usrCheck(request)`](#usrcheck) | Read-only pages: whose data to show |
| [`isAppAdmin(user)`](#isappadmin) | Is this user staff or a superuser? |
| [`@staff_required`](#staff_required) | Protecting app admin pages |
| [`sizeChoices(size, type)`](#sizechoices) | Inspection numbers/weight choices |
| [`localMidnight(day)`](#localmidnight) | Saving a form date in a `DateTimeField` |

## usrCheck

```python
usrInfo = usrCheck(request)
```

Works out whose data a **read-only** page should show. Normally that is the
logged-in user. Staff and superusers can add `?beek=<user id>` to a page's
address to look at another beekeeper's data, without being able to change
it. The beekeeper list in the app admin pages links to each beekeeper this
way.

It returns a dict:

| Key | Holds |
|---|---|
| `procBeek` | The user whose data to show |
| `getParams` | `"?beek=<id>"` while viewing someone else, otherwise `""` |
| `isOwner` | `True` when the page shows the logged-in user's own data |

`?beek=` is ignored when:

- the user is not staff or a superuser
- the value is not a whole number (e.g. `?beek=abc`)
- no user has that id
- it names the logged-in user (they are simply viewing their own data)

### In a view

```python
@login_required
def colDetail(request, col_ref):
    usrInfo = usrCheck(request)
    col = get_object_or_404(Colony, pk=col_ref)
    if col.apiary.beek != usrInfo["procBeek"]:
        return render(request, "beedb/not_authorised.html")
    ...
    context["usrInfo"] = usrInfo
```

### In a template

Add `getParams` to links so an admin stays on the same beekeeper, and use
`isOwner` to hide buttons that change data:

```html
<a href="{% url 'beedb:treatDetail' t.id %}{{ usrInfo.getParams }}">...</a>

{% if usrInfo.isOwner %}
  <a href="{% url 'beedb:colMod' col.id %}">Edit</a>
{% endif %}
```

!!! warning "Only for pages that show data"
    Pages that **change** data must compare the owner with `request.user`,
    never with `procBeek`. Otherwise `?beek=` would let an admin change
    another beekeeper's records. `test_cross_user.py` checks this for every
    page.

## isAppAdmin

```python
if isAppAdmin(request.user):
    ...
```

`True` for staff and superusers; `False` for everyone else, including
anonymous users. It is the one place that decides who counts as an app
admin. `usrCheck`, `@staff_required` and the feedback pages all use it, so
change it here if the rule ever changes.

In templates, use `{% if user.is_staff or user.is_superuser %}`, which
gives the same result.

## staff_required

```python
from .utils import staff_required


@staff_required
def admBeekeepers(request): ...
```

Decorator for app admin pages:

| Who | Gets |
|---|---|
| Anonymous | Redirect to the login page (with `?next=` back to the page) |
| Logged in, not staff | `beedb/not_authorised.html` with HTTP 403 |
| Staff or superuser | The page |

It includes `@login_required`, so don't add both.

## sizeChoices

```python
choices = sizeChoices(colony.size, "Number")  # or "Weight"
```

Returns `(value, text)` pairs from the `SizeChoice` table for a colony size,
in value order, ready for a `ChoiceField`. The type ignores letter case.
`InspectionForm` uses it for the numbers and weight fields.

The rows come from `beedb/sizeChoice.json`, which the background process
loads each time it starts. An empty list means no rows match. Usually that
means the background process hasn't run against this database yet.

## localMidnight

```python
diary.dueDt = localMidnight(form.cleaned_data["dueDt"])
```

Turns a date from a form's `DateField` into the start of that day in New
Zealand time (`TIME_ZONE`, Pacific/Auckland), for saving in a
`DateTimeField`. Saving the plain date stores the same value, but Django
logs a "received a naive datetime" warning each time, and the test runner
turns that warning into an error (card 948).

For a form's starting date, use `timezone.localdate` (the New Zealand date),
never `datetime.date.today`: the server's clock runs on UTC, where it is
still yesterday until midday.

