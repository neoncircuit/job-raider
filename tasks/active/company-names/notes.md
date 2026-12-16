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