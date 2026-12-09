# API Guide

Bee-db has a read-only API. Beekeepers can use it to read their own
apiaries, colonies, inspections, reminders and treatments from other
systems, such as Home Assistant, Node-RED or a spreadsheet. Nothing can be
changed through the API.

All addresses start with `https://beedb.west.net.nz/beedb/api/`. Data is
JSON. Dates are ISO 8601 in New Zealand time, with the offset (for example
`2026-12-03T23:58:14+13:00`).

## Access and authentication

Each beekeeper makes their own API key: in bee-db, click your name at the
top right, choose **API access**, then **Make an API key**. Send the key in
an `Authorization` header:

```bash
curl -H "Authorization: Token 0123456789abcdef0123456789abcdef01234567" \
  https://beedb.west.net.nz/beedb/api/me/
```

The key works like a password. **Replace key** makes a new one and stops
the old one working straight away; **Remove key** turns API access off.

In a browser that is signed in to bee-db, the addresses also work without
a key.

A request without a valid key gets HTTP 401. An id that isn't one of your
own records gets HTTP 404, the same as one that doesn't exist. `POST`,
`PUT`, `PATCH` and `DELETE` get HTTP 405.

## Available APIs

* [Your summary](#your-summary)
* [Your apiaries](#your-apiaries) and [one apiary](#one-apiary)
* [Your colonies](#your-colonies) and [one colony](#one-colony)
* [Treatment types](#treatment-types)

### Your summary

`GET me/`

Who the key belongs to, the current season and inspection cycle at your
first apiary, counts, and links to the other addresses:

```json
{
  "username": "demo@example.com",
  "firstName": "Sam",
  "lastName": "Demo",
  "email": "demo@example.com",
  "season": "spring",
  "inspectionCycleDays": 7,
  "weeklySummaryEmail": false,
  "currentApiaryCount": 3,
  "currentColonyCount": 5,
  "openReminderCount": 3,
  "apiariesUrl": "https://beedb.west.net.nz/beedb/api/apiaries/",
  "coloniesUrl": "https://beedb.west.net.nz/beedb/api/colonies/",
  "generated": "2026-12-10T08:12:01.188576+13:00"
}
```

### Your apiaries

`GET apiaries/`

All your apiaries, current ones first, then retired ones. Each has:

| Field | Meaning |
|---|---|
| `id`, `name`, `description` | |
| `status`, `statusText`, `statusDate` | `C` Current or `R` Retired, and when it last changed |
| `latitude`, `longitude`, `season` | Location, and the season there today |
| `ownerResident`, `residentPhone`, `address`, `location`, `hazards` | Site details |
| `currentColonyCount`, `openReminderCount` | Open reminders include the apiary's own and its current colonies' |
| `url`, `apiUrl` | The apiary's page in bee-db, and its API address |
| `colonies` | Its current colonies, in the short form below |

### One apiary

`GET apiaries/<id>/`

Everything above, plus:

| Field | Meaning |
|---|---|
| `pastColonies` | Dead, absconded, sold and combined colonies, short form |
| `reminders` | Open reminders, soonest first (see [Reminders](#reminders)) |
| `photos` | The apiary's own photos: `id`, `title`, `uploaded`, `imageUrl`, `thumbnailUrl` |

### Your colonies

`GET colonies/`

Your current colonies, by apiary and name. Add `?status=all` to include
past colonies too. The short form of a colony has:

| Field | Meaning |
|---|---|
| `id`, `name`, `description` | |
| `status`, `statusText`, `statusDate` | `C` Current, `D` Dead, `A` Absconded, `S` Sold/given, `M` Combined |
| `size`, `sizeText`, `queenRight` | |
| `apiaryId`, `apiaryName` | |
| `lastInspectionDate`, `daysSinceInspection` | Empty if never inspected |
| `inspectionCycleDays`, `inspectionOverdue` | Overdue uses the same rule as the weekly summary email; only current colonies are ever overdue |
| `healthScore` | The last inspection's health score (0-100), or empty if nothing scored was recorded |
| `openReminderCount` | |
| `url`, `apiUrl` | |

### One colony

`GET colonies/<id>/`

The short form, plus:

| Field | Meaning |
|---|---|
| `notes`, `lastAction` | |
| `lastInspection` | The full last inspection (see below) |
| `inspectionsLastYear` | `id`, `date`, `healthScore`, `notes` and `url` of each inspection in the last 52 weeks, newest first |
| `reminders` | Open reminders, soonest first |
| `treatmentsInPlace` | Treatments not yet removed (see below) |
| `photos` | The colony's own photos (not its inspections') |

An inspection has `id`, `date`, `notes`, `healthScore`, `broodFrames`,
`queenSeen`, `url`, and for each of `numbers`, `weight`, `eggs`, `varroa`,
`disease`, `temper` and `size` the recorded code plus its text (for example
`"varroa": 2, "varroaText": "1 - 2 varroa / 300 bees"`).

A treatment has `id`, `treatmentType`, `treatmentTypeId`, `organic`,
`requiresRemoval`, `inserted`, `removeBy`, `removalOverdue`, `completed`,
`notes`, `varroaBefore`/`varroaBeforeText`, `varroaAfter`/`varroaAfterText`
and `url`.

#### Reminders

A reminder has `id`, `subject`, `details`, `due`, `overdue`, `completed`,
`created`, `emailed` (when the reminder email went, if it has), `apiaryId`,
`colonyId` and `colonyName` (empty for an apiary's own reminder), and
`url`.

### Treatment types

These are used by bee-db's treatment forms. They are shared by all
beekeepers. They need a signed-in browser or basic authentication, and a
request that isn't signed in is redirected to the login page (HTTP 302)
rather than given a 401.

- `GET treatmentType/`: every treatment type, with `id`, `name`, `organic`
  and `description`.
- `GET treatmentType/view/<id>`: the full details of one treatment type, as
  a list with one item: `id`, `name`, `manufacturer`, `organic`,
  `requireRemoval`, `daysInHive`, `url`, `description` and `instructions`.
  An unknown id gives HTTP 400.
- `GET treatmentType/viewByName/?name=<name>`: the full details of the
  treatment types with exactly that name, as a list; an empty list if none
  match. Leaving out `name` gives HTTP 400.
