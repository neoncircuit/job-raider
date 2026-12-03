# Handoff: demo-refresh

## Brief for opencode: Refresh the public demo (2026-12-03)

**State:** `main` is at 9b8d40c. Read `task.md` in this folder and `docs/demo-site.md` first. Backend seed script and frontend demo code.

```mermaid
flowchart TD
    A[1. seed stops when RAG fails] --> B[2. demo jobs: sources, dates, wording]
    B --> C[3. rebuild the seed on a clean clone with Ollama]
    C --> D[4. demo handlers: sources, settings, suggest]
    D --> E[5. E2E demo tests and docs]
    E --> F[report; the user publishes later]
```

### Scope
1. **Stop when RAG fails** (`apps/backend-py/scripts/build_demo_data.py`, `rank_jobs`, line 162):
   - Find how the hybrid ranker reports an embedding failure (it falls back to heuristic scores today). After `re_rank`, check that the RAG step really ran (for example, the results carry embedding scores, or the ranker exposes a fallback flag). If it did not run, raise `SystemExit` with a clear message (Ollama not running, or `nomic-embed-text` missing).
   - Red test first with a stub ranker or client that fails.
2. **Demo jobs that show the current labels** (`demo_jobs`, line 129). Change only the demo copies, not the ranking set:
   - Give each job a source from `mycareersfuture`, `jobstreet`, and `company_site`, spread across the list in a fixed order (no randomness).
   - For several MyCareersFuture jobs, set the metadata the ghost signals read (`mcf_original_posting_date`, `mcf_repost_count`; see `mycareersfuture_scraper.py` line 425 and `shortlist.py` line 100), so some cards show "Open N days" and "Reposted Nx". Use dates relative to `FIXED_TIME`, so the output is stable.
   - Make sure some job text states years ("2+ years", "1 to 3 years") and at least one says fresh graduates are welcome, so the years labels and "Fresh grad friendly" appear. If the ranking set text already has these, say so; if not, add a short sentence to the demo copy of a few jobs.
   - Company-site jobs need a `source_url` on a known board host (for example `https://boards.greenhouse.io/example-software/jobs/1`), with an `Example` company.
3. **Rebuild the seed** on a clean clone, as `docs/demo-site.md` and the script docstring say (`python -m scripts.build_demo_data` from `apps/backend-py`, with `nomic-embed-text` and `qwen2.5:7b` in Ollama, one model at a time). The shortlist then uses the current scoring and serializer (years, ghost signals), and the letter uses the current writer (no em dash, projects kept apart from employers). Read the new letter. If it places a project at an employer, has an em dash, or has an obvious made-up claim, say so in the report and rebuild once more; do not edit the letter by hand.
4. **Demo handlers** (`apps/frontend-ts/src/demo/handlers.ts`, `data.ts`):
   - `GET /jobs/sources`: return the sources the demo jobs use (`mycareersfuture`, `jobstreet`, `company_site`), so the source menu shows real names.
   - `GET /settings/`: include a `sources` section with `company_sites_enabled: true` and two or three sample targets in different states (a found board link with an `Example` company, a waiting name, a not-found name), so the "Company career sites" and "Target companies" cards show. The Settings save still returns the existing "not in the demo" answer.
   - `POST /profile/suggest-targets`: return sample titles from the common list (for example "Machine Learning Engineer", "AI Engineer", "Data Scientist", "Software Engineer", "Data Engineer") with `source: "llm"`.
   - Keep `http.all(... notInDemo())` for every other write.
5. **Tests and docs:**
   - Update the demo E2E tests (`apps/frontend-ts/tests/e2e-demo/`) for the new data: a card shows a real source name, a years label and an "Open N days" label; Settings shows the two company-site cards; "Suggest from CV" fills the keywords.
   - `apps/backend-py/tests/unit/test_demo_data.py` must pass with the new seed (it compares the shortlist with the matcher output).
   - Update `docs/demo-site.md` if the steps or the list of what the demo shows change. STE, mermaid, no emojis.

### Must not
- No real CV text, real person, real employer, or real email in the seed, handlers, tests, or report. Keep `Sample Candidate`, `sample.candidate@example.com`, and the `Example` and `Fictional` company names.
- No change to the ranking set fixtures or the evaluation suites.
- No request from the demo to another host (an existing E2E test checks this).
- Do not start the Publish Demo workflow and do not push. The user publishes.
- No demo code in the server build (`npm run check:no-demo`).

### Tests (red first)
- Seed script: a failing embedding step stops the script with `SystemExit`.
- Seed script: `demo_jobs` gives a fixed source pattern, sets the MyCareersFuture metadata, and does not change the ranking set objects.
- Handlers: sources list, settings with sources, suggest-targets reply.
- Demo E2E tests as in scope item 5.

### Workflow
- Scratch clone from `main` at 9b8d40c, with its own `.venv` and `node_modules`. The seed rebuild needs its own clean clone (the script stops when `data/` has files); say which clone produced the seed.
- Red tests first. Record how many new tests failed before the code.
- Backend: black, ruff, mypy gate (`apps/backend-py/scripts/mypy_gate.py`, 0 new errors; never run it with `--update`), full pytest.
- Frontend with `. ~/.nvm/nvm.sh`: eslint, `tsc --noEmit`, vitest, prettier check, `npm run build`, `npm run check:no-demo`, `NEXT_PUBLIC_BASE_PATH=/job-raider npm run build:demo`, `npm run test:e2e:demo` (set `PLAYWRIGHT_CHROMIUM_PATH` if Chromium is already installed).
- Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents of the main working tree.
- No commit and no push.
- **Add your report as a new section at the end of this file.** Do not delete or rewrite the sections above it. Title: "Agent report: Refresh the public demo", with the apply set and the commands the user runs to read the demo locally.
