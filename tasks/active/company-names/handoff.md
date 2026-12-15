# Handoff: Real Company Names for Company-Site Jobs

Read `task.md` first. Work on the branch `task/company-names`. Do not make a clone or a worktree. Commit only the files that this handoff names. Never use `git add -A`.

```mermaid
flowchart LR
    N0[N0 find name sources] --> N1[N1 red tests]
    N1 --> N2[N2 name resolver]
    N2 --> N3[N3 board store and readers]
    N3 --> N4[N4 digest days]
    N4 --> N5[N5 checks, live read, report]
```

## Steps

1. N0, name sources (scratch script outside the repository, one request for each source):
   - Greenhouse: `GET https://boards-api.greenhouse.io/v1/boards/wehrtyou` (board `name`), and the jobs list (is there a `company_name` field on each job?).
   - Lever: the postings API for `kpler` (is there a company field?), and the hosted board page.
   - Ashby: the posting API for one public board.
   - Write in `notes.md` which source gives a name for each provider, with the field or element. Choose one source for each provider, or "tidied slug only".
2. N1, tests first, in `apps/backend-py/tests/unit/` (new file `test_company_site_names.py`, and extend the digest tests in `test_digest_format.py`). Fixture payloads only. Cases:

   | Case | Board row | Provider answer | Expected company |
   |------|-----------|-----------------|------------------|
   | 1 | target with user name "HRT" | name "Hudson River Trading" | HRT (no name request) |
   | 2 | discovered, stored name "Hudson River Trading" from the provider | not called | Hudson River Trading |
   | 3 | discovered, stored company equals the slug `wehrtyou` | name "Hudson River Trading" | Hudson River Trading, stored on the row |
   | 4 | discovered, slug `kpler`, provider has no name source | none | Kpler |
   | 5 | discovered, slug `wehrtyou` | name request fails (HTTP 500 or timeout) | Wehrtyou; board jobs still read |
   | 6 | same board read twice in one run | name "Hudson River Trading" | one name request in all |
   | 7 | request cap already reached | none | tidied slug; no name request |

   Tidy cases: `kpler` to "Kpler"; `my-co_labs` to "My Co Labs"; `OpenAI` stays "OpenAI".
   Digest cases: `open_days` 1 gives "Open 1 day"; 3 gives "Open 3 days".
3. N2, a small resolver in `apps/backend-py/src/scrapers/company_sites/` (for example `company_name.py`): the name order of `task.md`, the tidy function, and one provider name function for each provider that has a source. Docstrings and type hints on each function.
4. N3, board rows and readers:
   - The board row records where its company name came from (user, provider, or slug). A stored row whose company equals its slug, or that has no record, counts as "not learned". So the boards in the user's store get the provider name on their next read, with no store migration by hand.
   - Discovery and target rows without a user name keep the slug as a placeholder; the scraper resolves the name before `read_board` and saves a learned name with `upsert`.
   - The name request goes through `_limited_fetch`, so it counts against the request cap.
5. N4, digest days: in the Format digest code of `automation/n8n/morning-digest.json`, write "day" for 1 and "days" for other numbers. Keep the rest of the code as it is.
6. N5, checks and report:
   - black, ruff, mypy gate (0 new errors), full pytest. Record the red count from N1 and the final counts.
   - R5: run the scratch script on the boards `wehrtyou` (Greenhouse) and `kpler` (Lever) through the readers and the resolver, with a temporary store. Paste the first job title and company of each.
   - Add one line to `CHANGELOG.md` under Unreleased.
   - Fill in `notes.md` (name sources, red count, results) and tick the criteria in `task.md` that passed.

## Files to commit
- `apps/backend-py/src/scrapers/company_sites/` (the resolver and the changed files)
- `apps/backend-py/tests/unit/test_company_site_names.py`, `apps/backend-py/tests/unit/test_digest_format.py`, and other test files that you changed
- `automation/n8n/morning-digest.json`
- `CHANGELOG.md`
- `tasks/active/company-names/task.md`, `notes.md`

## Report
Give: the name source for each provider, the red count, the check results, the R5 output, and the commit hashes. Do not push.
