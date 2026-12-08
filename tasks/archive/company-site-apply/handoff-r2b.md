# Hand-over: Company Site Finder, Domain Rule Follow-up (R2b)

For the coding agent, after `handoff-r2.md`. Work on the same branch, `task/company-site-r2`, in the main checkout. The workflow and guardrails of `handoff-r2.md` apply.

## Review finding (2026-12-08)

Part 1 and part 2a of `handoff-r2.md` are accepted. Part 2c (`_domain_relates_to_company` in `apps/backend-py/src/submission/company_site.py`) accepts job boards as company domains. A host label matches when it contains the first company word anywhere after its start. Company names often start with a common word or a place name, so job-board hosts match. Probe on commit 2a05c9c (made-up hosts):

| Company | Host accepted as a company domain |
|---|---|
| Singapore Telecommunications | `jobsinsingapore.com/careers/...`, `mysingaporejobs.com/jobs` |
| Data Engineering Co | `bigdatajobs.com/careers` |
| National University of Singapore | `international-careers.com/jobs` |
| Global Logistics | `theglobaljobs.com/careers` |
| Asia Pacific Analytics | `jobsasia.com/careers` |
| Harbourline Automotive Singapore | `has.com/careers` (acronym) |

After the domain check, the page must only contain each company word somewhere in its title or text. A job-board page that lists the company's jobs passes, and its URL has a careers word, so the result is a "Company careers page" link to a job board: a wrong link. The cause is partly the earlier brief, which suggested "a domain label that contains the first company word". The acronyms made from letters inside a long first word (`_company_acronyms`) fit the `nbit` example only and are not a general rule.

```mermaid
flowchart TD
    H[Search result host] --> P{Portal?}
    P -- yes --> X[Skip]
    P -- no --> A{ATS host or full-name domain?}
    A -- yes --> K[Checks as before]
    A -- no --> N{Acronym, first word, or brand prefix label?}
    N -- no --> X
    N -- yes --> T{Page title names every company word?}
    T -- no --> X
    T -- yes --> K
```

## Changes

1. Red test first: add the fixture cases below, with labels, before any finder change. Run the tests and see the new cases fail.
2. Keep as they are: ATS hosts, and a domain label equal to the full company name without spaces.
3. Narrow the other domain matches:
   - first word: the label equals the first company word (at least four letters), for example `harbourline.com`; not a label that only contains it;
   - brand: the label is a short hiring prefix plus the first company word, from a fixed list (for example `lifeat`, `join`, `careersat`, `workat`, `jobsat`), for example `lifeatlumen.com`; no other "contains" match;
   - acronym: the initials of the company words, without "of", "and", "the" (at least three letters). Remove the acronyms made from letters inside the first word, and change the `nbit` case so that its host uses real initials (for example `nit` for "Northbridge Institute of Technology"). Keep its expected level.
4. For a page found through one of the matches in step 3, also require that the page title names every word of the cleaned company name (the same title check that ATS pages use today).
5. Keep the skipped-host evidence; a host rejected by step 3 or 4 gets its reason ("not an ATS or company domain", "company not named in the page title").

## New fixture cases (labels before code)

Each job-board page has a title that names the company and the job, and a URL with a careers or jobs word, so that only the domain rule can stop it.

| Case | Company | Host and page | Expected |
|---|---|---|---|
| Job board, place word | Singapore Telecommunications Limited | `jobsinsingapore.com/careers/data-engineer`, title "Data Engineer - Singapore Telecommunications \| JobsInSingapore" | none |
| Job board, place word 2 | Singapore Telecommunications Limited | `mysingaporejobs.com/jobs`, title "Singapore Telecommunications jobs" | none |
| Job board, common word | Data Engineering Co Pte Ltd | `bigdatajobs.com/careers`, title "Data Engineering Co careers" | none |
| Word inside a longer word | National University of Singapore | `international-careers.com/jobs`, title "National University of Singapore jobs" | none |
| Job board, common word 2 | Global Logistics Pte Ltd | `theglobaljobs.com/careers`, title "Global Logistics careers" | none |
| Job board, region word | Asia Pacific Analytics Pte Ltd | `jobsasia.com/careers`, title "Asia Pacific Analytics careers" | none |
| Acronym of another company | Harbourline Automotive Singapore | `has.com/careers`, title "Careers \| Has Studio"; text mentions "automotive" and "Singapore" | none |

## Decision rule (fixed before any code change)

- R1: all fixture cases (cs-01 to cs-30 and the new cases): 0 wrong links. cs-01 to cs-30 give the same level and URL as on commit 2a05c9c (only the host of the acronym case changes, as in step 3). Every new case gives "none".
- R4: backend black, ruff, mypy gate (0 new errors; never `--update`), full pytest; frontend eslint, tsc, vitest, prettier, build.
- If a rule fails, report the numbers and stop; do not tune after the run.
- R2 (live check) stays as in `handoff-r2.md`, after "Yes, apply it".

Record the results in `notes.md`, and tick the criterion in `task.md`.
