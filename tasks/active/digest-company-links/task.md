# Task: Company Site Links in the Morning Digest

## Goal
A digest job shows a link to its page on the employer's own site when the app finds and verifies one. The user can then apply there and not on the job portal.

## Problem
- The digest has one link for each job, and that link usually goes to a job portal.
- The app can find the company page ("Find company site"), but only for one job at a time, after a click on the laptop. The user reads the digest on the phone.
- The finder was made for a user who looks at the result before a click. A test on the 10 jobs of 2026-12-30 (`notes.md`) gave 4 links: 1 exact job page and 3 careers pages. One careers page belongs to a different company with the same name in another country. One careers page is not confirmed. The digest needs a stricter rule than the button.

## Design

```mermaid
flowchart TD
    A[Format digest: selects the jobs and writes the full text] --> B[Find company links: one POST to the backend]
    B --> C{Job already from an official site?}
    C -- yes --> N[No search, no link]
    C -- no --> P{Job from a recruitment agency?}
    P -- yes --> N
    P -- no --> D{Result in the cache?}
    D -- yes --> F
    D -- no --> E[Search and verify the page<br/>limits: 90 seconds, 20 searches]
    E --> F{Page passes the Singapore rule?}
    F -- no --> N
    F -- yes --> G[Return the link and its type]
    G --> H[Add company links: puts the links in the text]
    N --> H
    B -- error or timeout --> H
    H --> I[Record sent jobs and send the digest]
```

### Part A: finder
1. The finder result gets a new field, `in_singapore`. It is true when the host ends in `.sg`, or when the page title or text contains the word "Singapore".
2. The finder reads letters with accents as plain letters. Now "Crédit" becomes the two words "cr" and "dit", and the search query is damaged.
3. All other behavior of the "Find company site" button stays the same.

### Part B: backend
1. New route: `POST /api/jobs/company-links`. The body is a list of 1 to 15 job ids. The reply has one entry for each job with a link: `job_id`, `url`, and `kind` (`job` or `careers`).
2. No search for jobs from Company site or Careers@Gov, or for jobs whose link already opens the company domain or its applicant system. They are already on an official site.
   - No search and no link for a job from a recruitment agency (added on 2026-12-31). The signs are: the MyCareersFuture industry code starts with 78, the job is posted on behalf of a company, the ad shows an agency licence or registration number, or the company name says it is an agency.
3. A link of the type `job` needs an exact job page with `in_singapore` true. A link of the type `careers` needs a careers page on a host that ends in `.sg`.
4. Limits for one call: 3 jobs at the same time, 90 seconds, and 20 web searches. A job starts only when at least 2 searches are left. A job without a result at the limit has no link.
5. The route uses the existing cache and the existing setting `enable_company_site_search`. A cached result without `in_singapore` counts as false.
6. The code goes in new files, because `src/api/routes/jobs.py` already has more than 800 lines.

### Part C: n8n workflow
1. Two new nodes come after "Format digest": "Find company links" (HTTP Request, 100-second timeout, continues on error) and "Add company links" (Code).
2. "Format digest" does not change. Its table rows already have the job ids in the order of the message. With no jobs, the route refuses the empty list, and the text does not change.
3. "Add company links" puts the new link at the end of the job block, after "View job": "Apply on company site" for `job`, and "Careers page" for `careers`. On an error, it returns the text with no change.
4. "Send digest" reads the text from "Add company links".

## Constraints & Context
- A wrong link is worse than no link.
- The order, the scores, and the selection of the jobs do not change.
- The digest is always sent, also when each search fails.
- The free Tavily plan gives 1,000 credits each month, and one basic search costs 1 credit. With 23 runs, 20 searches a run use at most 460. The board search of the company site source uses at most 10 a run (230). Total: at most 690, plus the button.
- After the quota ends, the app uses DuckDuckGo, which can block the search. Then the digest has fewer links.
- No way around bot protection. No automatic application.
- `digest-applied-buttons` changes the same workflow. Do one task at a time.
- Never read `.env`, `user_settings.json`, or the contents of a `data/` folder. No secrets and no full host paths in tracked files.

## Out of Scope
- Higher scores for jobs on company sites.
- A Workday reader, or more target companies.
- The "2027 Grads" title. `tasks/todo.md` has an item to hide or flag such roles when the graduation year does not fit. The user must decide that first.
- More links for initials such as NTU and CA-CIB. See `notes.md`.

## Acceptance Criteria
The limits are set before the measurement. If a rule fails, report the numbers and stop; do not tune after the run.

- [x] Tests first; record the number of failed tests before the change.
- [x] R1. Precision, before any n8n change: run Parts A and B on the first 30 jobs of the latest shortlist that are not from an official site, in 2 calls of 15. Open each link. Pass: 0 links to a different company or a different job.
- [x] R2. Use: R1 gives at least 3 links. With fewer links, stop and ask the user if the feature is still useful.
- [x] R3. Time and cost: each R1 call takes at most 95 seconds and uses at most 20 searches.
- [x] R4. Tests: a page of a company with the same name in another country gives no link; a job from an official site starts no search; the time and search limits stop the work; the disabled setting gives no links.
- [x] R5. Digest tests: with an error or an empty reply, the text is identical to the text without this feature; each link is at the correct job; 15 jobs with 15 links stay below 4,096 visible characters.
- [x] Checks pass: black, ruff, mypy gate (0 new errors), full pytest.
- [x] The published workflow is identical to the repository file.
- [ ] L1. Live: the next morning run sends the digest once, and each company link opens the correct page. The run of 2026-12-31 failed this check: see `notes.md`. Repeat it at the next run.
- [x] L2. No link goes to a recruitment agency, a different company, or a different job, for the digest jobs of 2026-12-31 and the next 15 jobs.
- [x] `docs/usage.md` and `CHANGELOG.md` describe the change.

## Order of Work
1. Parts A and B with tests.
2. The R1 to R3 measurement. Stop here if a rule fails.
3. Part C with tests. The user pastes the two nodes and publishes the workflow.
4. The live check at the next morning run.

## Status
`in-progress` (Parts A and B are built and R1 to R4 passed on 2026-12-30; Part C is built and published; L1 failed on 2026-12-31 because of an agency link; the agency rule is built, and L1 repeats at the next morning run)
