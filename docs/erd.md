# Data model

How the tables relate, with their fields. Every beekeeper's data hangs off
their user: `User → Apiary → Colony → Inspection`. The models are in
`bee/beedb/models.py`.

This page and the ArchiMate model below are made from the Django models by
`manage.py datamodel` (card 577), so they match the code. Don't edit the
diagram by hand: [regenerate it](#keeping-it-up-to-date) when the models
change.

``` mermaid
erDiagram
    USER ||--o{ APIARY : "beek"
    USER ||--o{ AUDIT : "beek"
    APIARY |o--o{ AUDIT : "apiary"
    COLONY |o--o{ AUDIT : "colony"
    COLONY |o--o{ AUDIT : "colony1"
    TRANSFER |o--o{ AUDIT : "transfer"
    QUEEN |o--o{ AUDIT : "queen"
    APIARY ||--o{ COLONY : "apiary"
    USER ||--o{ DIARY : "beek"
    APIARY |o--o{ DIARY : "apiary"
    COLONY |o--o{ DIARY : "colony"
    APIARY ||--o{ EXTRACTION : "apiary"
    EXTRACTION ||--o{ EXTRACTIONCOLONY : "extraction"
    COLONY ||--o{ EXTRACTIONCOLONY : "colony"
    USER ||--o{ FEEDBACK : "beek"
    COLONY ||--o{ INSPECTION : "colony"
    USER ||--o{ MESSAGE : "beek"
    USER |o--o{ PICTURE : "beek"
    APIARY |o--o{ PICTURE : "apiary"
    COLONY |o--o{ PICTURE : "colony"
    INSPECTION |o--o{ PICTURE : "inspection"
    USER ||--|| PROFILE : "user"
    APIARY |o--o{ PROFILE : "lastApiary"
    USER ||--o{ QUEEN : "beek"
    COLONY |o--o{ QUEEN : "colony"
    QUEEN |o--o{ QUEEN : "mother"
    COLONY |o--o{ TRANSFER : "colony"
    TREATMENTTYPE ||--o{ TREATMENT : "treatmentType"
    COLONY ||--o{ TREATMENT : "colony"
    INSPECTION |o--o{ TREATMENT : "inspection"
    USER {
        int id PK
        string username
        string first_name
        string last_name
        string email
        bool is_staff
    }
    APIARY {
        int id PK
        int beek_id FK
        string apiaryID
        text descr
        decimal latitude
        decimal longitude
        string ownerResident
        string residentPhone
        text address
        text location
        text hazards
        string status
        datetime status_dt
    }
    AUDIT {
        int id PK
        datetime dt
        int beek_id FK
        int apiary_id FK
        int colony_id FK
        int colony1_id FK
        int transaction_cd
        text detail
        int transfer_id FK
        int queen_id FK
    }
    COLONY {
        int id PK
        int apiary_id FK
        string colonyID
        text descr
        text notes
        string status
        datetime status_dt
        datetime lastAction
        bool queenRight
        int size
    }
    CONFIG {
        int id PK
        string key
        datetime configDt
        float configValue
        datetime lastUpdate
    }
    DIARY {
        int id PK
        int beek_id FK
        int apiary_id FK
        int colony_id FK
        datetime createdDt
        datetime startDt
        datetime dueDt
        datetime notifyDt
        string subject
        text details
        bool completed
    }
    EXTRACTION {
        int id PK
        int apiary_id FK
        date dt
        string honeyType
        decimal totalKg
        text notes
        datetime insertDt
    }
    EXTRACTIONCOLONY {
        int id PK
        int extraction_id FK
        int colony_id FK
        decimal kg
    }
    FEEDBACK {
        int id PK
        int beek_id FK
        string subject
        text detail
        string feedbackType
        string status
        text devComment
        datetime createdDt
        datetime lstStatusDt
        datetime lstCommentDt
    }
    INSPECTION {
        int id PK
        int colony_id FK
        datetime dt
        text notes
        int numbers
        int eggs
        int varroa
        int weight
        int disease
        int temper
        int broodFrames
        bool queen_seen
        int queenCells
        bool markedQueenSeen
        int size
    }
    MESSAGE {
        int id PK
        int beek_id FK
        string toEmail
        string subject
        text body
        text html
        bool processed
        datetime createdDt
        datetime processedDt
        int attempts
        datetime lastTryDt
    }
    PICTURE {
        int id PK
        string title
        file img
        int beek_id FK
        int apiary_id FK
        int colony_id FK
        int inspection_id FK
        datetime uploadDt
        file thumbnail
    }
    PROFILE {
        int id PK
        int user_id FK
        string phoneNumber
        string bkRegistration
        text address
        int lastApiary_id FK
        int inspectPeriodSummer
        int inspectPeriodAutumn
        int inspectPeriodWinter
        int inspectPeriodSpring
        bool inspectHealthIndex
        bool inspectManualIndex
        bool inspectDiaryAdd
        bool commsWeeklySummary
        bool commsInspectionReminder
        datetime commsLstWeeklyEmail
        bool trackQueens
        int queenReplaceYears
    }
    QUEEN {
        int id PK
        int beek_id FK
        int colony_id FK
        string ref
        int year
        date emergedDt
        string markColour
        bool clipped
        string source
        string supplier
        string line
        int mother_id FK
        datetime introducedDt
        string status
        datetime statusDt
        text notes
    }
    SIZECHOICE {
        int id PK
        int size
        string type
        int value
        string text
    }
    TRANSFER {
        int id PK
        int colony_id FK
        datetime dt
        bool outgoing
        int transaction
        string beek_name
        string beek_registration
        string beek_email
        string beek_phone
        text beek_address
        text notes
        decimal cost
        string location
        int size
    }
    TREATMENT {
        int id PK
        int treatmentType_id FK
        int colony_id FK
        bool completed
        datetime insertDt
        datetime removeDt
        text trNotes
        int inspection_id FK
        int preVarroa
        int postVarroa
    }
    TREATMENTTYPE {
        int id PK
        string name
        string manufacturer
        bool organic
        bool requireRemoval
        int daysInHive
        string url
        text description
        text instructions
    }
```

`FK` fields link to the table named on the line, and `PK` is the table's
id. `User` is Django's user, showing only the fields bee-db uses.
`Config` and `SizeChoice` link to nothing:

- `Config`: settings and last-run times for the background process.
- `SizeChoice`: the wording for inspection numbers and weights, loaded
  from `beedb/sizeChoice.json`.

A picture must be linked to at least one of user, apiary, colony or
inspection. Deleting an apiary, colony or inspection deletes its pictures.

An `Extraction` is one honey harvest from an apiary, with an
`ExtractionColony` row for each colony the honey came from. Either the
honey was mixed (`Extraction.totalKg` set, each colony's `kg` empty) or
each colony was weighed (`totalKg` empty, every colony's `kg` set).

A `Queen` belongs to the beekeeper. `colony` is the colony she heads now,
and `mother` links her to another queen. Her history is in `Audit` rows
with `queen` set. See the [queen tracking specification](dev/queen-tracking.md).

## ArchiMate model

The same data model as an ArchiMate model:
[bee-db-data-model.xml](dev/bee-db-data-model.xml), in the Open Group's
ArchiMate Open Exchange Format (3.1). Import it into Archi with
**File → Import → Open Exchange XML Model**.

- **Data objects:** one for each table, documented with what it's for and
  its fields.
- **Composition:** deleting the parent deletes the child (`on_delete=CASCADE`).
- **Association:** every other link, pointing from the table that holds the
  link, named after the field.
- **View:** one view, "Bee-db data model", with every table laid out.

## Keeping it up to date

When a model changes, regenerate both and replace them in the docs:

```bash
docker compose run --rm -T web python manage.py datamodel --format mermaid
docker compose run --rm -T web python manage.py datamodel --format archimate > docs/dev/bee-db-data-model.xml
```

Paste the Mermaid output between the ```` ``` mermaid ```` fence and the
closing fence above. The command's descriptions of each table are in
`bee/beedb/management/commands/datamodel.py` (`DESCRIPTIONS`), with the view's
layout (`LAYOUT`). A new table goes on the bottom row of the view until
it's given a place in `LAYOUT`. The test `test_datamodel` fails if this
page or the ArchiMate file no longer match the models, or if a table has no
description.
