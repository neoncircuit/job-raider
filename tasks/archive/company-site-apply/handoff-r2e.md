# Hand-over: Company Site Finder, Second Search Query (R2e)

For the coding agent, after `handoff-r2d.md`. Make a new branch, `task/company-site-r2e`, from `main` (commit db12490 or later), in the main checkout. Commit your work on that branch. Do not make a clone, a worktree, a new `.venv`, or a new `node_modules`. The workflow and guardrails of `handoff-r2.md` apply.

## Live-check finding (2026-12-08)

Two live checks on the same 15 MyCareersFuture jobs are in `notes.md` ("second run" and "third run"). Both gave 0 wrong links and 3 links of 15. Rule R2 needs at least 8. 6 of the 15 jobs are from recruitment agencies, so the most the finder can get is 9.

The cause is search coverage, not the domain rules. For most of the 6 missed jobs that are not from an agency, the 8 search results have no company host and no ATS host. All results are portals or job boards. The finder uses one query today (`company_site.py`, line 492):

```python
query = f"{name} {job_title} careers".strip()
```

The job title in the query pulls in job boards that copy the same title. A second query with the company name and a careers word only is more likely to return the company careers site.

```mermaid
flowchart TD
    Q1[Query 1: name + job title + careers] --> C1[Check results as today]
    C1 -- exact link --> R[Return the link]
    C1 -- careers link or none --> Q2{Exact link found?}
    Q2 -- no --> S[Query 2: name + careers]
    S --> D[Drop URLs already seen in query 1]
    D --> C2[Check new results with the same rules]
    C2 --> B[Best result: exact, then careers, then none]
```

## Changes

1. Red tests first. Write the fixture cases and tests below, run them, and see the new positive cases fail before you change the finder.
2. In `find_company_site` (`src/submission/company_site.py`), when query 1 gives no exact link, run query 2: `f"{name} careers"`. Use the cleaned company name, as query 1 does.
3. Query 2 results go through the same checks as query 1 results: portal skip, ATS or company-domain rules, page-title check for narrow matches, company-name check, and job-title match. Do not change those rules.
4. Drop a query 2 result when its URL is already in the query 1 results. Do not fetch the same URL two times.
5. Fetch limit: query 2 has its own limit of `max_fetch` pages. The total for one job is then at most `2 * max_fetch`.
6. Result order: an exact link from either query beats a careers link. A careers link from query 1 beats a careers link from query 2.
7. When query 1 gives an exact link, do not run query 2. This keeps the Tavily cost the same for those jobs.
8. When query 2 raises an error (`requests.RequestException` or `SearchBlockedError`), keep the query 1 result. Add the evidence line "second search failed". Do not set `search_failed` because of query 2 alone.
9. The `query` field of the result: the query that gave the link. For a "none" result, both queries joined with " | ".
10. The "none" evidence lists the skipped hosts from both queries, query 1 first. Use the same reasons as today.
11. Update the docstring of `find_company_site` for the second query.

## Fixture changes

The test helper `_run_case` returns `case["results"]` for every query today. Change it so that query 1 gets `results` and query 2 gets a new optional key, `second_results` (default: empty list). Cases cs-01 to cs-40 do not get `second_results`, so their results must not change.

New cases (made-up companies and hosts; labels before code):

| Case | Company | Query 1 results | Query 2 results and page | Expected |
|---|---|---|---|---|
| cs-41 | Corvane Robotics Pte Ltd | job boards only | `corvanerobotics.com/careers`, title "Careers \| Corvane Robotics" | careers |
| cs-42 | Tessaly Health Pte Ltd | job boards only | Lever page `jobs.lever.co/tessaly/...`, title equal to the job title, page names "Tessaly Health" | exact |
| cs-43 | Brightwell Logistics Pte Ltd | job boards only | `brightwellcapital.com/careers` (another company, same first word), title "Careers \| Brightwell Capital" | none |
| cs-44 | Ondra Systems Pte Ltd | `ondrasystems.com/careers` (careers page) | Greenhouse page with the exact job title for Ondra Systems | exact (from query 2) |
| cs-45 | Fenwick Data Pte Ltd | job boards only | portals and job boards only | none; evidence has hosts from both queries |

Also add these tests:

- Query 1 gives an exact link: the fake search is called one time only.
- Query 2 raises `SearchBlockedError`: the result keeps the query 1 result, `search_failed` is false, and the evidence has "second search failed".
- A URL in both result lists is fetched one time only.

## Decision rule (fixed before any code change)

- R1: cs-01 to cs-40 give the same level and URL as on commit db12490. 0 wrong links. cs-41 to cs-45 give their expected level.
- R5: the new tests fail before the change where the brief says they should, and pass after it.
- R4: backend black, ruff, mypy gate (0 new errors; never `--update`), full pytest. If no frontend file changes, the frontend checks are not needed.
- If a rule fails, report the numbers and stop; do not tune after the run.
- R2 (live check) is run by the reviewer after "Yes, apply it", on the same 15 jobs. Its pass rule does not change: 0 wrong links, at least 8 links of 15, 0 failed requests.

Record the results in `notes.md` and tick the R2e criterion in `task.md`. Commit only the files that this brief names and the new tests. Never `git add -A`.

## Review finding (2026-12-08)

The R2e work matches this brief except item 5. Black, ruff, the mypy gate (0 new), and 219 company-site and company-mission tests pass. Cases cs-01 to cs-40 are not changed. The labels of cs-41 to cs-45 match the table above.

Defect: query 1 and query 2 share one fetch counter (`attempted >= max_fetch` in `_process_hits`). When query 1 fetches `max_fetch` pages, query 2 cannot fetch any page. The docstring says that each query may fetch up to `max_fetch` pages, so the docstring is also wrong for the code today. Probe (made-up company, working tree on `task/company-site-r2e`):

| Query 1 results | Query 2 results | Result today | Expected |
|---|---|---|---|
| 5 Workable pages for the company with a different job title | 1 Lever page with the exact job title | none, evidence "jobs.lever.co: fetch limit" | exact, the Lever URL |

Fix:

1. Red test first: add the probe above as a unit test. Run it and see it fail.
2. Give query 2 its own fetch count, so that each query can fetch up to `max_fetch` pages. Keep `pages_attempted` and `pages_loaded` on the result as the totals for both queries.
3. Do not change anything else.

The decision rule above does not change. Record the result in `notes.md`.
