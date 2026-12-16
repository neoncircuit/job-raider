# Notes: Source Health for the Morning Discover Run

## Evidence (2026-12-16, from the backend log)

Source: `journalctl --user -u job-raider-api` for the runs of 2026-12-14, 2026-12-15 and 2026-12-16. Each run is 5 sources x 7 keyword searches. Each row is a count of searches with that result.

| Day | Source | Searches | Result |
|---|---|---|---|
| 2026-12-14 | linkedin | 7 | browser will not start (`libasound.so.2` missing) |
| 2026-12-14 | jsearch | 6 / 1 | HTTP 429 Too many requests / HTTP 403 not subscribed |
| 2026-12-14 | jobstreet | 7 | HTTP 403 block page |
| 2026-12-14 | mycareersfuture | 6 / 1 | HTTP 504 / client time-out |
| 2026-12-14 | company_site | 7 | 0, 0, 1, 3, 3, 10, 20 listings |
| 2026-12-15 | linkedin | 7 | browser will not start |
| 2026-12-15 | jsearch | 5 / 2 | HTTP 429 / HTTP 403 not subscribed |
| 2026-12-15 | jobstreet | 7 | HTTP 403 block page |
| 2026-12-15 | mycareersfuture | 6 / 1 | client time-out / 15 listings |
| 2026-12-15 | company_site | 7 | 0, 0, 0, 1, 2, 4, 6 listings |
| 2026-12-16 | linkedin | 7 | browser will not start |
| 2026-12-16 | jsearch | 6 / 1 | HTTP 429 / HTTP 403 not subscribed |
| 2026-12-16 | jobstreet | 7 | HTTP 403 block page |
| 2026-12-16 | mycareersfuture | 4 / 2 / 1 | HTTP 504 / client time-out / 9 listings ("LLM Engineer") |
| 2026-12-16 | company_site | 7 | 0, 0, 0, 0, 1, 2, 6 listings |

Run totals from the n8n executions: jobs scraped 37, 27, 18; jobs selected 18, 16, 7. On 2026-12-16, 6 of the 7 selected jobs were sent in an earlier digest, so the digest had 1 job.

Other facts:
- `ScraperManager` runs all source and keyword searches in one thread pool with `max_workers=3`.
- MyCareersFuture scraper: page size 20, time-out 30 s, rate limit 1.5 s.
- `setup.sh` runs `playwright install chromium` only when a `playwright` command is on `PATH`. It does not install the system packages.
- Careers@Gov is not in the run (5 sources).

## H0 results
(Agent fills in.)

## Review
(Reviewer fills in.)
