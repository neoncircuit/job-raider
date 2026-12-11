# Current Priorities

## Active Focus
- [ ] Laptop as the workstation until the desktop upgrades; start each laptop session from `tasks/active/laptop-workstation/task.md`.
- [ ] Refresh the public demo so it shows the current app, then publish it; the user wants to send the link to a contact (`tasks/active/demo-refresh/`; published 2026-12-04, waits on the user's check on another device).

## Next Up
- [ ] Scoring config file: `config/scoring_config.yaml` is not loaded by any code, but `DOCKER.md` says that it holds the scoring weights and thresholds. The weights are in `src/scoring/matcher.py`. Load the file or remove it, and correct `DOCKER.md` (`tasks/archive/project-scoring/notes.md`, Closure).
- [ ] CV writer for smaller GPUs: `qwen2.5:3b` passed the CV checks with half the GPU memory and time (`tasks/archive/lighter-writer/`). The user decides on a default change; measure the model changes per CV first.

## Done
- [x] Project scoring in fresh graduate mode: project points come from the relevance of each project to the whole job text, and jobs that ask for 3 or more years are capped; fixtures: NDCG@10 0.8621 to 0.9455, not-relevant jobs at 50 or more 7 to 0 of 43; live: project mean 5.9 to 16.1, passed scores 50 to 89 (was 50 to 63); the user judged the fit good enough (`tasks/archive/project-scoring/`; done 2026-12-11)
- [x] Misattribution detection gaps: a project written as a workplace ("At <project>, I ...") is flagged, and the target job line ("the ... role at <company>") is no longer a false alarm; rescore of 780 letters: 9 of 9 flagged, role-word false alarms 4 to 0, 92 of 92 other findings kept; repair replay 27 of 27 clean; the live letter had no workplace wording (`tasks/archive/misattribution-detect/`; done 2026-12-11)
- [x] Misattribution rewrite: the named critique and the paragraph repair (attempt 2b, 55 of 68 fixed) fix a project placed at an employer; attempt 1 failed its rule and was a partial improvement; the 2026-12-05 live failure is covered by misattribution-detect; live letter 2026-12-11 had no misattribution (`tasks/archive/misattribution-rewrite/`; done 2026-12-11)
- [x] Proofread false alarms: no overclaim or weak-overlap flag for a sentence about the company, and the role check accepts title variants; the company-sentence fix passed in a live letter, the title-variant fix is covered by unit tests only (`tasks/archive/proofread-false-alarms/`; done 2026-12-11)
- [x] Proofread copy: a "Copy results" button and an analysis PDF for the proofread panel, and a panel section for misattributed sentences; the user pasted a live report (`tasks/archive/proofread-copy/`; done 2026-12-11)
- [x] Radar brand mark: the radar logo replaces the R mark in the dashboard, the browser icons and the README; closed by the user without the hand checks of the browser tab, the size renders and the README view (`tasks/archive/brand-radar/`; done 2026-12-11)
- [x] Letter voice and format: letters speak in the first person and have no section labels or markdown; a deterministic label cleanup and a third-person hard-fail check; attempt 3 passed all four rules over 3 runs per arm (final third-person letters 19.7 to 3.3 per 130, label letters 4.7 to 0), and the user letter check passed (`tasks/archive/letter-voice-format/`; done 2026-12-11)
- [x] Apply on the company site: job details find the job on the company site or its ATS, or the company careers page; skipped hosts listed with reasons; second search query; the result belongs to one job; closed by the user below the live-check target: 7 of 15 links (target 8), 0 wrong links in four live checks (`tasks/archive/company-site-apply/`; done 2026-12-09)
- [x] LLM import cycle: the response cache moved from `src/utils` to `src/llm`, so `utils` no longer imports `llm`; the old code failed a fresh import of `src.utils` with a partial-initialization error; archify: the import-cycle error is gone (180 to 179 findings), no behaviour change (`tasks/archive/llm-import-cycle/`; done 2026-12-06)
- [x] Letter overclaim: a capability claim that the CV does not support (deploy, production, launched forms) is a hard-fail issue and triggers the grounding rewrite; 12 of 65 first drafts had one, the rewrite cleared 6 of 6 with no new hard-fail issues; first task on a task branch (`tasks/archive/letter-overclaim/`; done 2026-12-04)
- [x] Usability follow-ups: "Generate again" for a cover letter in job details, repeatable "Suggest from CV" (temperature 0), help line under "Use profile targets" (`tasks/archive/usability-follow-ups/`; done 2026-12-03)
- [x] Cover letters keep personal projects apart from employers and the target company, and contain no em dashes; live check: two letters with neither error (`tasks/archive/letter-project-attribution/`; done 2026-12-03)
- [x] No-jobs notice names the failed source: when every search fails, the run notice says the job source did not answer and suggests trying again later (`tasks/archive/no-jobs-notice/`; done 2026-12-02)
- [x] Job-title target keywords from the CV: "Suggest from CV" on the Profile page picks from 29 common job titles, upload uses the same code; live run with the saved titles: 33 jobs scored 50 or more (was 8), top 84 (`tasks/archive/cv-target-keywords/`; done 2026-12-02)
- [x] Small clean-ups: the old "Phase 36 to 44" feature list removed from the end of `setup.sh` (its Next steps now name the optional `TAVILY_API_KEY`); the manual checklist health check uses `/api/health` (done 2026-12-01)
- [x] Company career sites as a job source: ATS board reads, target companies and keyword discovery, Tavily search with DuckDuckGo as the backup, target boards read first, Settings cards with Search again; live run: 14 jobs kept, 6 scored 50 or more (`tasks/archive/company-sites-source/`; done 2026-12-01)
- [x] Ghost job signals: MyCareersFuture jobs keep the original posting date and repost count; job cards show "Open N days" (more than 30 days) and "Reposted Nx", label only; live run: 7 of 62 scored jobs possibly stale, the 3 labelled shortlist jobs match the MyCareersFuture API (`tasks/archive/ghost-job-signals/`; done 2026-11-29)
- [x] Source list on the Pipeline and Jobs pages: no built-in LinkedIn and JSearch list while the real list loads; "Loading sources..." and "Sources unavailable" with Retry; the Jobs selection follows the real list (commit f8733bc; done 2026-11-29)
- [x] Scoring calibration (fresh graduate mode): per-run score and filter counts, senior roles capped, whole-word internship check, MyCareersFuture levels, Min Score 50 in fresh graduate mode; same 68 jobs: 1 passed to 21 passed, no senior titles, most fit (user) (`tasks/archive/scoring-calibration/`; done 2026-11-16)
- [x] Job details readable on laptop screens: one scroll area and a fixed Apply row; description area 40 to 414 px at 1366 x 768 (`tasks/archive/responsive-job-detail/`; done 2026-11-15)
- [x] Lighter writer on the laptop: letters stay on `qwen2.5:7b` (neither `qwen2.5:3b` nor `llama3.2:3b` passed); for CVs `qwen2.5:3b` passed and `llama3.2:3b` failed; low-memory guide section (`tasks/archive/lighter-writer/`; done 2026-11-15)
- [x] `setup.sh` ignores a carriage return when it reads `API_KEY`: env files with Windows line endings and an empty key now get a generated shared key (`tasks/archive/setup-env-crlf-key/`; done 2026-11-15)
- [x] Lean setup for 16 GB RAM: `make app` (production frontend, backend without reload), `docs/low-memory-guide.md`; laptop run 168 s against 204 s for 3 letters, committed memory peak 4.5 GB lower, paging peak halved (`tasks/archive/lean-setup/`; done 2026-11-15). Closes the Next Up item "RAM during make dev".
- [x] Ollama load timeout: the client loads the model first with a 600 s timeout, so the 120 s chat timeout no longer cancels a slow load and the retry no longer starts it again; laptop run: 0 cancelled loads, 0 timeouts, 3 letters in 218 s (`tasks/archive/ollama-load-timeout/`; done 2026-11-15)
- [x] Relative paths in documentation: no full host paths in tracked files; `test_no_host_paths.py` fails CI on a new one (`tasks/archive/relative-paths-in-docs/`; done 2026-11-14)
- [x] Setup on a fresh machine: `setup.sh` and `make dev` find a suitable Python or install `.python-version` into `.tools/` with a pinned uv (no sudo); checked on the laptop (`tasks/archive/python-version-setup/`; done 2026-11-14)
- [x] One local model in GPU memory at a time by default, with a Settings switch; the no-op VRAM guard removed (`tasks/archive/one-model-at-a-time/`; done 2026-11-14)
- [x] Cover letters: stock-phrase polish after every rewrite (Review & rewrite and the grounding rewrite) (`tasks/archive/letter-rewrite-polish/`; done 2026-11-14)
- [x] Pipeline searches each keyword (was: all keywords at once, 0 jobs), a run with no jobs stops with a warning, Request Cancel hidden after a run (`tasks/archive/scrape-keyword-search/`; done 2026-11-14)
- [x] CVs: checked rewrite of stock-phrase sentences (26 to 2 of 65 CVs, no new accuracy flags) (`tasks/archive/cv-stock-phrase-rewrite/`; done 2026-11-14)
- [x] CV eval suite: `main.py eval resume` with a `qwen2.5:7b` baseline (`tasks/archive/cv-eval-suite/`; done 2026-11-13)
- [x] LinkedIn country hosts such as `sg.linkedin.com` are accepted and stored as `www.linkedin.com` (`tasks/archive/linkedin-country-hosts/`; done 2026-11-13)
- [x] The local `.venv` uses the CI versions of black, ruff, mypy, and the mypy stubs, pinned in `requirements.txt` (`tasks/archive/ci-type-check-pins/`; done 2026-11-13)
- [x] Cover letters and CVs that do not sound generic: stock-phrase detector, checked sentence rewrite for letters, stock-phrase count for CVs (`tasks/archive/generic-phrasing/`; done 2026-11-13)
- [x] Review follow-up (2026-10-18), Steps 0 to 5 (`tasks/archive/review-follow-up/`; closed 2026-11-12)
- [x] CI E2E jobs install Chromium without `apt` and the Ubuntu mirror (`tasks/archive/ci-playwright-mirror/`; done 2026-11-12)
- [x] Move to the WSL file system (ext4), and make dev creates, repairs, and updates the environments (`tasks/archive/dev-deps-repair/`; done 2026-11-11)
- [x] One split view for `make dev` with mprocs (`tasks/archive/make-dev-split-view/`; done 2026-11-10)
- [x] Hardware fit: file-size floor and one unit (`tasks/archive/hardware-fit-floor/`; done 2026-11-10)
- [x] Local cleanup (2026-11-10): the Step 5 leftovers `frontend-py/` (521 MB of `.venv` and caches) and `apps/backend-py/src/database/` (`__pycache__` only) are deleted. `apps/frontend-ts/node_modules` had root-owned folders in WSL (`@types`), so `npm install` failed with EACCES; it was deleted from Windows and rebuilt with `npm ci` (lockfile unchanged, `@types/node` 24.19.2, tsc and 378 unit tests pass).
- [x] Stable Jobs page E2E search (`tasks/archive/jobs-e2e-flake/`; done 2026-11-10)
- [x] Self-hosted fonts (`tasks/archive/self-hosted-fonts/`; done 2026-11-10)
- [x] Local models table on a phone (`tasks/archive/phone-model-table/`; done 2026-11-09)
- [x] Step 6: Hardware fit with llmfit, optional and recommended (`tasks/archive/step-6-llmfit/`; done 2026-11-09)

*(Agent Note: When starting a task above, ensure a corresponding folder exists in `tasks/active/`)*
