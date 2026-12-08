# Hand-over: Company Site Finder, Page Parse Crash (R2d)

For the coding agent, after `handoff-r2c.md`. Make a new branch, `task/company-site-r2d`, from `main` (commit f99e93c or later), in the main checkout. Do not make a clone, a worktree, a new `.venv`, or a new `node_modules`. The workflow and guardrails of `handoff-r2.md` apply.

## Live-check finding (2026-12-08)

The second R2 live check is in `notes.md` ("R2 live check, second run"). One of 15 requests returned HTTP 500. The log shows:

```
company_site.py, line 549, in find_company_site:       page_title, text = fetch(url)
company_mission_search.py, line 370, in fetch_page:    text = extract_main_content_text(html)
company_mission_search.py, line 307, in extract_main_content_text:  " ".join(node.get("class") or [])
AttributeError: 'NoneType' object has no attribute 'get'
```

Cause (reproduced on f99e93c with a small made-up page): `extract_main_content_text` makes a list of all tags first. Then it calls `decompose()` on each tag whose class, id, or role has a cookie or consent hint. When it removes a parent tag, the child tags of that parent are still in the list. A removed tag has no attributes (`attrs` is `None`), so `node.get(...)` raises `AttributeError` for the next child.

Reproduction (made-up page):

```html
<html><body>
  <div class="cookie-banner"><p class="x">a</p></div>
  <main><p>Hello world</p></main>
</body></html>
```

`extract_main_content_text` on this page raises `AttributeError`. The expected result is `Hello world`.

A second gap: `find_company_site` does not catch an error from `fetch`. One bad page stops the whole request with HTTP 500. The other search results are not tried.

```mermaid
flowchart TD
    H[Search result] --> F[fetch_page]
    F --> X[extract_main_content_text]
    X --> D{Tag already removed?}
    D -- yes --> S[Skip the tag]
    D -- no --> K[Check class, id, role]
    F -- unexpected error --> E[Finder records 'fetch failed' and tries the next result]
```

## Changes

1. Red tests first. Write the tests, run them, and see them fail before you change the code:
   - `extract_main_content_text` on the page above returns text that contains `Hello world` and does not contain the banner text `a`, with no error.
   - `find_company_site` with a fake `fetch` that raises an error for the first result and returns a good page for the second result: the request does not raise. The result comes from the second page. The evidence has a line for the first host with the reason "fetch failed".
2. In `extract_main_content_text` (`src/generation/company_mission_search.py`), skip a tag that is already removed. Use the BeautifulSoup `decomposed` property, or check that `node.attrs` is not `None`. Do not change which tags are removed, and do not change the text that the function returns for other pages.
3. In `find_company_site` (`src/submission/company_site.py`), when `fetch(url)` raises an error, record the host with the reason "fetch failed" and go on to the next result. Count the attempt as before. Log the error at warning level with the host only (not the page text). Catch `Exception`, not `BaseException`.
4. Do not change the domain rules, the search query, the portal list, or the fixture labels. Those are separate decisions for the user.

## Decision rule (fixed before any code change)

- R1: all fixture cases (cs-01 to cs-40) give the same level and URL as on commit f99e93c. 0 wrong links.
- R5: the two new tests fail before the fix and pass after it. The existing tests for `company_mission_search` and for the company-site finder, cache, and route pass with no change to their expectations.
- R4: backend black, ruff, mypy gate (0 new errors; never `--update`), full pytest. No frontend file changes, so the frontend checks are not needed.
- If a rule fails, report the numbers and stop; do not tune after the run.
- R2 (live check) is run again by the reviewer after "Yes, apply it". Its pass rule does not change.

Record the results in `notes.md` and tick the R2d criterion in `task.md`. Commit only the files that this brief names and the new tests. Never `git add -A`.
