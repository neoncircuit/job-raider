# Notes: company-site-apply

Planned 2026-11-20 from the user's request: friends say that portal applications can go unseen by HR, so the user wants to apply on company websites.

## Code reading (2026-11-20)

```mermaid
flowchart LR
    S[MCF scraper: source_url, company name, UEN] --> A[_apply_method: external_site]
    A --> D[Job detail: Apply on MyCareersFuture, Applied Elsewhere?]
    D --> E[POST /applications/external] --> G[AppliedGuard]
```

- `apply_method`: `apps/backend-py/src/pipeline/shortlist.py` `_apply_method`; MCF, JobStreet, Careers@Gov, and JSearch give `external_site`. `AppliedGuard.annotate_job_dicts` sets `already_applied`.
- Job detail apply row: `apps/frontend-ts/src/components/jobs/job-detail.tsx` (portal link, Copy Link, Simulate Apply for others, Save, Applied Elsewhere?).
- MCF scraper keeps no company website or apply URL; `metadata.mcf_uen` only.
- Submitters: only LinkedIn Easy Apply; unreachable because the detector never gets HTML. Seen: `_has_easy_apply` in `detector.py` loops over the characters of each indicator string; if HTML were ever passed, almost every page would count as Easy Apply. A latent bug, not part of this task.
- Company research to reuse: `src/generation/company_mission_search.py` (DuckDuckGo HTML search, `fetch_page`), `company_mission.py` (`registrable_domain`).
- Generated files: `results_dir/resumes/{job_id}.pdf/.docx`, `results_dir/cover_letters/{job_id}.txt`; no endpoint serves them.

## Hand-over (2026-11-20)

User decision: the sprint goes to the Cursor agent. Done here: the plan check (K1a, K2a, K3a) and 20 labelled fixture cases (`fixture-cases.json`, written before any code). The next agent starts from `handoff.md`. No code written; nothing committed for this task.
- Update (2026-11-20): the user chose the opencode agent for this sprint for now, to see how it goes; bigger tasks may move to Cursor later.

## S1 finder (2026-11-20, scratch clone)
- Fixtures moved to `apps/backend-py/tests/fixtures/company_site/cases.json`; labels unchanged.
- Red first: `apps/backend-py/tests/unit/test_company_site_finder.py` failed on the missing module (ModuleNotFoundError).
- Finder: `apps/backend-py/src/submission/company_site.py`, search and fetch injected.
- Green: 37 tests in the new file. Full backend unit suite: 2436 passed. mypy gate: 0 new errors. black and ruff clean.
- Rule R1 on the 20 fixture cases: 0 wrong links; exact posting found in 8 of 8 cases that have one (100 %, threshold 80 %).
- One bug found by the red test run: portal check used the registrable domain, so `mycareersfuture.gov.sg` was not seen as a portal. Fixed by checking every host label.
- Not yet done in S1: per-job cache, `GET /jobs/{job_id}/company-site`, the `enable_company_site_search` setting, and its Settings page switch.

## S1 cache, route, setting, Settings switch (2026-11-20, scratch clone)
- Red first: `test_company_site_cache.py` (module missing), `test_company_site_route.py` (3 of 4 failed; the 404 case passed because the route did not exist yet), `test_company_site_setting.py` (failed), and the vitest file `tests/app/settings/company-site-setting.test.tsx` (3 of 3 failed).
- Green: cache and service in `src/submission/company_site_cache.py` (one JSON file per job under `data/company_sites/`; unsafe job IDs hashed); route `GET /api/jobs/{job_id}/company-site?refresh=` in `src/api/routes/jobs.py` (search runs in a worker thread); setting `cost_limits.enable_company_site_search`, default on, next to `enable_company_mission`; Settings switch with label "Company site search".

## S1 review fixes (2026-11-20, scratch clone)
- Fixture cases added (labels of cs-01 to cs-20 unchanged): cs-21 (another company's ATS posting with the same title; our company named only as a client in the text; expected none), cs-22 (Software Engineer job against the same company's Senior Software Engineer posting; expected none).
- Red first: cs-21 and cs-22 gave wrong links; `search_failed` missing; a failed search was cached.
- Fix 1: an ATS page must name the company in its title, or the first company word (at least four letters) must start a word of the URL. The text check still applies.
- Fix 2: a page title that adds a seniority word (senior, sr, lead, principal, staff, manager, director, head) that the job title lacks is rejected. Control test: a Senior job still matches a Senior posting.
- Fix 3: `CompanySiteResult.search_failed`; the cache does not store a result with `search_failed`; real "none" results are still cached.
- R1 on 22 cases: 0 wrong links; exact 8 of 8; careers 2 of 2.

## S1 second review fixes (2026-11-20, scratch clone)
- Fixture case cs-23 added: "Acme Logistics" job against an "acmerobotics" ATS board with the same title; the text mentions logistics; expected none. Red: it gave a wrong link under the prefix rule.
- Fix 1 (URL rule): a whole-token rule replaces the prefix rule. Some URL word must equal the first k company words joined (k = 1, 2, ...). A single first word needs at least four letters.
- Fix 2 (cache): a "none" where every fetched candidate page failed to load (pages attempted > 0, pages loaded = 0) is not cached. A "none" with at least one loaded and rejected page is cached. A "none" with no page fetched (for example portal-only results or no results) is cached as before. `CompanySiteResult` gains `pages_attempted` and `pages_loaded`.
- R1 on 23 cases: 0 wrong links; exact 8 of 8; careers 2 of 2.

## S2 apply pack (2026-11-20, scratch clone)
- Red first: `apps/backend-py/tests/unit/test_application_files.py` (module missing); `apps/frontend-ts/tests/components/company-site-action.test.tsx` and `application-files.test.tsx` (components missing).
- Green: `src/submission/application_files.py` (fixed file names under `data/results/`; job IDs must be plain; kinds `cv_pdf`, `cv_docx`, `cover_letter`); routes `GET /api/jobs/{id}/application-files` and `GET /api/jobs/{id}/application-files/{kind}` (attachment, 404 when missing).
- Frontend: `CompanySiteAction` (Find company site, working state, labelled link "Apply on company site" or "Company careers page", "Search again"); `ApplicationFiles` (downloads or "not generated yet"); both in `job-detail.tsx`.

## S3 tracking (2026-11-23, scratch clone)
- Red first, frontend: `tests/lib/track-company-site.test.tsx` (hook missing); `company-site-action.test.tsx` (no "Applied on company site" button); `application-files.test.tsx` (cover letter text still the old wording). Test mocks of `use-jobs` in `job-detail.test.tsx` and `job-detail-layout.test.tsx` gained the new hook.
- Backend: `tests/unit/test_company_site_tracking.py`. The three tests passed on the first run, because the existing `POST /api/applications/external` already stores `application_method` and metadata, and `AppliedGuard` matches the portal copy by job ID. R3 is therefore pinned by tests, with no backend code change: the portal copy is marked applied (`annotate_listings`), and the pipeline filter removes it (`filter_unapplied`).
- Green: hook `useTrackCompanySiteApplication` in `src/lib/hooks/use-jobs.ts` (records method "Company site", metadata `company_site_url` and `company_site_level`, then invalidates the applications query); button "Applied on company site" next to the verified link; apply pack cover letter text now says that letters that need review are on the Cover Letter page.
- Addition (2026-11-23): the tracking metadata also carries `source_url` (the portal listing URL, when set) and `description` (when not empty), as `useMarkAppliedElsewhere` does. Red first: the hook test's expected metadata gained both fields and failed before the change.

## S4 user guide (2026-11-23, scratch clone)

The user guide section "Apply on the company site" is in `docs/usage.md`, after the Jobs search features. A step in "Discover then review on Jobs" points to it. The Jobs line and the Settings line in the page list also point to it.

The section covers the two link levels, the message when nothing is verified, that a wrong link is not guessed, Search again, the Company site search switch and what the search sends, the Application files downloads, and Applied on company site.

Proof on a scratch clone with its own `.venv` and `node_modules`:

- `apps/backend-py/tests/unit/test_no_host_paths.py`: 21 passed.
- Full backend suite: 2563 passed, 1 warning.

The live check (rule R2) is still open. This text is not on main. Wait for "Yes, apply it". Do not push. No code change.

## S4 live check, rule R2 (2026-12-08)
Run from the Jobs page on the dev servers (branch `task/letter-voice-format`, which has all of the company-site code from `main`). The saved shortlist (33 jobs) has only Company site jobs, so a live search was made: MyCareersFuture only, profile targets, fresh graduate on, 46 results. The finder ran on the top 15 jobs (and 3 more for diagnosis) through `GET /api/proxy/jobs/{id}/company-site`.

| Measure | Result | Rule R2 |
|---|---:|---|
| Wrong-company links | 0 of 15 | 0: passed |
| Exact or careers-page links | 0 of 15 | at least 8: failed |
| Searches that failed | 0 of 15 | none |

- Every result was "none" with the evidence "no verified page among 8 search results". The search worked (Tavily in the app).
- 6 of the 15 jobs are posted by recruitment agencies. For these, "none" is the correct result.
- For the other jobs, the finder fetched 0 or 1 page. It fetches a result only when the host is a known ATS host, or when the first label of the domain is the whole cleaned company name (`_is_company_domain`). Companies with an acronym or brand domain cannot match (for example a university at `nus.edu.sg`, a law firm at an acronym domain, a company that hires on a separate brand domain).
- The result evidence does not say which hosts were skipped, so the cause for each job cannot be shown from the app. A scratch run of the search without the app's environment got "DuckDuckGo search blocked (HTTP 202)", so DuckDuckGo alone is not a working backup today.

### Defect found: old result shown for the next job
`CompanySiteAction` keeps the result in component state (`company-site-action.tsx`), and `job-detail.tsx` renders it without `key={job.id}`. After a search on one job, the next job shows the same result with no new request. When the first job has a link, the next job shows "Apply on company site" with the first company's URL: a wrong-company link. Seen live: job 2 showed job 1's "No company page was verified" message; the network log had no request for job 2.

## R2 fixes (2026-12-08, branch `task/company-site-r2`)

```mermaid
flowchart TD
    A[Part 1: result belongs to one job] --> B[Part 2a: skipped-host evidence]
    B --> C[Part 2b: seven labelled cases]
    C --> D[Part 2c: wider candidate rule]
    D --> E[R1: 30 cases, 0 wrong links]
    E --> F[R4 checks passed]
    F --> G[R2 live check waits for the user]
```

### Part 1
The company-site result and the application-file list stay on the screen when the user selects another job. A slow reply for the first job can also land on the second job.

The red tests failed first. After the fix they pass. The job detail gives each control `key={job.job_id}`. Each control also clears its own state when the job id changes. A reply is kept only when it is still the request for the job on the screen. No search runs for the new job until the user clicks.

Other job-detail results (classification, trust, cover letter, job-fit explanation) read a cache key that includes the job id. They do not show the previous job. The deep-check box is a user choice. It does not store a result. It was left as it is.

### Part 2a
A "none" result lists each skipped host and one reason: portal, not an ATS or company domain, fetch failed, company not named, title does not match, or fetch limit. The line has the host name only. Job detail shows those lines under "No company page was verified."

### Part 2b labels, written before the finder change
The three positive cases failed first (level `none`). The four traps already returned `none`. Labels of cs-01 to cs-23 were not changed.

| Case | Why it is in the set | Label |
|---|---|---|
| cs-24 | Acronym domain. The page names the full company and the job title. | exact |
| cs-25 | Same acronym on another company's site. The page does not name the full company. | none |
| cs-26 | Hiring page on a separate brand domain. The page names the full company. The title has a careers word. | careers |
| cs-27 | Domain is the company first word. The page names the full company. | careers |
| cs-28 | First-word domain of another company. The page names a different company. | none |
| cs-29 | Job-news page on an unknown domain. It names the company and the job title. | none |
| cs-30 | The listed company is a recruitment agency. Results are portals and the agency job list. | none |

### Part 2c
A host is fetched when it is a known ATS host, or when a host label relates to the company. A label relates when it equals the company name with spaces removed, when it equals an acronym of the company words (the words of, and, and the are left out; a long first word can also give one later letter, so Northbridge can match `nbit`), when it equals the first company word of at least four letters, or when it contains that word but does not start with it. A longer name that only starts with the first word, such as `orionhealthcare` for Orion, is not a match. A page on an unknown domain is not fetched. A link is still returned only when the fetched page names every word of the cleaned company name.

### Rule results
- P1: the job-switch tests pass. No existing frontend test changed its expectation.
- R1: 30 fixture cases. 0 wrong links. cs-24, cs-26, and cs-27 match their labels. cs-01 to cs-23 match the same labels as before. The four new traps stay `none`.
- R4: backend black (440 files unchanged), ruff, mypy gate (177 known errors, 0 new; `--update` was not run), pytest 2811 passed. Frontend eslint (0 errors; one existing warning in `public/mockServiceWorker.js`), tsc, vitest 467 passed, prettier, and the Next.js build.
- R2: not run. The brief says the user runs it after "Yes, apply it".

The search provider was not changed. The earlier live check used Tavily. A search outside the app still saw DuckDuckGo HTTP 202. This session did not run a new live search.

## R2b domain rule (2026-12-08, branch `task/company-site-r2`)

```mermaid
flowchart TD
    H[Search result host] --> P{Portal?}
    P -- yes --> X[Skip]
    P -- no --> A{ATS host or full-name domain?}
    A -- yes --> K[Checks as before]
    A -- no --> N{Initials, first word, or hiring prefix?}
    N -- no --> X
    N -- yes --> T{Page title names every company word?}
    T -- no --> X
    T -- yes --> K
```

The previous domain rule treated a job board as a company site when the host contained the first company word. The new labels were written first. Before the finder change, cs-31 returned exact and cs-32 to cs-37 returned careers. That was 7 wrong links. 8 tests failed and 53 passed.

The finder now keeps an ATS host and a host label equal to the full company name. The other matches are only:

- the label equals the first company word, and that word has at least four letters;
- the label is one hiring prefix plus that word (`lifeat`, `join`, `careersat`, `workat`, `jobsat`);
- the label equals the initials of the company words, without of, and, and the, and the initials have at least three letters.

Initials no longer take a letter from inside the first word. The acronym case cs-24 now uses `nit` for Northbridge Institute of Technology. Its level stays exact. A page found by one of the three matches above must name every company word in the page title. If it does not, the skip reason is "company not named in the page title".

| Case | Why it stays none |
|---|---|
| cs-31 | `jobsinsingapore.com` contains a place word. It is not the company name. |
| cs-32 | `mysingaporejobs.com` contains the same place word. |
| cs-33 | `bigdatajobs.com` contains a common word. |
| cs-34 | `international-careers.com` has the word "national" inside a longer word. |
| cs-35 | `theglobaljobs.com` contains a common first word. |
| cs-36 | `jobsasia.com` contains a region word. |
| cs-37 | `has.com` is another company's initials. The title is "Has Studio". The page text names this company, so the title check is what rejects it. |

### Rule results
- R1: 37 fixture cases. 0 wrong links. cs-01 to cs-23 and cs-25 to cs-30 keep the same level and URL. cs-24 stays exact, and its host is now the real initials. cs-31 to cs-37 are none.
- R4: backend black (440 files unchanged), ruff, mypy gate (177 known errors, 0 new; `--update` was not run), pytest 2820 passed. Frontend eslint (0 errors; one existing warning in `public/mockServiceWorker.js`), tsc, vitest 467 passed, prettier, and the Next.js build.
- R2: not run. It still waits for the user after "Yes, apply it".

## R2c main host label (2026-12-08, branch `task/company-site-r2`)

```mermaid
flowchart LR
    U[Result URL] --> M[Main label before the public suffix]
    M --> N{Initials, first word, or prefix plus first word?}
    N -- yes --> T[Page-title check, as today]
    N -- no --> X[Skip: not an ATS or company domain]
```

The narrow domain rule compared every host label. A city subdomain or a public suffix could match the first company word. Only the page-title check stopped the fetch. A job-board page with a matching title could still return a careers link.

The three new labels were written first. Before the finder change, cs-38 and cs-39 returned careers. That was 2 wrong links. 3 tests failed and 63 passed. cs-40 already returned careers.

The finder now uses `_main_host_label`: the label just before the public suffix, with a fixed set of two-level suffixes (`com.sg`, `edu.sg`, and the list in `company_site.py`). Narrow matches compare only that label. The full-name rule and the ATS rule are unchanged.

| Case | Expected | Why |
|---|---|---|
| cs-38 | none | Main label `jobboard`, not `singapore`. |
| cs-39 | none | Main label `hiring`, not `asia`. |
| cs-40 | careers | Main label `harbourline` under `com.sg`. |

### Rule results
- R1: 40 fixture cases. 0 wrong links. cs-01 to cs-37 keep the same level and URL as on commit 7f1b947. cs-38 and cs-39 are none. cs-40 is careers.
- R4: backend black (440 files unchanged), ruff, mypy gate (177 known errors, 0 new; `--update` was not run), pytest 2828 passed. No frontend file changed in the finder work; frontend checks were not rerun.
- R2: not run. It still waits for the user after "Yes, apply it".

## R2 live check, second run (2026-12-08, main at f99e93c)

```mermaid
flowchart LR
    S[Live search: MyCareersFuture, profile targets, fresh graduate] --> T[Top 15 jobs]
    T --> F[Finder with refresh=true]
    F --> L[3 links, all correct]
    F --> N[11 none]
    F --> E[1 server error]
```

Run from the Jobs page on the dev servers. The search returned 35 results (3 expired results hidden). The finder ran on the top 15 jobs through `GET /api/proxy/jobs/{id}/company-site?refresh=true`. The search provider was Tavily in the app.

| Measure | Result | Rule R2 |
|---|---:|---|
| Wrong-company links | 0 of 15 | 0: passed |
| Exact or careers-page links | 3 of 15 | at least 8: failed |
| Requests that failed | 1 of 15 (HTTP 500) | none: failed |
| Links for jobs not posted by an agency | 3 of 9 | reported only |

The three links were checked by hand. Each page names the listed company.

- An ATS job page (Greenhouse) for the same job title: exact.
- A careers page on a domain equal to the company name: careers.
- A careers page on a domain equal to the company first word (`user.com.sg`): careers.

6 of the 15 jobs are posted by recruitment agencies. For these, "none" is the correct result.

### Misses for the other 6 jobs
- A university job: HTTP 500. The finder fetched a page, and `extract_main_content_text` in `company_mission_search.py` (line 307) raised `AttributeError: 'NoneType' object has no attribute 'get'` on a tag with no attributes. `find_company_site` does not catch an error from `fetch`, so one bad page stops the whole request.
- One company had its careers host in the results (`careers.hcltech.com`). It was skipped as "not an ATS or company domain". The main label `hcltech` is the company initials plus a common word. The current rule does not accept it.
- Four companies had no company or ATS host in their 8 search results. All results were portals or job boards.

### Decision
Rule R2 failed. The task rule says: report the numbers and stop; do not tune after the run. No code change was made. Possible next work, for the user to decide:

1. Fix the HTTP 500: catch a fetch or parse error per result and record it as "fetch failed". This is a defect, not tuning.
2. Search coverage: the query gives few company hosts. A second query (for example the company name plus "careers") can give more candidates.
3. Domain rule: decide if a main label that starts with the initials, such as `hcltech`, is safe. This needs new labelled traps first.

## R2d page parse crash (2026-12-08)

```mermaid
flowchart TD
    H[Search result] --> F[fetch_page]
    F --> X[extract_main_content_text]
    X --> D{Tag already removed?}
    D -- yes --> S[Skip the tag]
    D -- no --> K[Check class, id, role]
    F -- unexpected error --> E[Finder records fetch failed and tries the next result]
```

Cause: `extract_main_content_text` listed all tags, then removed cookie parents. Child tags stayed in the list and had no attributes, so `node.get` raised `AttributeError`. `find_company_site` did not catch errors from `fetch`, so one bad page returned HTTP 500.

Red tests failed first (2 failed). After the fix they pass.

| Test | Before | After |
|---|---|---|
| Cookie banner with a child inside | AttributeError | Text contains `Hello world`, not banner text |
| First fetch raises, second loads | AttributeError from finder | `none` with `apply.workable.com: fetch failed` in evidence; second page tried |

### Rule results
- R1: 40 fixture cases. 0 wrong links. Same level and URL as before this change.
- R5: the two new tests pass. Existing company-mission and company-site tests pass with no expectation change.
- R4: backend black (440 files unchanged after format), ruff, mypy gate (177 known errors, 0 new; `--update` was not run), pytest 2830 passed.
- R2: not run. The reviewer runs it again after "Yes, apply it".

Out of scope for this work: domain rules, search query, fixture labels. Search coverage and `hcltech`-style domains stay for a later decision.

## R2 live check, third run (2026-12-08, main at ceaa90f, after R2d)

Same 15 jobs as the second run, same route, `refresh=true`. The backend reloaded the R2d code before the run.

| Measure | Result | Rule R2 |
|---|---:|---|
| Wrong-company links | 0 of 15 | 0: passed |
| Exact or careers-page links | 3 of 15 | at least 8: failed |
| Requests that failed | 0 of 15 | none: passed |
| Links for jobs not posted by an agency | 3 of 9 | reported only |

- The university job now returns HTTP 200 with an exact link on the university careers host (`careers.nus.edu.sg`, main label equals the initials). The page title names the job title and the university. The R2d fix removed the crash.
- The Greenhouse link and the first-word careers link are the same as in the second run.
- The company with the name domain (second run: careers link) got none. Its 8 search results had no company host this time. Tavily results change from run to run, so the link count changes by one or two jobs.

Rule R2 failed again on the link count. The cause is search coverage: most jobs not posted by an agency get no company or ATS host in the 8 results. No code was changed after the run. The next work (a second search query, or a wider domain rule) needs a decision from the user.

## R2e second search query (2026-12-08)

```mermaid
flowchart TD
    Q1[Query 1: name + job title + careers] --> C1[Same checks as today]
    C1 -- exact link --> R[Return the link]
    C1 -- no exact link --> Q2[Query 2: name + careers]
    Q2 --> D[Skip URLs already seen in query 1]
    D --> C2[Same checks, up to max_fetch more pages]
    C2 --> B[Exact from either beats careers; careers from Q1 beats Q2]
    Q2 -- blocked or network error --> K[Keep Q1 result; evidence notes second search failed]
```

Red tests failed first (cs-41, cs-42, cs-44, and three behavioural tests). After the finder change they pass.

| Case | Expected | Role |
|---|---|---|
| cs-41 | careers from company domain | Query 2 after job-board-only query 1 |
| cs-42 | exact on Lever | Query 2 exact posting |
| cs-43 | none | First-word trap on another company |
| cs-44 | exact from query 2 | Careers from Q1, exact from Q2 wins |
| cs-45 | none | Skipped hosts from both queries |

### Rule results
- R1: cs-01 to cs-40 unchanged (0 wrong links). cs-41 to cs-45 match labels (0 wrong links).
- R5: query 1 exact skips query 2; blocked query 2 keeps query 1 with `second search failed`; duplicate URL fetched once; all 81 finder tests pass.
- Review fix (2026-12-08): each query has its own `max_fetch` budget; `pages_attempted` stays the total across both queries. Red probe test added (5 Workable misses in query 1, exact Lever in query 2).
- R4: black, ruff, mypy gate (0 new errors), pytest 2839 passed.
- R2: not run. The reviewer runs it again after "Yes, apply it".

## R2 live check, fourth run (2026-12-09, main at d42d566, after R2e)

The browser state from the earlier runs was lost when the dev servers stopped. The same live search was run again (MyCareersFuture only, profile targets, fresh graduate on). The job IDs are stable, so the same 15 jobs were used. Two of them are now marked expired; "Show expired" was turned on to find them.

```mermaid
flowchart LR
    J[Same 15 jobs] --> Q1[Query 1]
    Q1 -- exact --> E[3 links]
    Q1 -- careers --> C1[1 link]
    Q1 -- no exact --> Q2[Query 2]
    Q2 --> C2[4 more careers links]
    Q2 --> N[8 none]
```

| Measure | Result | Rule R2 |
|---|---:|---|
| Wrong-company links | 0 of 15 | 0: passed |
| Exact or careers-page links | 7 of 15 | at least 8: failed |
| Requests that failed | 0 of 15 | none: passed |
| Links for jobs not posted by an agency | 5 of 9 | reported only |

Links (each page checked by hand):

| Job owner | Level | Host | From | Check |
|---|---|---|---|---|
| Software company (initials domain) | careers | `activateinteractivecareers.activate.sg` | query 2 | page title names the full company |
| Digital engineering company | exact | Greenhouse board | query 1 | title "AI Engineer at SimplifyNext"; a newer posting than in run three |
| University | exact | `careers.nus.edu.sg` | query 1 | title names the job and the university |
| IT services company | careers | `itcan.biz/career` | query 2 | title names the company |
| UX research company | careers | `user.com.sg/careers` | query 1 | title names the company |
| Recruitment agency (2 jobs) | careers | `legacy.jobster.io/find-jobs` | query 2 | title "Jobster"; the page does not name the Singapore company. Probably the agency's own job list, but not proven. |

- Query 2 gave 4 of the 7 links.
- The other 8 jobs: 4 recruitment agencies, and 4 companies with no company or ATS host in either query (the HCL careers host was again skipped by the domain rule).
- If the two agency links are not counted, the count is 5 of 15.

Rule R2 failed on the link count (7 of 15, rule at least 8). No code was changed after the run. The link count went from 3 to 7, with 0 wrong links in all four runs. The next step needs a decision from the user.

## Closure (2026-12-09)

```mermaid
flowchart LR
    R[Fourth live check: 7 of 15 links, 0 wrong] --> U{User decision}
    U -- close below the target --> A[Task archived]
```

Rule R2 was not met: 7 links of 15 against the target of at least 8. The user decided to close the task at this result (2026-12-09). This is a user decision below the target, not a pass.

Reasons on record:

- 0 wrong-company links in all four live checks, and in all 45 fixture cases.
- The link count went from 0 (first check) to 7 with the R2 to R2e changes. 5 of the 9 jobs not posted by an agency get a link.
- The remaining misses are mostly search coverage: no company or ATS host in the results of either query.

Open ideas, not planned: accept a main label that starts with the company initials (for example `hcltech`), with labelled traps first; prove that an agency job-list host belongs to the listed agency.

Lesson for future live checks: the search provider returns different results between runs, so one job can gain or lose a link with no code change. A pass rule near the measured count needs more than one run.
