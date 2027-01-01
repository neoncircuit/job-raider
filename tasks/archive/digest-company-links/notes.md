# Scratchpad & Notes

## Observations

### Finder test, 2026-12-30
The current finder ran on the 10 jobs of the morning digest. It wrote nothing to the cache. The search provider was Tavily.

| Company | Source | Result | Assessment |
|---|---|---|---|
| Flintex Consulting | MyCareersFuture | Exact job page, `www.flintex.com.sg` | Correct: company, title and Singapore are on the page |
| National University of Singapore | JSearch | Careers page, `careers.nus.edu.sg` | Correct site, but not the job page |
| Jobster | JSearch | Careers page, `www.jobster.co.il` | Wrong: a site in Israel that is not open yet |
| UST | JSearch | Careers page, `www.ust.net` | Not confirmed; `www.ust.com` is a different site with a careers page |
| Talentsis (3 jobs) | MyCareersFuture | None | Its Workable pages did not match the job titles |
| Credit Agricole CIB | LinkedIn | None | `jobs.ca-cib.com` was in the results but was skipped |
| Nanyang Technological University | JSearch | None | `www.ntu.edu.sg` was in the results but was skipped |
| Consensus AI Technology | MyCareersFuture | None | `consensus.app` was skipped: its title does not have the full company name |

- Time: 24.3 seconds for the 10 jobs, one after the other. Searches: 19.
- With the planned rule, this test gives 2 links: Flintex (job) and NUS (careers).
- 10 jobs are a small sample. R1 uses 30 jobs.

### Parts A and B, 2026-12-30
- Tests first: the new test file (21 tests) failed before the change, because the module did not exist. It passes after the change.
- The first R1 run stopped on an error in the print line of the measuring script. The script was corrected and the full run was repeated with the same app code.

| Rule | Call 1 (15 jobs) | Call 2 (15 jobs) | Result |
|---|---|---|---|
| R1: wrong links | 0 of 1 | 0 of 2 | Pass |
| R2: at least 3 links | 1 | 2 | Pass, at the limit |
| R3: time | 8.8 s | 15.5 s | Pass |
| R3: searches | 19 | 20 | Pass |

- Links: Flintex (job page, same text as the ad), AXS (same text as the ad), and NUS (official careers site, not the job page).
- The AXS page is the job page, but it has the label `careers`: the ad title has the extra words "1-year contract". This is safe.
- The search limit stopped the search for 10 of the 30 jobs. So 3 of the 20 jobs that were searched have a link.
- The rule removed the UST and Micron careers pages, because their hosts do not end in `.sg`. Jobster was not searched in this run; a unit test covers that case.

### Part C, 2026-12-30
- Tests first: 11 digest tests failed before the change and pass after it.
- The two nodes also ran in n8n 2.50.20 with a temporary data folder and a local test server. A good reply added the link to the correct job. HTTP 422, a time-out, and a stopped backend gave the same text as before.
- Not tested: the full morning run with the real backend and Telegram (L1).

### Live run, 2026-12-31
- The digest was sent once, 5 minutes 37 seconds after the start. The link step took 17.9 seconds and 20 searches.
- L1 failed. The only link opened the graduate program of Recruit Express, a recruitment agency. The job was for a different employer.
- Correction to R1: Flintex Consulting is an agency too (industry code 78104). Its page has the same text as the ad, but it is not the site of the employer. So R1 had 1 link that is not direct, and only 2 direct links.
- User decision: a company link must go to the employer and not to an agency.
- MyCareersFuture gives the industry code of each company. Code 78 is employment activities. For the other job boards, the rule uses the licence number in the ad and the company name.
- Tests first: 12 new tests failed before the change and pass after it.

| Group | Agency jobs removed | Links | Searches | Time |
|---|---|---|---|---|
| Digest jobs of 2026-12-31 (15) | Maestro, Recruit Express, Talentsis | NUS careers site | 16 | 14.3 s |
| Next 15 jobs | Flintex, Jobster, Talentsis | Vertis Digital job page, same text as the ad | 17 | 9.3 s |

- A job from an agency on a different job board, with no licence number and no sign in its name, can still pass the rule.

### Live run, 2027-01-01
- L1 passed. The digest was sent once, 6 minutes 12 seconds after the start. The link step took 9.1 seconds and 16 searches.
- 2 of 14 jobs had a link: Kredivo Group and Singapore University of Social Sciences. Each link opens the page of the same job on the site of the employer, with an apply button.
- Maestro, Jobster and Rapsys (industry code 78104) had no link.

### Causes of missed sites (not in this task)
- NTU: the name ends in "Singapore", so the initials become "ntus". A general removal of "Singapore" damages "National University of Singapore".
- CA-CIB: the host has the initials of a part of the name.

## Attempted Approaches
- One request for each job from n8n with the existing route: rejected. n8n cannot hold one time limit and one search limit for all the jobs.
- A search during the pipeline run: rejected. The backend does not know which jobs the digest already sent, so it wastes searches.

## Blockers / Questions
- None.
