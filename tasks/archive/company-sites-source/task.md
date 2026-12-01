# Task: Company Career Sites as a Job Source

## Goal
Let the pipeline find jobs on company career sites directly, as a new source next to MyCareersFuture, JobStreet, and Careers@Gov. Jobs that a company posts only on its own site (or posts there first) then reach the shortlist, with the company posting as the apply link.

This is different from the company-site finder (`tasks/active/company-site-apply/`): the finder starts from a portal job and looks for its company page; this source starts from the user's keywords and finds jobs on company sites.

## Context (code reading, 2026-11-28)
- Sources: `src/scrapers/` (`mycareersfuture_scraper.py`, `jobstreet_scraper.py`, `careersatgov_scraper.py`, `jsearch_scraper.py`, `linkedin_scraper.py`), registered in `src/scrapers/manager.py` behind an enable function each (`mcf_enabled()` and others). `ScraperManager.search_all` runs each source per keyword and records per-source results and errors in the stage metadata. `JobSource` (`src/models/job_listing.py`) lists the sources.
- Later stages already work across sources: deduplication, the profile filter, scoring, `AppliedGuard` (job ID, URL, then company and title).
- Reusable: the DuckDuckGo search and page fetch (`src/generation/company_mission_search.py`), the ATS host list and company checks of the finder (`src/submission/company_site.py`), and the finder's per-job cache of verified company pages (`data/company_sites/`).
- Most applicant tracking systems (ATS) publish a public job-board API made for job listings, with JSON: Greenhouse, Lever, Ashby, SmartRecruiters, Workable. One request gives all open jobs of one company. Workday and SuccessFactors have no simple public API.

## Options

```mermaid
flowchart TD
    K[Pipeline keywords and location] --> B[Company board list]
    B --> B1[Learned: verified ATS pages from the finder cache]
    B --> B2[Discovered: web search for ATS boards that match the keywords]
    B --> B3[Your list: target companies in Settings]
    B1 --> A[Read each board through the ATS public API]
    B2 --> A
    B3 --> A
    A --> F[Keep jobs that match the keywords and the location]
    F --> J[JobListing, source company_site, apply link = company posting]
    J --> P[Existing stages: dedupe with portal copies, filter, score, applied guard]
```

| Option | What it does | Reliability | Effort |
|---|---|---|---|
| A. ATS public job-board APIs | Reads the open jobs of each company board in the list through the ATS's own public API (JSON). Filters by keyword (title, description) and location (Singapore, or remote when the profile allows). | High: structured data, the right company by design, no HTML parsing | Medium |
| B. Careers pages with JobPosting data | For companies without a supported ATS: fetches the careers page and reads the schema.org `JobPosting` data that many sites embed for search engines. Follows robots.txt. | Medium: only sites that embed the data | Medium |
| C. General web crawler | Follows links on any careers site and reads HTML. | Low: every site differs, slow, robots and site-rule issues | Large; not recommended |

Recommendation: A in this task, with three ways to build the board list (B1, B2, B3). B as a later task, if the live runs show that many target companies use no supported ATS. Not C.

How the board list grows:
- B1 Learned: each "Find company site" result on a supported ATS adds that board, so the list grows as you use the app.
- B2 Discovered: per keyword, a web search limited to ATS hosts (for example Greenhouse boards that mention the keyword and Singapore). New boards are kept for later runs.
- B3 Your list: a Settings field for target companies (a company name, or a careers or board link).

## Choices for the user (recommendation first)
- K1. Board list sources: (a) B1, B2, and B3 together (recommended); (b) B3 only (your list, no web search); (c) B1 and B3 (no discovery search).
- K2. Default: (a) the source is off by default, with a Settings switch and a source checkbox on the Pipeline page, like the other sources (recommended until the live check passes); (b) on by default.
- K3. Who builds it: (a) this session; (b) the opencode or Cursor agent, from a hand-over file in this folder.

## Proposed steps
1. ATS readers (Greenhouse, Lever, Ashby, SmartRecruiters, Workable): one small module each, behind one interface; tests with recorded JSON replies, no network in CI.
2. Board list store (learned, discovered, your list) with the date last read; discovery search through DuckDuckGo with a per-run cap.
3. `company_sites` scraper in `ScraperManager`: keyword and location filter, `JobSource.COMPANY_SITE`, per-board results and errors in the stage metadata, a per-run cap on boards and requests, a polite delay.
4. Settings switch and target-company field; Pipeline source checkbox; job cards and detail show "Company site" as the source and "Apply on company site" as the apply link.
5. Live check by the user; user guide section.

## Decision rule (fixed before any code change)
- R1. Fixtures (recorded replies of constructed boards, about 25 jobs): the keyword and location filter keeps the right jobs, with 0 jobs outside the location and at least 90 % of the matching jobs kept.
- R2. Every reader turns a malformed or empty reply into "0 jobs" with a recorded error, never a crash (tests).
- R3. Deduplication: a company-site job and its MyCareersFuture copy end as one job (test with the existing dedupe stage).
- R4. Live check by the user, with the source on: the run records boards read, jobs found, and jobs kept; the user reads the company-site jobs on the shortlist and judges whether they fit; no job from a wrong company.
- R5. CI checks pass; dry run stays the default; nothing submits a form.

## Constraints & Context
- Only public, documented job-board endpoints and public pages; no sign-in; no CAPTCHA solving; follow robots.txt for any HTML page; keep request counts low.
- The search sends keywords and the location to DuckDuckGo, as the company research does; no profile data.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder.

## Acceptance Criteria
- [x] Plan checked by the user, with K1 to K3 chosen (2026-11-28: "Approve, hand over": K1a all three board sources, K2a off by default, K3b built by the opencode or Cursor agent from `handoff.md`).
- [x] Step 1: ATS readers on `main` (2026-11-28; apply commit, scratch staging removed).
- [x] Step 2: board list store + learned + discovery (+ target URL rows).
- [x] Steps 3 to 4 through the workflow (scratch clone, red tests first, CI checks, "Yes, apply it"), then the step 5 fixes, blocked searches, Tavily search, target board priority, and the Settings split.
- [x] R1 to R3 measured; R4 live check by the user (`run_b477c9961cbb` and `run_5794d52ffe23`: 6 jobs scored 50 or more).
- [x] Pushed after approval; CI passes; user guide updated; folder archived (2026-12-01).

## Status
`handed over` (2026-11-28; see `handoff.md`)
