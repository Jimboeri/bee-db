# API Guide

The bee DB system exposes some API's which provide access to stored data.

## Access & authentication
The system used basic authentication with the same user name and password used to access details of the system. You do need to request access rights to the API, just email [Jim](mailto:jim@west.net.nz).

## Data format
Data is available in JSON

## Available API's
* [List of all treatment types](#list-treatment-types)
* [One treatment type, by id](#treatment-type-by-id)
* [Treatment types, by name](#treatment-types-by-name)

All addresses start with `https://beedb.west.net.nz/beedb/api/`. A request
that is not logged in is redirected to the login page (HTTP 302), not given
a 401.

### List treatment types

`GET treatmentType/`

Every treatment type, with a short set of fields:

```json
[
  {"id": 1, "name": "Bayvarol", "organic": false, "description": "..."}
]
```

### Treatment type by id

`GET treatmentType/view/<id>`

The full details of one treatment type, as a list with one item: `id`,
`name`, `manufacturer`, `organic`, `requireRemoval`, `daysInHive`, `url`,
`description` and `instructions`. An unknown id gives HTTP 400.

### Treatment types by name

`GET treatmentType/viewByName/?name=<name>`

The full details (same fields as above) of the treatment types with exactly
that name, as a list; an empty list if none match. Leaving out `name` gives
HTTP 400.
