# Queen tracking specification

This is the specification for queen tracking: what it must do, and the
decisions made while designing and building it. Change it when a
requirement or decision changes, and keep it in step with the code.

The work is Deck card 18, split into cards 913 to 924 ("Queens 1" to
"Queens 12"). Each section below says which card builds it and whether it is
done.

| Card | Queens | Part | State |
|---|---|---|---|
| 913 | 1 | [The preference](#turning-queen-tracking-on-and-off) | Done |
| 914 | 2 | [The `Queen` model](#data-model) | Done |
| 915 | 3 | [Queen register pages](#queen-register-pages) | Done |
| 916 | 4 | [Introducing and replacing a queen](#introducing-and-replacing-a-queen) | Done |
| 917 | 5 | [Colony dies, absconds or is sold](#colony-events) | Done |
| 918 | 6 | [Combine and split](#colony-events) | Done |
| 919 | 7 | [Queen fields on inspections](#inspections) | Done |
| 920 | 8 | [Automatic reminders](#reminders) | Done |
| 921 | 9 | [Weekly summary email](#weekly-summary-email) | Done |
| 922 | 10 | [Reports](#reports) | Done |
| 923 | 11 | [API](#api) | Done |
| 924 | 12 | [User guide, demo data, screenshots](#documentation) | Done |
| 925 | – | [Default names for unnamed queens](#default-names) | Done |

## Turning queen tracking on and off

Not every beekeeper wants to track queens, so it is an option each
beekeeper turns on for themselves.

- `Profile.trackQueens`, off by default. Migration `0014`.
- It is set on its own **Queen preferences** page (`queenPrefDetail`),
  linked from the profile side menu and the account dropdown. It is not on
  the Inspection preferences page.
- The same page holds `Profile.queenReplaceYears`: replace queens after this
  many years, 1 to 10, default 2. It drives the "old queens" list in the
  weekly email.
- **When it is off:** queen pages, menu items, the colony page's Queen row,
  queen notes on other pages, inspection fields and email sections are all
  hidden. Queen URLs send the beekeeper to Queen preferences with the
  message "Queen tracking is off. Turn it on to see your queens."
  The read-only API is the exception: it always returns queen data (see
  [API](#api)).
- **No data is ever deleted** by turning it off. Turning it back on brings
  everything back.
- **Checking it in code:**
  - views: `queens.queensEnabled(user)`;
  - templates: `trackQueens`, from the `queen_settings` context processor;
  - the redirect: `queens.queensOffRedirect(request)`.
- The fields that were already there before queen tracking,
  `Colony.queenRight` and `Inspection.queen_seen`, stay visible to everyone
  whatever the setting.

## Data model

### `Queen`

A queen belongs to the **beekeeper**, not to a colony. She can be caged,
banked, sold or dead, so she has to exist without one. Migration `0015`.

| Field | Meaning |
|---|---|
| `beek` | Owner. Deleting the user deletes their queens. |
| `colony` | The colony she heads **now**, or empty. Set only by [introducing her](#introducing-and-replacing-a-queen), never on the queen form. Set to empty if the colony is deleted. |
| `ref` | Name or tag, up to 50 characters. Never empty: an unnamed queen gets a [default name](#default-names). |
| `year` | Year she emerged, 1990 to 2100. Required unless `emergedDt` is given. |
| `emergedDt` | Date she emerged, optional. When given it sets `year`. |
| `markColour` | Not marked, white, yellow, red, green, blue or other. |
| `clipped` | Wing clipped. |
| `source` | Unknown, own rearing, bought, swarm, supersedure, emergency, or walk-away split (added in card 918 at Jim's request). |
| `supplier`, `line` | Free text. |
| `mother` | Another of the beekeeper's queens, optional. Her daughters are `mother.daughters`. |
| `introducedDt` | When she went into her current colony. |
| `status`, `statusDt` | See [statuses](#statuses). `statusDt` is when the status last changed. |
| `notes` | Free text. |

Queens are listed newest year first, then by `ref`.

**Lineage** is only the `mother` link for now. Queen-rearing batches (graft
date, cells, mating success) may be wanted later; keep the model open to
adding them.

### Statuses

| Code | Status | Current? |
|---|---|---|
| `L` | Laying | Yes |
| `V` | Virgin / not yet mated (also used for a queen cell) | Yes |
| `C` | Caged or banked | Yes |
| `S` | Superseded | No |
| `R` | Replaced | No |
| `D` | Dead | No |
| `M` | Missing | No |
| `X` | Sold or given away | No |

`Queen.CURRENT_STATUSES` and `Queen.isCurrent()` say which are current. Only
a current queen can head a colony.

### Marking colours

The international colour code, by the last digit of the year she emerged:
1 or 6 white, 2 or 7 yellow, 3 or 8 red, 4 or 9 green, 5 or 0 blue.
`models.markColourForYear(year)` and `Queen.suggestedColour()` give it. The
colour is **suggested**, never forced: the beekeeper can pick any colour,
"other" or "not marked".

### Default names

Not every beekeeper names their queens (decision, card 925). A queen
without a name gets a default one: `#`, the year she emerged, a dash, and a
number unique among the beekeeper's queens of that year. For example
`#2026-1`, `#2026-2`, then `#2025-1` for a 2025 queen.

- The number is one more than the highest default-named queen the
  beekeeper already has for that year. It counts their own queens only,
  and ignores names that aren't exactly in this pattern.
- **On the page:** the name box shows the proposed name in grey, and Tab in
  the empty box accepts it. The proposal follows the year box, including a
  year set from the date she emerged. A name accepted with Tab also follows
  the year until the beekeeper types their own.
- **On save:** an empty name is filled in with the default for her year,
  after the year has been worked out (from the date she emerged when one is
  given).
- **Where:** the queen add and change pages, and the new-queen part of the
  Introduce / Replace queen page.
- In code: `Queen.defaultRef(beek, year)` and `Queen.nextDefaultNumbers(beek)`.
  The page script is `_queenNameScript.html`.

### Age

`Queen.ageYears()` is in whole years. It works from `emergedDt` when that's
recorded, otherwise from `year`, where she is 0 in the year she emerged. It is
never negative.

### History in `Audit`

Queen history goes in the existing `Audit` table, not a separate history
table. That keeps a single record of colony events. `Audit.queen` links the
row to the queen, and is set to empty if the queen is deleted.

| Code | Event |
|---|---|
| 11 | Queen introduced to a colony |
| 12 | Queen removed or replaced: replaced, caged/banked, superseded or sold |
| 13 | Queen died or went missing |
| 14 | Any other status change |

Each row has the queen, the colony (when she had one) and its apiary.

## The queen rules

Every change to which queen heads a colony goes through the functions in
`beedb/queens.py`. That keeps the colony's `queenRight` flag and the `Audit`
history in step. Views must not set `Queen.colony`, `Queen.status` or
`Colony.queenRight` directly.

| Function | Does |
|---|---|
| `currentQueen(colony)` | The colony's current queen, or `None`. |
| `introduceQueen(beek, colony, queen, status, when, oldStatus="R")` | Puts a queen in, going in as laying, caged or virgin. Takes out any current queen first with `oldStatus`. |
| `removeQueen(beek, queen, status, detail)` | Takes a queen out of her colony with a status. The colony is no longer queen-right. |
| `setQueenStatus(beek, queen, status)` | Changes a queen's status and keeps her colony in step. |
| `colonyLeaves(beek, colony, status, why)` | A colony died, absconded or was sold: takes out its queen, if one is recorded. |
| `combineQueens(beek, keepCol, goneCol, keep, otherStatus)` | One colony is combined into another: keeps the chosen queen and takes out the other. |
| `splitQueen(beek, original, newCol, queenTo)` | A colony is split: its queen stays or moves to the new colony. |

The rules:

- **A colony is queen-right only with a mated, laying queen.** A caged queen,
  a virgin or a queen cell doesn't make it queen-right yet. It becomes
  queen-right when her status changes to laying.
- A colony has at most one current queen. Introducing a queen takes out the
  one there.
- Introducing a queen who is in another colony moves her. The colony she
  left is no longer queen-right (card 918).
- A queen who stops being current (dead, missing, replaced, superseded,
  sold) is taken out of her colony, which is then not queen-right.
- A caged or banked queen taken out of a colony stays current, so she is
  still in the beekeeper's list and can be introduced again.
- Only a queen who is current and in no colony can be introduced.

## Queen register pages

Card 915, in `queenViews.py`.

- **Menu:** a **Queens** item in the menu bar, only when tracking is on.
- **List** (`queenList`, `/beedb/queens/`): each queen's name, year, age, a
  dot in her marking colour, her colony with its apiary, and her status.
  It shows current queens by default; **All** (`?show=all`) shows the rest
  too.
- **Add** (`queenAdd`) and **Change** (`queenMod`), using `QueenForm`:
  - A new queen starts with this year and its colour. On the page, changing
    the year changes the colour unless the beekeeper has picked one.
  - **Decision:** the date she emerged sets her year. It used to have to
    match the year box, which stopped a queen from last season being saved
    with this year still in the box. That was a bug found in testing.
  - A date she emerged in the future is refused.
  - The mother can only be one of the beekeeper's own queens, and never the
    queen herself.
  - There is no colony field.
  - Changing the status goes through `setQueenStatus`.
- **Detail** (`queenDetail`): status and since when, colony and when she was
  introduced, age, colour, clipped, source, supplier, line, mother and
  daughters, notes.
- **Access:**
  - Ownership is checked **before** the tracking setting, so another
    beekeeper gets "not authorised" whatever their own setting.
  - **Decision:** queen pages are owner only. There's no staff read-only
    view (`?beek=`) for now.
- **Decision:** there's no delete page. Setting the status covers a queen
  leaving. A delete for mistakes can be added if wanted.

## Introducing and replacing a queen

Card 916. A queen gets her colony from the colony page, so every move is
recorded.

- **Colony page:** a **Queen** row, shown only to the owner with tracking on
  (not to staff viewing with `?beek=`). It shows:
  - the current queen with a link, or "No queen recorded";
  - a "Not queen-right" badge when the colony isn't queen-right;
  - for current colonies only, an **Introduce queen** or **Replace queen**
    button.
- **Introduce / Replace page** (`colQueen`, `/beedb/colony/queen/<id>/`,
  `QueenIntroduceForm`):
  - Pick one of the beekeeper's queens who can be introduced, or enter a new
    one (name, year, colour, source). The name is optional: see
    [default names](#default-names).
  - **She's going in:** mated and laying, in a cage to be released, or virgin
    queen or queen cell.
  - **Date introduced:** not in the future. Today is stored as now; another
    day is stored as midday.
  - **When replacing:** what happened to the queen there now: replaced
    (taken out), dead, or caged/banked.
  - Only for current colonies. A dead, absconded, sold or combined colony
    redirects back to its page.

## Colony events

When a colony changes, its queen follows.

| Event | Queen | Audit | Card |
|---|---|---|---|
| Colony died | Dead, taken out | 13 | 917 |
| Colony absconded | Missing, taken out | 13 | 917 |
| Colony sold or given away | Sold, taken out; the note says who to | 12 | 917 |
| Colonies combined, both with a queen | The beekeeper chooses which queen stays, and what happened to the other: replaced, dead, or caged/banked. If the queen from the combined-in colony stays, she moves to the remaining colony | 12 for the other, 11 if she moves | 918 |
| Colonies combined, only the combined-in colony with a queen | She moves to the remaining colony | 11 | 918 |
| Colony split | The beekeeper decides which colony keeps the current queen: the original or the new one. The colony without her either raises its own queen (walk-away split) or gets a queen or queen cell now, which goes straight to the Introduce queen page for that colony. It is not queen-right until it has a laying queen | 11 if she moves | 918 |
| Colony moved to another apiary | No change | – | – |

- **Pages:** the colony dead and sell pages tell the beekeeper what will
  happen to the queen, when they track queens and a queen is recorded.
- **Decision (card 918):** when a colony is split, the beekeeper chooses
  which of the two colonies keeps the current queen. She isn't assumed to
  stay in the original colony. If she moves to the new colony, she is
  introduced there (Audit 11) and the original colony is no longer
  queen-right until it gets a queen of its own.
- **Combining with tracking off:** the queens still follow, with no
  questions asked. The remaining colony's queen stays and the other is
  replaced; if only the combined-in colony has a queen, she moves in. This is
  the same reasoning as the card 917 decision below.
- **Splitting with tracking off** works exactly as before queen tracking:
  no questions, the queen stays in the original colony, and the new
  colony's `queenRight` is left at its default.
- **Decision (card 917):** a colony's queen follows these events **whatever
  the tracking setting**, as long as a queen is recorded. The card first
  said "only when tracking is on". But then a queen would stay current, and
  laying, in a dead or sold colony, and be wrong when tracking was turned
  back on. With tracking off the beekeeper sees no difference.

## Inspections

Card 919.

| Field | Values |
|---|---|
| `Inspection.queenCells` | 0 not recorded (the default), 1 none, 2 swarm cells, 3 supersedure cells, 4 emergency cells |
| `Inspection.markedQueenSeen` | Yes / no, default no. Separate from the existing `queen_seen`, which everyone sees |

- Both are shown on the inspection add and edit form, the inspection
  detail page and the inspection summary **only when tracking is on**.
- **Decision (card 919):** with tracking off the fields are left out of the
  form, not just hidden, so editing an inspection keeps what they hold and
  nothing posted for them is saved.
- The tracking setting used is the signed-in beekeeper's. Only the owner
  can add or edit an inspection; a superuser viewing someone else's
  inspection sees the fields if their own tracking is on.
- The API's inspection data always includes `queenCells`,
  `queenCellsText` and `markedQueenSeen`. With tracking off they hold the
  defaults. The API doesn't hide them when tracking is off (decided on
  card 923, see [API](#api)).
- Recording queen cells doesn't change the colony's queen or
  `queenRight`; it's information for the beekeeper (and later reports).

## Reminders

Card 920. When a queen is introduced on the Introduce queen page, a `Diary`
reminder is added for the colony, depending on how she goes in:

| She goes in | Reminder | Due |
|---|---|---|
| In a cage (`C`) | "Check queen *name* was released" | 5 days after the date introduced |
| Virgin or queen cell (`V`) | "Check colony *name* for eggs" | 21 days after the date introduced |
| Mated and laying (`L`) | None | |

- The rules are in `queens.REMINDERS` and `queens.addQueenReminder()`.
- The page shows an **Add a reminder** tick box, ticked, with the text for
  the way she goes in. It is hidden for a laying queen. Unticked, no
  reminder is added.
- The reminder's details say which queen went into which colony, and when.
  It belongs to the colony and its apiary, so it shows on the colony page
  and is emailed like any other reminder when it falls due.
- A past date introduced is taken as midday that day, so the due date is
  counted from then.
- **Decision (card 920):** if the introduction is back-dated so far that
  the check is already overdue, no reminder is added. It would only be
  emailed straight away about a check that should already have happened.
- This covers the queenless colony after a split, which goes to the
  Introduce queen page. Splits, combines and the queen's own page add no
  reminders.

## Weekly summary email

Card 921. For beekeepers with tracking on, `procWeeklyReminders` adds a
**Queens** section to the weekly summary email, from
`queens.weeklyQueens(beek)`:

- **Colonies that are not queen-right:** current colonies with
  `queenRight` off, by apiary then colony. Each says whether a queen is in
  it (a caged or virgin queen, with her status and date introduced) or
  that no queen is recorded.
- **Queens due for replacing:** current queens (laying, virgin or caged,
  in a colony or not) whose age (`Queen.ageYears()`) is **at or past**
  `queenReplaceYears`, oldest first, with the colony each is in.
- **Decision (card 921):** "older than the replacement age" is taken as
  at or past it: with the default of 2 years, a queen is listed from the
  year she turns 2. Age counts whole years from the emerged date when it is
  known, otherwise from the year she emerged.
- The section is left out when both lists are empty. With tracking on,
  the email's footer also links to the queen preferences.
- With tracking off, `weeklyQueens()` returns `None` and the email doesn't
  change. The email is still only sent when the beekeeper has current
  colonies or apiary reminders, as before.
- The demo beekeeper's email (written by `demo_data`) uses the same
  section.

## Reports

Card 922.

**Reigns.** Which queen headed which colony, and when, is read from the
queen `Audit` rows (`queens.colonyReigns()`, `queens.queenReigns()`). A
reign starts at code 11 (introduced) and ends at:

- code 12 or 13 for that queen (taken out, replaced, died, missing, or her
  colony died, absconded or was sold);
- her next code 11 into another colony (she moved);
- another queen's code 11 into the same colony.

Code 14 (status change, such as virgin to laying) doesn't end a reign. A
caged or virgin queen heads a colony as much as a laying one does.

- **Decision (card 922):** queen Audit rows are now dated when the event
  happened, not when it was saved. A back-dated introduction, and the
  replacement of the queen it pushes out, are dated with the date
  introduced, so the history stays in order. Rows saved before this change
  keep the time they were saved.
- **Colony report (`colReport`):** a **Queens** section lists the queens
  that headed the colony at any time in the report's period, with from and
  to dates (or "now") and her status. Queen events (codes 11 to 14) in the
  event list are labelled "Queen", with a link to her page.
- **Queen detail:** a **Colonies she has headed** table: colony, from, to,
  how many inspections there were, and the average
  `Inspection.scoredHealth()` of those that were scored ("Not scored" when
  none were). Inspections count when they fall between the start and the
  end of her reign.
- **Only for the owner with tracking on.** With tracking off, or for a
  superuser viewing someone else's report, the colony report has no
  Queens section and leaves the queen events out of its list. Before this
  card those events showed as blank rows.

## API

Card 923. Reference: [API guide](api-guide.md#your-queens).

- `api/queens/`: the beekeeper's current queens (laying, virgin or caged),
  newest first; `?status=all` includes past ones. `api/queens/<id>/` adds
  her notes, the colonies she has headed (from `queens.queenReigns()`, with
  the colony's average health) and her daughters. Read-only, own queens
  only (another beekeeper's queen is 404), token or session login, like
  the other beekeeper endpoints.
- Each queen has `replacementDue`: a current queen at or past
  `queenReplaceYears`, the same rule as the weekly email.
- Colony data (`api/colonies/` and `api/colonies/<id>/`) has `queen`: the
  current queen in brief, or empty.
- `api/me/` has `trackQueens`, `queenReplaceYears`, `currentQueenCount`
  and `queensUrl`.
- **Decision (Jim, card 923):** the API **always returns queen data,
  whatever the tracking setting.** It's the beekeeper's data, and
  `trackQueens` in `api/me/` tells an API user whether the web pages show
  it. This is the one place queen data is not hidden when tracking is off.
- The inspection queen fields (card 919) are in the inspection data too.

## Documentation

Card 924.

- User guide: [Queens](../user/queens.md), in the navigation after
  Reminders and in the overview's contents. The colonies, inspections,
  reminders, reports and other-features pages link to it where queens
  change what they show.
- `docs/erd.md` is generated from the models (card 577), so `Queen`,
  `Audit.queen` and the inspection queen fields are already in it;
  `test_datamodel` keeps it up to date.
- `demo_data.py`: the demo beekeeper tracks queens, with queens and a queen
  history made through the `beedb.queens` rules (see
  [Updating screenshots](screenshots.md#the-demo-beekeeper)). The ids of
  Aroha, Tui's queen, Rata's queen, Hine and Spare are in the demo JSON as
  `queens`.
- New screenshots under `docs/img/queens/`. Every screenshot was retaken,
  because pages such as the colony page and the inspection form now show
  queen details for the demo beekeeper.

## Testing

Each card adds its own test module: `test_queen_preferences`, `test_queen`,
`test_queen_pages`, `test_queen_colony`, `test_queen_colony_events`,
`test_queen_names`, `test_queen_combine_split`, `test_queen_inspection`,
`test_queen_reminders`, `test_queen_weekly_email` and `test_queen_reports`;
the API's are `ApiQueenTests` in `test_api`, and the demo beekeeper's
`test_queens_for_the_screenshots` in `test_demo_data`. The
shared route tests cover every queen URL automatically:

- `test_urls`: every route is listed;
- `test_auth_coverage`: login is needed. Its owner has tracking on.
- `test_cross_user`: other beekeepers are refused and nothing changes.
  `Queen` is one of the tables it watches.

Each card also gets a "Manual checks for you" comment on its Deck card for
checking by hand.
