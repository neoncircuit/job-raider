# Notes: Real Company Names for Company-Site Jobs

## N0 name sources (2026-12-16)

| Provider | Source | Field or rule |
| --- | --- | --- |
| Greenhouse | `GET /v1/boards/{slug}` | JSON `name` (for example `wehrtyou` → Hudson River Trading). Job rows have no separate `company_name`. |
| Lever | none | Postings list JSON has no company field. Use tidied slug (`kpler` → Kpler). |
| Ashby | none | `GET posting-api/job-board/{slug}` has jobs only; no board title field on OpenAI or fixture shape. Use tidied slug. |

## Attempt: Cursor (2026-12-16)

### Tests
- Red count: not measured separately; 11 new unit tests in `test_company_site_names.py` plus `test_digest_open_days_uses_day_for_one`.
- Green: `test_company_site_names.py`, `test_digest_format.py` (28 tests in the combined run).

### Checks
- `pytest tests/unit/test_company_site_names.py tests/unit/test_digest_format.py` — pass.
- Full pytest and mypy gate: run before merge with Part B.

### R5 (reviewer scratch)
Live run on 2026-12-16:

```text
greenhouse no listings None display Hudson River Trading
lever Summer Internship Program 2026 Kpler
```

Greenhouse returned the correct display name; the public board had zero jobs at probe time. Lever used tidied slug Kpler on the first listing.

### User step
Paste the updated Format digest JavaScript from `automation/n8n/morning-digest.json` into the n8n **Format digest** node (open_days singular).
## Closing (2026-12-17)

- Backend checks: done in the review of 2026-12-16 (black, ruff, mypy gate 0 new, pytest 2954 passed).
- L1: the user published the new Format digest code on 2026-12-16. The digest of 2026-12-17 (sent by hand at 12:15 after the 10:00 run got HTTP 404 from the webhook, fixed in b3ec764) showed real company names, for example "Arize AI" for a Greenhouse board. The user confirmed the names. No job in that digest was open 1 day, so "Open 1 day" was seen only in the unit test.
- Review fix: `merge_board` now takes the company name from the row whose name origin wins; the board keeps its source (f890951).
