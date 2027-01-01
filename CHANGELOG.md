# Changelog

All notable changes to Job Raider are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
while remaining on **0.x** (MINOR = feature checkpoint, PATCH = fix-only).

The product version lives in the root `VERSION` file. Annotated git tags
`vX.Y.Z` are the release checkpoints (CI may publish Docker images on `v*`).

`0.1.0` is a **retroactive checkpoint** of the product as of commit `5732673`.
It includes substantial work completed before Cursor-assisted sessions (the
original pipeline and dashboard), not only later cover-letter and Singapore
board work. We do not invent earlier `v0.0.x` tags for that history.

## [Unreleased]

- The morning digest message can show Telegram **Applied** buttons. A tap records the job for **applied elsewhere** before the next digest. `make taps-token` and `make taps-up` run the listener; `morning.sh` syncs taps and attaches buttons after the digest webhook.
- LinkedIn is no longer in the default sources of a Discover run, the morning digest, and the job search. LinkedIn refused most searches, and its rules do not allow automated access without permission. JSearch still finds jobs that are posted on LinkedIn. LinkedIn stays in the source list on the Jobs and Pipeline pages, but it is not selected.
- A Discover run leaves out jobs that are already closed, so the Telegram digest and the Jobs page do not show them as new. A job stays open until the end of its closing date. An ad that says "less than 2 years" now gives "Asks for 0-2 years", and years after "preferably" are not a requirement.
- A job in the Telegram digest shows "Apply on company site" or "Careers page" when the app finds and verifies the page of the employer. A job from a recruitment agency has no such link, because the site of the agency is not the site of the employer. If the search fails, the digest does not change. "Find company site" now reads company names with accents correctly.
- The Telegram digest adds up to 5 jobs that invite fresh graduates, on top of the usual 10. AI jobs come first in both lists. A fresh graduate run also searches the entry-level jobs on MyCareersFuture. A title such as "AI Engineer Graduate" or "No Exp required" now counts as "Graduates welcome".
- n8n for the morning digest is updated from 2.50.9 to 2.50.20.
- Each job in the Telegram digest now has an experience line, also when the ad states no years. The years rule also reads "Experience: 3 years" and "3+ years building web apps", for the job cards and the years cap too.
- `scoring_config.yaml` is removed. No code read it, so a change in it had no effect. The documentation now names the real location of the scoring weights.
- Security updates for Next.js, pypdf, transformers and filelock.
- The Telegram digest skips a job when a job with the same company and title was sent in the last 30 days, also from the same source with a new id.
- Each job in the Telegram digest shows the years of experience that the job ad asks for, and "Graduates welcome" when the ad says so.
- `setup.sh` asks if the computer is the laptop or the desktop. Only the laptop sends the morning digest. `make device` shows or changes the choice.
- Company-site jobs use the Greenhouse board title when it is available, a stored name on the board row, or a tidied slug. The Telegram digest writes "Open 1 day" for a single day open.
- Run status and the Pipeline Live Monitor show per-source scrape health (searches, failed, skipped, listings, first error). The morning digest adds a "Sources with errors" line when a source fails or is skipped.
- Default discover sources exclude JobStreet; Careers@Gov is on by default when its feed is available. JSearch stops further searches after HTTP 403 or 429. MyCareersFuture runs serially and retries 504 and time-outs. `make sources-check` probes each source with one small search.
- `setup.sh` installs Playwright Chromium system packages through the backend `.venv` when `sudo` is available.
- The morning digest runs from a secured n8n webhook, not from an n8n schedule. `morning.sh` calls the webhook once per weekday before 18:00. A catch-up Windows task at 10:00 and at sign-in covers a late laptop start; the wake task stays at 09:50 on plugged-in power only.
- In fresh graduate mode, a job titled Senior, Sr, Staff, Principal, Head, or Director is capped and does not pass, also when the listing states Entry Level. "Lead" alone does not cap an Entry Level job. Mid Level jobs with a plain title stay in the results.
- Each job in the Telegram digest shows its source (for example LinkedIn, MyCareersFuture or Company site) after the score.
- The Telegram digest is easier to read: a header with the date and job count, then one block per job (bold title, company, score and age, and a "View job" link), with no link preview.
- The digest wake task runs only when the laptop is plugged in: it does not start on battery, so the laptop does not wake in a bag.
- A Windows task file can wake the laptop at 09:50 on working days so the morning digest can run at 10:00. The digest schedule is 10:00, and the Telegram messages do not add the n8n attribution line.
- A local n8n service in WSL can send the morning shortlist to Telegram. It starts a discover run only, and it does not submit an application.
- The target-company proofread rule flags a project only when the sentence states past work at the company that receives the letter. A link to that company's needs is not a finding.
- Cover-letter proofread flags a project written as a workplace (for example "at Finch Classifier") and no longer flags the target job line ("the Product Engineer role at Copperline Transit").
- Find company site clears its result when you open another job. When no page is verified, the message lists each skipped host and the reason.
- Find company site opens an acronym domain, a first-word domain, or a hiring brand such as lifeat plus the company word on the main host label only. A city subdomain or a public suffix that contains a company word is not opened. The page title must name the full company.
- Cover letters speak in the first person and have no section labels or markdown. A letter that names the candidate in its body is a hard-fail issue ("Letter not in first person") and gets the grounding rewrite. Label lines such as "**Concrete Hook:**" are removed from the letter text.
- Cover letters put each personal project in its own paragraph. When a project is still placed at an employer after the rewrite, the repair splits that paragraph into a work paragraph and a project paragraph, and keeps the split only when the checks pass.
- The LLM response cache now lives in the llm package, so the utils package no longer imports the llm package.
- The proofread check skips a sentence about the reader or the company when it has no first-person word and no quantity. The role check accepts a hyphen, a bracket note, or a suffix. The company check accepts a hyphen.
- Proofread results can be copied as plain text and exported in analysis PDF files.
- Demo scraped-today badges and filters now follow the visitor's local calendar date.
- Cover-letter grounding rewrites project work as separate from employers when misattribution remains.
- Cover letters with unsupported capability claims now trigger grounding rewrite and reject the claim if it remains.
- Replaced the raid-chevron dashboard mark and browser icon with the radar brand mark.

## [0.2.0] - 2026-09-05

Feature checkpoint after landing VERSION plumbing, cover-letter QC exports,
claim-direction grounding, profile PDF, and skills radar on `main`.

### Added

- Root `VERSION` file as product semver source of truth; FastAPI and
  `/api/version` read it; Docker images copy it to `/app/VERSION`.
- `CHANGELOG.md` and documented bump/tag release ritual.
- Cover letter **Export full analysis** (JSON) plus letter-only PDF export.
- Cover letter mission **Sources** citations when company-mission grounding passes.
- Profile **Download PDF** structured summary export.
- Evidence-weighted skills radar with relative scaling on Profile.
- Cover letter result strip shows LLM token usage (in/out when available).
- Safe cover-letter model A/B harness (`scripts/compare_cover_letter_models.py`)
  for `qwen2.5:7b` vs `qwen3.5:4b` only.

### Fixed

- Fabricated-technology checks ignore honest disclaimers and learn-intent
  phrasing (claim-direction aware).
- JobMatcher fit breakdown lists only active weight categories (no phantom
  education/projects zeros in standard mode).

## [0.1.0] - 2026-08-21

Baseline annotated tag on `5732673` (cover-letter Phase A–C ship). First formal
semver tag for the monorepo. App metadata had already advertised `0.1.0`
without a git tag.

### Pre-Cursor foundation

Work that defined Job Raider before Cursor-assisted development (captured from
the early commit history and product surface; initial tree was even labeled
informally as “Job Raider v1.0” in the first commit message):

- End-to-end job pipeline: scrape/aggregate, dedupe, filter, score, generate,
  and submit (with dry-run).
- Multi-platform aggregation (LinkedIn Playwright, JSearch, and related boards).
- Heuristic relevance scoring, scam/trust signals, and fresh-graduate scoring mode.
- Hybrid RAG (BM25, cross-encoder rerank, RRF) and ChromaDB-backed matching.
- Two-model resume selection/writing (local Ollama + optional cloud fallbacks).
- Resume analysis, LinkedIn profile analysis, and Easy Apply automation paths.
- Cover letter generation with validation (early pipeline-integrated path).
- Multi-agent career coaching API, DISC assessment, and technical interview trainer.
- Next.js dashboard (themes, Jobs, Dashboard, Settings) and FastAPI backend monorepo.
- Docker Compose stack, MLflow as a shared service, CI greening, and test infrastructure
  (pytest, Vitest, Playwright).

### Also included in this checkpoint

Shipped on `main` by the tag tip (after the foundation above), still part of
`v0.1.0`:

- Singapore job sources (MyCareersFuture, JobStreet SG, Careers@Gov delayed catalog).
- Applications tracker hardening (applied-elsewhere, interview lifecycle, listing links).
- Cover letter local-first drafting improvements, optional review/rewrite, and
  deterministic proofreading with severity-weighted grounding.
- Cover letter Phase B opt-in company-mission grounding and Phase C JD
  application-instruction detection (length asks and inclusion URLs).
- Opt-in classic cover letter style; paste-JD shared structuring; appearance
  color schemes and related UI polish.
- App-wide datetime prefs and resume Technical Skills extraction hardening.

### Notes

- Formal tags start at `v0.1.0`. Earlier informal “v1.0” wording in the first
  commit is historical only; the project stays on intentional **0.x** semver
  until a deliberate `1.0.0` stability cut.
- Root `VERSION` and changelog plumbing may land in commits after the tag tip;
  the product label for this checkpoint remains `0.1.0` until the next release.

[Unreleased]: https://github.com/neoncircuit/job-raider/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/neoncircuit/job-raider/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/neoncircuit/job-raider/releases/tag/v0.1.0
