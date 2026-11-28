# Hand-over: Company Career Sites as a Job Source

For the coding agent (opencode or Cursor) that builds this task. Read, in this order: `CLAUDE.md`, `AGENTS.md`, `tasks/todo.md`, the recent sections of `docs/lessons.md` (at least "Red runs and applied patches" and "Checks the laptop cannot run"), then `task.md` in this folder.

## State on hand-over (2026-11-28)

```mermaid
flowchart LR
    P[Plan checked: K1a, K2a] --> S1[Step 1: ATS readers]
    S1 --> S2[Step 2: board list store and discovery]
    S2 --> S3[Step 3: company_sites scraper in the pipeline]
    S3 --> S4[Step 4: Settings, Pipeline checkbox, job card source]
    S4 --> S5[Step 5: live check by the user, user guide]
```

- Plan checked by the user: build option A (ATS public job-board APIs) with all three board sources: learned (finder cache), discovered (web search), and the user's target companies (Settings). The source is off by default, with a Settings switch and a source checkbox on the Pipeline page.
- No code written. Nothing committed for this task except the plan files.

## Steps (each through the workflow, one "Yes, apply it" per step or per pair of steps)

1. ATS readers in a new package, for example `apps/backend-py/src/scrapers/company_sites/`: Greenhouse, Lever, Ashby, SmartRecruiters, Workable. One interface (`read_board(slug) -> List[JobListing]`), the HTTP call injected so tests need no network. Before you write a reader, confirm the endpoint and its reply format in the provider's public documentation; record the link in `notes.md`. Do not guess endpoints.
2. Board list store: one record per board (provider, slug, company name, how it was found, date last read), kept under `data/` (the folder is git-ignored; never read its contents during the work beyond your own test folders). Discovery: per pipeline keyword, a DuckDuckGo search limited to ATS hosts, through `search_duckduckgo_html` in `src/generation/company_mission_search.py`, with a per-run cap. Learned boards: from the verified ATS results of the finder (`src/submission/company_site.py`, cache in `src/submission/company_site_cache.py`).
3. `company_sites` scraper registered in `src/scrapers/manager.py` behind an enable function, like `mcf_enabled()`. Add `JobSource.COMPANY_SITE` (`src/models/job_listing.py`) and its apply method (`_apply_method` in `src/pipeline/shortlist.py`: external site). Filter by keyword (title and description, whole terms; reuse `term_in_text` in `src/scoring/matcher.py`) and location (Singapore, or remote when the profile allows; see `src/utils/source_geography.py`). Record per-board counts and errors in the scrape stage metadata, as the other sources do. A per-run cap on boards and requests, and a polite delay between requests.
4. Settings: the source switch and a target-company field (name, or a careers or board link) in `src/api/settings.py` and the Settings page; the Pipeline page source checkbox; the job card and detail show the source as "Company site" and the apply link as "Apply on company site".
5. Live check by the user (rule R4), and a user guide section in `docs/usage.md` with a mermaid diagram.

## Decision rule (from `task.md`)
- R1: fixtures (recorded replies of constructed boards, about 25 jobs, written before the filter code): 0 jobs outside the location; at least 90 % of the matching jobs kept.
- R2: a malformed or empty reply gives 0 jobs and a recorded error, never a crash (test per reader).
- R3: a company-site job and its MyCareersFuture copy end as one job after the existing dedupe stage (test).
- R4: live check by the user.
- R5: CI checks pass; dry run stays the default; nothing submits a form.

## Workflow and guardrails
- Prove each change on a scratch clone with its own `.venv` and `node_modules`; never link a clone to this repository's environments. Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Red tests first, run with `--maxfail=100`. Full checks before you ask: backend black, ruff, the mypy gate (`apps/backend-py/scripts/mypy_gate.py`, 0 new errors; never `--update`), full `pytest` over `apps/backend-py/tests`; frontend eslint, tsc, vitest, prettier, build. The Playwright suites cannot start on this laptop; CI runs them, so read `docs/lessons.md` "Checks the laptop cannot run" and check what the E2E mock (`apps/frontend-ts/tests/e2e/support/mock-api.ts`, default reply `{}`) and the demo handlers (`apps/frontend-ts/src/demo/handlers.ts`, 501 for unknown routes) answer for every new route a page calls on load.
- Apply to `main` only after the user says "Yes, apply it". **Never push.** The user approves each push separately; a push on 2026-11-24 without approval left CI red.
- Commit only the files the change names; never `git add -A`.
- Only public, documented job-board endpoints and public pages; no sign-in; no CAPTCHA solving; follow robots.txt for any HTML page; keep request counts low.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder.
- Documentation in ASD-STE100 Simplified Technical English, with a mermaid diagram, no emojis, and no full host paths (`apps/backend-py/tests/unit/test_no_host_paths.py`).
- Do not change the scoring (`src/scoring/`) beyond reusing its helpers, and do not change the company-site finder's rules.
