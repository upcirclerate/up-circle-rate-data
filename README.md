# UP Circle Rate Data

Structured JSON circle rate schedules for Uttar Pradesh Sub-Registrar offices, used for offline-first syncing in the UP Circle Rate app.

## Directory Layout
- `up_catalog.json` — Master index of districts, Sub-Registrar offices, effective dates, and data versions.
- `<district_code>/sr_<srCode>_<office>_<year>.json` — Individual Sub-Registrar rate lists.
- `tools/` — Extraction, auditing, and JSON compilation scripts.
