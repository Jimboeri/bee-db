# Data model

How the main tables relate. Every beekeeper's data hangs off their user:
`User → Apiary → Colony → Inspection`. The models are in
`bee/beedb/models.py`.

``` mermaid
erDiagram
    USER ||--o{ APIARY : "beek"
    USER ||--|| PROFILE : "user"
    USER ||--o{ AUDIT : "beek"
    USER ||--o{ DIARY : "beek"
    USER ||--o{ MESSAGE : "beek"
    USER ||--o{ FEEDBACK : "beek"
    USER ||--o{ PICTURE : "beek"
    APIARY ||--o{ COLONY : "apiary"
    APIARY ||--o{ AUDIT : "apiary"
    APIARY ||--o{ DIARY : "apiary"
    APIARY ||--o{ PICTURE : "apiary"
    APIARY ||--o{ EXTRACTION : "apiary"
    EXTRACTION ||--o{ EXTRACTIONCOLONY : "extraction"
    COLONY ||--o{ EXTRACTIONCOLONY : "colony"
    PROFILE }o--|| APIARY : "lastApiary"
    COLONY ||--o{ INSPECTION : "colony"
    COLONY ||--o{ TRANSFER : "colony"
    COLONY ||--o{ AUDIT : "colony"
    COLONY ||--o{ AUDIT : "colony1"
    COLONY ||--o{ DIARY : "colony"
    COLONY ||--o{ TREATMENT : "colony"
    COLONY ||--o{ PICTURE : "colony"
    INSPECTION ||--o{ TREATMENT : "inspection"
    INSPECTION ||--o{ PICTURE : "inspection"
    TRANSFER ||--o{ AUDIT : "transfer"
    TREATMENT }o--|| TREATMENTTYPE : "treatmentType"
```

Not shown, because they link to nothing:

- `Config`: settings and last-run times for the background process.
- `SizeChoice`: the wording for inspection numbers and weights, loaded
  from `beedb/sizeChoice.json`.

A picture must be linked to at least one of user, apiary, colony or
inspection. Deleting an apiary, colony or inspection deletes its pictures.

An `Extraction` is one honey harvest from an apiary, with an
`ExtractionColony` row for each colony the honey came from. Either the
honey was mixed (`Extraction.totalKg` set, each colony's `kg` empty) or
each colony was weighed (`totalKg` empty, every colony's `kg` set).
