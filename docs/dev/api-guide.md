# API Guide

Bee-db has a read-only API. Beekeepers can use it to read their own
apiaries, colonies, inspections, reminders, treatments and honey
extractions from other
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
* [Honey extractions](#honey-extractions) and [the honey report](#honey-report)
* [Your queens](#your-queens) and [one queen](#one-queen)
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
  "honeyThisSeason": {
    "season": "2026/27",
    "seasonStart": "2026-07-01",
    "seasonEnd": "2027-06-30",
    "kg": 68.0
  },
  "extractionsUrl": "https://beedb.west.net.nz/beedb/api/extractions/",
  "honeyUrl": "https://beedb.west.net.nz/beedb/api/honey/",
  "trackQueens": true,
  "queenReplaceYears": 2,
  "currentQueenCount": 4,
  "queensUrl": "https://beedb.west.net.nz/beedb/api/queens/",
  "generated": "2026-12-10T08:12:01.188576+13:00"
}
```

`honeyThisSeason` adds up the honey from all your apiaries this season.
Seasons follow your first apiary; see [Honey report](#honey-report).

`trackQueens` is your queen tracking setting and `queenReplaceYears` the
replacement age from your Queen preferences. See [Your queens](#your-queens).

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
| `honeyThisSeason` | `season`, `seasonStartYear`, `seasonStart`, `seasonEnd`, `kg`, `extractionCount` and the season's `extractions` (see [Honey extractions](#honey-extractions)), using the apiary's own season |

### Your colonies

`GET colonies/`

Your current colonies, by apiary and name. Add `?status=all` to include
past colonies too. The short form of a colony has:

| Field | Meaning |
|---|---|
| `id`, `name`, `description` | |
| `status`, `statusText`, `statusDate` | `C` Current, `D` Dead, `A` Absconded, `S` Sold/given, `M` Combined |
| `size`, `sizeText`, `queenRight` | |
| `queen` | The colony's current queen, or empty: `id`, `name`, `status`, `statusText`, `year`, `markColour`, `introduced` and `apiUrl` |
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
| `honeyThisSeason` | `season`, `seasonStartYear`, `seasonStart`, `seasonEnd`; `weighedKg` and `weighedExtractionCount` for honey weighed from this colony alone; `sharedExtractionCount` for extractions where its honey was mixed with other colonies'; and every `extractions` it was part of |

An inspection has `id`, `date`, `notes`, `healthScore`, `broodFrames`,
`queenSeen`, `markedQueenSeen`, `url`, and for each of `numbers`, `weight`,
`eggs`, `varroa`, `disease`, `temper`, `queenCells` and `size` the recorded
code plus its text (for example
`"varroa": 2, "varroaText": "1 - 2 varroa / 300 bees"`).
`markedQueenSeen` and `queenCells` can only be recorded with queen tracking
on; otherwise they are `false` and `0` ("Not recorded").

A treatment has `id`, `treatmentType`, `treatmentTypeId`, `organic`,
`requiresRemoval`, `inserted`, `removeBy`, `removalOverdue`, `completed`,
`notes`, `varroaBefore`/`varroaBeforeText`, `varroaAfter`/`varroaAfterText`
and `url`.

#### Reminders

A reminder has `id`, `subject`, `details`, `due`, `overdue`, `completed`,
`created`, `emailed` (when the reminder email went, if it has), `apiaryId`,
`colonyId` and `colonyName` (empty for an apiary's own reminder), and
`url`.

### Honey extractions

`GET extractions/` lists your honey extractions, newest first. Filters,
which can be combined:

- `?apiary=<id>`: from one apiary
- `?colony=<id>`: that included one colony
- `?season=<year>`: in the season starting that year, for example
  `?season=2026` for 2026/27 (split the same way as the
  [honey report](#honey-report))

A filter that isn't a whole number gives HTTP 400.

`GET extractions/<id>/` gives one extraction.

```json
{
  "id": 12,
  "date": "2026-11-20",
  "season": "2026/27",
  "apiaryId": 3,
  "apiaryName": "Home Orchard",
  "honeyType": "Clover",
  "kg": 38.0,
  "mixed": true,
  "totalKg": 38.0,
  "colonies": [
    {"colonyId": 7, "colonyName": "Kahu", "kg": null, "url": "...", "apiUrl": "..."},
    {"colonyId": 9, "colonyName": "Rata", "kg": null, "url": "...", "apiUrl": "..."}
  ],
  "notes": "Spun 3 supers in the shed.",
  "url": "https://beedb.west.net.nz/beedb/extraction/12/",
  "apiUrl": "https://beedb.west.net.nz/beedb/api/extractions/12/"
}
```

An extraction is one of two kinds:

- **Mixed** (`mixed` is true): the colonies' honey was weighed together.
  `totalKg` is the weight and each colony's `kg` is null.
- **Weighed per colony** (`mixed` is false): `totalKg` is null and every
  colony has its own `kg`.

`kg` is always the extraction's total, whichever kind it is. `date` is a
date without a time. `season` is the apiary's own honey season.

### Your queens

`GET queens/` lists your current queens (laying, virgin or caged, in a
colony or not), newest first. Add `?status=all` to include past queens
too. Queens are returned whether or not queen tracking is on in your
preferences, so an empty list means none are recorded.

| Field | Meaning |
|---|---|
| `id`, `name` | `name` is her name or tag, or a default name such as `#2026-1` |
| `year`, `emerged`, `ageYears` | The year she emerged, the date if known, and her age in whole years |
| `replacementDue` | True for a current queen at or past your `queenReplaceYears` |
| `markColour`, `markColourText` | `white`, `yellow`, `red`, `green`, `blue` or `other`; empty if not marked |
| `clipped` | Wing clipped |
| `source`, `sourceText`, `supplier`, `line` | Where she came from |
| `status`, `statusText`, `statusDate`, `current` | `L` Laying, `V` Virgin / not yet mated, `C` Caged or banked, `S` Superseded, `R` Replaced, `D` Dead, `M` Missing, `X` Sold / given away; `current` is true for `L`, `V` and `C` |
| `colonyId`, `colonyName`, `introduced` | The colony she is in, and when she went in; empty if she isn't in one |
| `motherId`, `motherName` | Empty if not recorded |
| `url`, `apiUrl` | |

### One queen

`GET queens/<id>/` gives one queen, with everything above plus:

| Field | Meaning |
|---|---|
| `notes` | |
| `colonies` | The colonies she has headed, oldest first: `colonyId`, `colonyName`, `apiaryName`, `from`, `to` (empty while she's still there), `inspectionCount` and `averageHealthScore` (the average health score, 0-100, of the colony's scored inspections while she headed it; empty if none were scored), and `apiUrl` |
| `daughters` | `id`, `name` and `apiUrl` of each queen recorded as her daughter |

### Honey report

`GET honey/` gives the honey report: honey from all your apiaries over the
last 5 seasons, oldest first. `?seasons=<n>` asks for 1 to 20 seasons
instead; anything else gives HTTP 400.

```json
{
  "seasons": [
    {"season": "2025/26", "seasonStartYear": 2025, "seasonStart": "2025-07-01",
     "seasonEnd": "2026-06-30", "kg": 88.0},
    {"season": "2026/27", "seasonStartYear": 2026, "seasonStart": "2026-07-01",
     "seasonEnd": "2027-06-30", "kg": 68.0}
  ],
  "kg": 156.0,
  "apiaries": [
    {"apiaryId": 3, "apiaryName": "Home Orchard",
     "kgBySeason": {"2025/26": 55.0, "2026/27": 44.5}, "kg": 99.5, "apiUrl": "..."}
  ],
  "honeyTypes": [
    {"honeyType": "Clover", "kgBySeason": {"2025/26": 0.0, "2026/27": 44.5}, "kg": 44.5}
  ],
  "url": "https://beedb.west.net.nz/beedb/honeyReport/"
}
```

Seasons run from 1 July to 30 June when your first apiary is in the
southern hemisphere (labelled like `2026/27`), and are calendar years in
the northern hemisphere. Every apiary is split by that same date.
`apiaries` lists only apiaries with honey in the period, including retired
ones. Honey types are matched ignoring case and spaces; an extraction with
no type is under `Not given`.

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
