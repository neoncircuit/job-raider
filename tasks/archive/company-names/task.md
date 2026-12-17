# Task: Real Company Names for Company-Site Jobs

## Goal
A job from a company career site (Greenhouse, Lever, Ashby) shows the real company name, for example "Hudson River Trading", not the ATS board name "wehrtyou". The digest says "Open 1 day", not "Open 1 days".

## Problem
- The digest of 2026-12-15 showed four Hudson River Trading jobs with the company "wehrtyou". Their links go to `hudsonrivertrading.com`. A Lever job showed "kpler" in lower case.
- Cause: keyword discovery stores the board slug as the company name (`apps/backend-py/src/scrapers/company_sites/board_discovery.py`, `company=parsed.slug`). A target row without a name also uses the slug (`board_targets.py`). The readers then put that value on each job (`_common.py`, `company=company.strip() or slug`).
- A board slug can be unrelated to the company name. Making the slug look better ("Wehrtyou") does not fix this case.
- The Format digest code writes "Open " + days + " days" for every number, also 1.

```mermaid
flowchart TD
    B[Board row: provider, slug, company] --> Q{Name given by the user in a target?}
    Q -- yes --> U[Use the user name]
    Q -- no --> S{Stored name learned before?}
    S -- yes --> K[Use the stored name]
    S -- no --> P{Provider gives a name?}
    P -- "yes (for example Greenhouse board name)" --> L[Use it and store it on the board row]
    P -- no --> T[Tidy the slug: kpler to Kpler, my-co to My Co]
    U --> J[Jobs of this board get the name]
    K --> J
    L --> J
    T --> J
```

## Plan
The steps are in `handoff.md` (N0 to N5).

## Constraints & Context
- A name that the user typed in a target always wins. Never replace it.
- Get a provider name at most once for each board, and store it on the board row. The extra request counts against the run request cap (`_limited_fetch`). A failed name request does not stop the board read; the job uses the tidied slug.
- Find the provider name sources with one live request for each provider in a scratch script (Greenhouse board endpoint `name`, a `company_name` field on Greenhouse jobs, Lever and Ashby pages or APIs). Record what each one gives in `notes.md`. Use a source only when it is a field of a JSON API or a stable page element. If a provider has no reliable source, use the tidied slug for it.
- Unit tests use fixture payloads only. No network in unit tests.
- The digest change is in the Format digest code of `automation/n8n/morning-digest.json` only. Keep the rest of that code as it is.
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder (this includes the board store file). Never print a token or key.
- Never run `scripts/mypy_gate.py --update`. No full host paths in tracked files.

## Acceptance Criteria
- [x] Tests first (cases in `handoff.md`); record the red count.
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest.
- [x] R1. Name order: unit tests show user name, then stored name, then provider name, then tidied slug, for each provider that has a name source.
- [x] R2. One request: reading the same board twice makes one name request in all; a failed name request gives the tidied slug and the board jobs are still read.
- [x] R3. Tidy rules: `kpler` gives "Kpler", `my-co_labs` gives "My Co Labs", a slug that has capitals keeps them.
- [x] R4. Digest days: 1 gives "Open 1 day", 3 gives "Open 3 days"; the other digest tests still pass.
- [x] R5. Live, reviewer: a scratch script reads the Greenhouse board `wehrtyou` and the Lever board `kpler` through the readers (no saved store), and prints the company of the first job of each: "Hudson River Trading" and a readable Kpler name.
- [x] L1 (user). After the user publishes the new Format digest code in n8n, the next digest shows "Hudson River Trading" for those jobs and "Open 1 day" where it applies.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Status
`ready` (brief written 2026-12-15, for Cursor or opencode)
