# Notes: company-sites-source

Planned 2026-11-28 after the user explained that "company sites" meant a job source that searches company career sites, like the pipeline does with the portals (not only the finder for one portal job). Plan checked: K1a, K2a; handed over to the opencode or Cursor agent (`handoff.md`).

## Step 1: ATS reader endpoints (2026-11-28)

Each reader was checked against the provider's public documentation before code. Step 1 uses only these URLs.

| Provider | HTTP request | Documentation |
| --- | --- | --- |
| Greenhouse | `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true` | https://developers.greenhouse.io/job-board.html#list-jobs |
| Lever | `GET https://api.lever.co/v0/postings/{site}?mode=json&limit=100&skip={skip}` (EU: `api.eu.lever.co`) | https://github.com/lever/postings-api |
| Ashby | `GET https://api.ashbyhq.com/posting-api/job-board/{JOB_BOARD_NAME}` | https://developers.ashbyhq.com/docs/public-job-posting-api |
| SmartRecruiters | `GET https://api.smartrecruiters.com/v1/companies/{companyIdentifier}/postings?limit=100&offset={offset}` | https://developers.smartrecruiters.com/docs/endpoints |
| Workable | `GET https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true` | Workable career-site widget API (public JSON) |

## Step 5: posting text in list replies (2026-11-29)

Live check 1 showed Lever list rows carry more than the introduction field. Each reader uses the fullest text the documented list endpoint returns:

| Provider | List reply fields used for description |
| --- | --- |
| Greenhouse | `content` with `?content=true` (unchanged) |
| Lever | `descriptionPlain` or `description`, then each `lists` item (`text` plus `content`), then `additionalPlain` or `additional` |
| Ashby | `descriptionPlain`, else `descriptionHtml` (unchanged) |
| Workable | `description` with `?details=true` (unchanged) |
| SmartRecruiters | No description on the list endpoint (title only; unchanged) |

Lever field order matches https://github.com/lever/postings-api (list posting object).

```mermaid
flowchart LR
  S[Board slug and provider] --> R[read_board]
  R --> F[Injected fetch]
  F --> G[Greenhouse API]
  F --> L[Lever API]
  F --> A[Ashby API]
  F --> SR[SmartRecruiters API]
  F --> W[Workable widget API]
  G --> J[JobListing list]
  L --> J
  A --> J
  SR --> J
  W --> J
```

## Step 1: design

- Package path (on apply): `apps/backend-py/src/scrapers/company_sites/`.
- Entry point: `read_board(provider, slug, *, company, fetch) -> BoardReadResult`.
- HTTP is injected as `FetchFn = (url) -> (status, body)` so CI never calls the network.
- Listings use `JobSource.OTHER` and `metadata.ats_provider` until step 3 adds `JobSource.COMPANY_SITE`.
- Rule R2: malformed, empty, or non-200 replies yield zero listings and a short `error` string; tests cover each reader.
- Per-row `JobListing` validation failures (for example an invalid apply URL) increment `BoardReadResult.skipped_rows` and do not drop the rest of the board.
- Board slug must match `^[A-Za-z0-9._-]{1,100}$` before any HTTP call; invalid slugs return `invalid board slug` with no fetch.
- Lever and SmartRecruiters stop after 20 full pages (`pagination cap: 20 pages`); partial listings are kept.
- **SmartRecruiters:** the public postings list API does not include job description text; step 3 keyword filtering must match on **title** (and later detail fetch if added), not description.

## Step 1: scratch clone proof (2026-11-28)

Step 1 applied on `main` (2026-11-28). The staging folder `scratch-s1/` was removed after apply.

Proof before apply (scratch clone, isolated `.venv`):

| Check | Result |
| --- | --- |
| `test_company_sites_readers.py` | 29 passed |
| full backend pytest | 2608 passed |

Proof on `main` after apply:

| Check | Result |
| --- | --- |
| black (company_sites + new test) | pass |
| ruff | pass |
| mypy gate | 0 new errors |
| `test_company_sites_readers.py` | 29 passed |
| full backend pytest | 2608 passed |

No push for this step (per handoff).

## Step 1: apply set (when approved)

Copy from `scratch-s1/` into the repository, then **delete** `tasks/active/company-sites-source/scratch-s1/` (local scratch scripts only; do not commit that folder).

**Commit only:**

- Everything under `apps/backend-py/` that step 1 adds (package, fixtures, tests).
- Task tracking: `tasks/active/company-sites-source/notes.md`, `task.md`, and the step report section at the end of `handoff.md`.

**Do not commit:** `tasks/active/company-sites-source/scratch-s1/`.

Paths to copy before delete:

- `scratch-s1/src/` → `apps/backend-py/src/scrapers/company_sites/`
- `scratch-s1/tests/fixtures/company_sites/` → `apps/backend-py/tests/fixtures/company_sites/`
- `scratch-s1/tests/unit/test_company_sites_readers.py` → `apps/backend-py/tests/unit/`

## Step 2: board list (in progress on `main`, not committed)

```mermaid
flowchart TD
  L[Finder cache data/company_sites] --> P[parse_ats_board_url]
  D[DuckDuckGo site: ATS hosts] --> P
  T[Target URLs step 4 Settings] --> P
  P --> S[BoardStore data/company_site_boards/boards.json]
  S --> R[Step 3 read_board per row]
```

| Piece | Module |
| --- | --- |
| Models and merge | `board_models.py` (`BoardSource`, `CompanySiteBoard`) |
| URL to provider + slug | `board_url.py` (path only; `eu` for Lever EU; strict Greenhouse hosts) |
| JSON store + `last_read_at` | `board_store.py` (corrupt file quarantined, not overwritten) |
| Learned from finder cache | `board_learned.py` |
| Discovery (injected search) | `board_discovery.py`, cap default 10 searches/run |
| Target row from URL | `board_targets.py` (Settings in step 4) |

Tests: `tests/unit/test_company_site_boards.py` (tmp paths only; never reads git-ignored `data/` in CI).

## Step 1: agent reports

Formal step 1 report (scratch proof, rule status, git state): end of `handoff.md`, section **Agent report: Step 1 (2026-11-28)**. Re-run proof with `sync-to-clone.sh` and `prove-s1.sh` before apply if staging changed.
## Review (2026-12-01)

The company career sites source works end to end. It reads Greenhouse, Lever, Ashby, SmartRecruiters and Workable boards, finds boards for target names and keywords by web search, and keeps Singapore jobs that match a keyword phrase.

```mermaid
flowchart LR
    T[Target companies card] --> N[name search: Tavily, DuckDuckGo backup]
    K[pipeline keywords] --> D[keyword discovery]
    N --> B[board list: targets first]
    D --> B
    B --> R[read up to 20 boards]
    R --> F[Singapore and phrase filter]
    F --> J[Jobs page: Company site]
```

Live results:
- `run_b477c9961cbb`: 10 Tavily searches, 20 boards, 9 jobs kept, 6 scored 50 or more (top 84).
- `run_5794d52ffe23`: Search again sent DBS Bank and Hudson River Trading back to search, ShopBack was read first, 14 jobs kept, 6 scored 50 or more.

What changed on the way (see `handoff.md` for each brief and review):
- DuckDuckGo blocked this machine after about 3 searches. Blocks are now detected, names stay waiting, and the error is in the run record. Tavily is now the main search provider, with DuckDuckGo as the backup.
- Target boards are read before discovered boards, so new boards cannot push them past the cap.
- Settings has separate "Company career sites" and "Target companies" cards. "Search again" saves at once.

Open items, not part of this task:
- Keywords: "Computer Science Graduate" found 0 jobs in every run. The user plans new keywords (AI, LLM, Data Engineer, Data Analyst, Data Scientist, Software Engineer, Software Developer).
- Hudson River Trading has a Greenhouse board whose slug does not match its name. Add the board link to Target companies.
- Discovery finds boards outside Singapore (for example SpaceX). They use board reads but add no jobs.

Distillation: no new permanent rule for `docs/`. The workflow lessons (check live run settings first) are already in `docs/lessons.md`.
