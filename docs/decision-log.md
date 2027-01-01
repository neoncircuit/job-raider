# Job Raider Decision Log

## 2027-01-01 - LinkedIn is not in the default job sources

### Context

LinkedIn refused searches of the morning run (HTTP 429) on four digest days in a row: 2026-12-29 to 2027-01-01. The number of requests in a run did not change: 6 searches, 15 seconds apart, and at most 15 job pages.

| Day | Searches that worked | Job pages read |
|---|---|---|
| 2026-12-28 | 6 of 6 | 15 of 15 |
| 2026-12-29 | 6 of 6, one after a retry | 9 of 15 |
| 2026-12-30 | 1 of 6 | 5 of 15 |
| 2026-12-31 | 0 of 6 | None |
| 2027-01-01 | 1 of 6, after a retry | 1 of 15 |

- One test search, 80 minutes after the run of 2027-01-01, was also refused. Both request methods (browser and plain HTTP) were refused. So the limit is probably on the internet connection, and not on the speed of one run. The cause at LinkedIn is not known.
- The `robots.txt` file of LinkedIn says that automated access without permission is strictly prohibited.
- In 11 digests, 10 of 119 jobs came from the LinkedIn searches. JSearch gave 11 jobs that link to LinkedIn.

### Decision

- LinkedIn is an opt-in source, as JobStreet is (`OPT_IN_SOURCES` in `src/scrapers/manager.py`). The user made this decision.
- The LinkedIn scraper stays. A user can select LinkedIn for one run.
- Do not add a method that avoids the refusals.

### Consequences

- The digest, a Discover run with no sources, and the job search do not send requests to LinkedIn.
- Jobs that are only on LinkedIn can be missed. Job alerts on LinkedIn can fill this gap.

### Flow

```mermaid
flowchart LR
    Run[Run starts] --> Selected{Sources selected?}
    Selected -->|No| Default[JSearch, MyCareersFuture, Careers@Gov, company sites]
    Selected -->|Yes| Chosen[Only the selected sources]
    Chosen --> OptIn[LinkedIn or JobStreet if selected]
```

## 2026-11-05 - Cover-letter writer back to qwen2.5:7b; unfilled placeholders are a hard failure

### Context

The entry of 2026-11-02 made `qwen2.5:3b` the default writer, on validator numbers alone. While Claude seeded the public demo (Step 4), one letter had literal `[Company]` and `[Plant Disease Classifier]` text, and the validator passed it (`is_valid` true, score 76). The prompt has no brackets, so the model writes them by itself. The validator had no check for this, so the comparison of 2026-11-02 could not see it. The writer reports hold no letter text, so the old runs cannot be counted again.

Claude fixed a decision rule and committed it before any run (`4459f04`).

### Decision

- New hard issue `unfilled_placeholder`: a token is square brackets around 2 to 80 characters on one line. The letter is not valid, the existing one rewrite runs, and the critique names the tokens (`c107816`).
- New rule in both letter styles: never use square brackets or placeholders (`55d5d53`). It stays: it lowers the `qwen2.5:3b` rate by 0.323 (95% interval 0.251 to 0.400).
- The default writer goes back to `qwen2.5:7b` (`8679ac9`): the built-in route, and the large tier in the backend and the frontend. A saved Settings route still wins. With the prompt rule, `qwen2.5:3b` is still higher on first drafts, by 0.092 (95% interval 0.046 to 0.138). By the fixed rule this went to the user, and the user chose `qwen2.5:7b`. Claude had recommended `qwen2.5:3b`, because the check and the rewrite cleaned the final letters.

First-draft counts on the grounding pairs (65 pairs, 3 letters each), with the production writer. All runs: dataset SHA-256 `92cb028b...`, no fallback letter, no error.

| Run | Model | Prompt rule | Letters with placeholders | Valid share | Mean score | Words (median) | Peak VRAM | MLflow run |
|-----|-------|------|------|------|------|------|------|------|
| R1 | `qwen2.5:3b` | No | 81 of 195 (0.415) | 0.508 | 91.87 | 230 | 5,674 MiB | `3811465f2e4a43a38093e41449fe0578` |
| R2 | `qwen2.5:7b` | No | 1 of 195 (0.005) | 0.815 | 90.56 | 242 | 7,733 MiB | `d8a9652fd8b24bfdbde40cd8e514a7ed` |
| R3 | `qwen2.5:3b` | Yes | 18 of 195 (0.092) | 0.779 | 92.70 | 217 | 5,299 MiB | `a77fe8b778724e7f82bcbb1b62e97588` |
| R4 | `qwen2.5:7b` | Yes | 0 of 195 (0.000) | 0.810 | 90.10 | 250 | 6,722 MiB | `ca8f6f433ef44a19b397054aa8a37b9a` |

Peak VRAM is the whole GPU, so it includes other apps. In R2 they held about 2.9 GB at idle (`rs2client`, the RuneScape client, about 1 GB of that), and the app's guard moved 194 of 195 letters to the CPU. For R4 the idle memory was 1,605 MiB, and no letter went to the CPU.

R5 ran `qwen2.5:3b` through the real service, with the rewrite, on 3 jobs of the ranking set, 8 letters each: 0 of 24 final letters have a token (upper limit 0.138). The rewrite ran on 5 of 24, and 20 of 24 final letters are valid.

Run one model on the grounding set (WSL, from `apps/backend-py`; it loads the model on the GPU, and other GPU-heavy apps must be closed):

```bash
python main.py eval writer --model qwen2.5:7b
```

### Consequences

- The entry of 2026-11-02 chose a default on evidence that could not see this defect. The lesson is in `docs/lessons.md`: read real output before recommending a model.
- `qwen2.5:7b` needs room. Its load is about 5 GB, so other GPU-heavy apps must be closed, or the guard moves the work to the CPU and a run takes about 1.5 times as long.
- A cloud fallback for the writer is the large cloud model again, and the Settings presets give the writer the large model.
- Limits: the check finds square brackets only, so it misses `<Company>` and `XYZ Corp`. The counts use 3 synthetic profiles. No run measures final letters on `qwen2.5:7b`. The other limits of the entry of 2026-11-02 stand: the evidence is the rule validator, and most sentence flags are false.

### Flow

```mermaid
flowchart LR
    S[Demo seed: letter with<br/>literal placeholders] --> C[Hard check, then<br/>first-draft counts]
    C --> P[Prompt rule, counts again]
    P --> Q{qwen2.5:3b worse<br/>than qwen2.5:7b?}
    Q -->|Yes| U[User decides]
    U --> B[Default back to qwen2.5:7b]
```

## 2026-11-04 - Job ranking measured on a labeled set; hybrid fused at job level

### Context

Review items R4 and R5 said that the heuristic matcher and the hybrid ranker had faults, but no labeled set could show the effect. Step 3.4 added a set (`tests/fixtures/eval/ranking`: 2 synthetic profiles, 70 constructed jobs, 140 labels that the user checked) and the `ranking` suite, and measured before and after each fix.

The baseline showed that hybrid, the pipeline's method, ranked below each of its parts (NDCG@10 0.707; BM25 0.882, dense 0.806, heuristic 0.788). The main cause was two score scales: jobs inside the hybrid result had a min-max RRF score (median 0.138), and jobs outside had a cosine similarity (median 0.570 for the graduate profile). So a job that retrieval found could get a lower score than a job that it did not find. Other causes:

- Dense results used job IDs and BM25 results used chunk IDs, so no job had a score from both lists.
- The dense query returned chunks, so one job could be in the list more than once, and RRF added each entry.
- The BM25 query read two fields that do not exist, so it held the skill names only.
- Profile chunks were in the job BM25 index.
- `index_jobs` skipped jobs that were already in the persistent store before it reached the in-memory BM25 step, so after the first pipeline run those jobs had no BM25 score.
- The dense query had no filter, so jobs of earlier runs could take places in the top 20.

### Decision

- R4: the matcher matches keywords and skills as whole terms, and the description skill score no longer falls when a few skills match (`e079e48`).
- R5: every candidate job gets a dense rank and a BM25 rank, with its best chunk, and one fused score from RRF, scaled to 0-1 over the candidates. The BM25 index is built on each call from the candidates only. The query reads `summary`, the skill names, and `targets.keywords` (`0794d5c`).
- The configured values do not change: `k` 60, RRF weights 0.5 and 0.5, combined weights 0.4 and 0.6, and the `apply` and `maybe` limits 0.7 and 0.5. The set gives the reported number, so no value is tuned on it. The R5 design was fixed before its trial, and only that one design was tried.
- The pipeline keeps hybrid. BM25 alone is higher on this set, but the set is small and clean, and lexical matching can be easier on clean text. A private check on real postings is in `tasks/backlog.md`.
- CI gate: the heuristic and BM25 metrics of each profile are pinned with no margin, with the dataset SHA-256. Dense and hybrid need the embedding model, so unit tests with fixed scores cover the hybrid logic.

| Method | NDCG@10 mean: baseline | after R4 | after R5 | Recall@10 mean: baseline | after R4 | after R5 |
|--------|------|------|------|------|------|------|
| heuristic | 0.788 | 0.818 | 0.818 | 0.506 | 0.568 | 0.568 |
| bm25 | 0.882 | 0.882 | 0.915 | 0.693 | 0.693 | 0.784 |
| dense | 0.806 | 0.806 | 0.806 | 0.614 | 0.614 | 0.614 |
| hybrid | 0.707 | 0.707 | 0.851 | 0.335 | 0.335 | 0.739 |

MLflow runs (experiment `job_raider_eval`, dataset SHA-256 `6f5dbeaa2e70d780b393d310a4ba2a82267bfc74e112692d96bc13d121eb50c1`): baseline `3ed51947bcfb4cbe81e4b3d926c54956`, after R4 `2d49f5e547b148bcb5ffb2c3922ec967`, after R5 `d0cc16f055ba4dd1a9fa5982cde70743`. Task folder: `tasks/archive/step-3-4-ranking-set/`.

Run all four methods (WSL, from `apps/backend-py`; the embedding model loads on the GPU):

```bash
python main.py eval ranking --methods heuristic,bm25,dense,hybrid
```

### Consequences

- For the graduate profile, hybrid puts 6 of 8 `apply` jobs in its top 10 (it had 1).
- Users see a change: `relevance_score` is the combined score, so it changes, and so does `recommendation`. For all 70 jobs, the `apply`, `maybe`, and `skip` counts go from 4, 19, 47 to 9, 16, 45 (`fresh_ml`), and from 6, 22, 42 to 11, 12, 47 (`mid_backend`).
- The fused score comes from ranks, so the best job of a weak group gets 1.0. This was already true for jobs inside the old hybrid result.
- `bm25.n_results` is gone from the configuration, because every candidate now gets a rank.
- Limits: the suite ranks all 70 jobs, but the pipeline ranks only the jobs that pass the heuristic gate (60). For the graduate profile, hybrid NDCG@10 (0.766) is level with the heuristic and below BM25 (0.864). The cross-encoder is off by default and is not measured. The set cannot show the two store faults, because each run uses a new store, so unit tests cover them.

### Flow

```mermaid
flowchart LR
    C[Candidate jobs] --> D[Dense similarity<br/>of each job]
    C --> I[BM25 index of the<br/>candidate chunks]
    I --> B[Best chunk<br/>of each job]
    D --> R[RRF at job level]
    B --> R
    R --> N[Min-max over<br/>the candidates]
    N --> M[0.4 heuristic +<br/>0.6 fused score]
    M --> O[Order and<br/>final limit]
```

## 2026-11-02 - Cover-letter writer model chosen on the grounding set

**Replaced on 2026-11-05.** The default is `qwen2.5:7b` again. This comparison could not see unfilled placeholders; see the entry of 2026-11-05.

### Context

The decision of 2026-08-25 kept `qwen2.5:7b` as the local cover-letter writer after an A/B against `qwen3.5:4b` on 3 synthetic cases with one letter each (validator mean score 83.0 against 77.67). Step 3.8 measured the choice again on the grounding set: 65 profile-job pairs (3 synthetic profiles), 3 letters for each pair, the production writer (temperature 0.8), and the deterministic validator on each letter. The user approved four local models of 7B or smaller for this host: `qwen2.5:7b`, `qwen3.5:4b`, `qwen2.5:3b`, and `gemma3:4b`. `gemma4:e4b` was left out: it stores 8.0B parameters in a 9.6 GB file, more than the free VRAM of the 8 GB GPU.

The plan ranked the models on the share of letters with `ungrounded_claims`. The baseline run showed that the validator flags at least one ungrounded sentence in every `qwen2.5:7b` letter, so that share was at its ceiling. A secondary analysis was fixed after the baseline and before the other results (commit `b442783`), and the user chose it:

- S1: the mean count of flagged ungrounded sentences in a letter, compared pair by pair with the baseline (95% bootstrap interval, 2,000 resamples, seed 0).
- S2: the share of letters with `scope_inflation`, compared in the same way.
- Rule: switch only when the S1 interval is below 0, the S2 interval is not above 0, and the `fabricated_technology` rate is not higher.

### Decision

- The recommended local cover-letter writer is `qwen2.5:3b`. Applied on 2026-11-03 (`tasks/archive/writer-default-3b/`), and reversed on 2026-11-05: the built-in `cover_letter_writing` route uses `qwen2.5:3b`, and the task is in the small Ollama tier, so the Settings presets keep it and a cloud fallback for it is the small cloud model. A saved Settings route still wins over the default.
- `qwen2.5:3b` and `gemma3:4b` both meet the secondary rule. `gemma3:4b` gets there with short letters (89 of 195 too short, 85 with poor structure, 186 without a call to action, lowest mean score). `qwen2.5:3b` meets it with letters of nearly the baseline's length, a higher valid share and mean score, and the lowest latency and VRAM.
- `qwen3.5:4b` does not meet the rule: its `fabricated_technology` rate is 0.010, and 13 of its letters have `fabricated_experience`.

| Model | Flagged sentences in a letter | S1 difference (95% interval) | `scope_inflation` | Flags per 100 words | Words (median) | Valid share | Mean score | Latency (median) | Peak VRAM | Secondary rule |
|-------|------|------|------|------|------|------|------|------|------|------|
| `qwen2.5:7b` | 3.96 | baseline | 0.205 | 1.63 | 243 | 0.851 | 90.5 | 2.9 s | 6,656 MiB | baseline |
| `qwen3.5:4b` | 2.97 | -0.99 (-1.27 to -0.73) | 0.026 | 1.61 | 185 | 0.703 | 85.5 | 2.0 s | 5,848 MiB | keep |
| `qwen2.5:3b` | 3.10 | -0.86 (-1.11 to -0.60) | 0.113 | 1.37 | 223 | 0.892 | 92.0 | 1.6 s | 4,189 MiB | switch |
| `gemma3:4b` | 1.71 | -2.25 (-2.56 to -1.94) | 0.005 | 1.15 | 160 | 0.938 | 82.7 | 1.8 s | 5,890 MiB | switch |

MLflow runs (experiment `job_raider_eval`): `qwen2.5:7b` `66ea7f014fc2461db21f916f087f055c`, `qwen3.5:4b` `b1268a2c64d243568208541326231987`, `qwen2.5:3b` `3eecbd310e48427e8cc2d5175c500cd4`, `gemma3:4b` `bd83bdb368c94a27935dd6c583be488e`. Each run: 195 letters, no template or other-model letters, no errors.

Run one model on the grounding set (WSL, from `apps/backend-py`; it loads the model on the GPU):

```bash
python main.py eval writer --model qwen2.5:3b
```

Compare a model with the baseline with the secondary analysis (the baseline report first):

```bash
python scripts/compare_writer_reports.py data/eval/writer/BASELINE.json data/eval/writer/OTHER.json --secondary
```

### Consequences

- `qwen2.5:3b` writes a letter in about 1.6 s and needs about 4.2 GB of VRAM, against 2.9 s and 6.7 GB for `qwen2.5:7b`: more room below the GPU limit of this host.
- Trade-offs of `qwen2.5:3b`: more `technique_mismatch` (13 of 195 against 2) and more letters that leave out a selected project (20 against 6).
- Limits: the evidence is the rule validator only. Most flagged sentences are false flags (sentence precision 0.15 to 0.18 on the labeled sets), so the numbers rank how often the rules fire, not a measured error rate. The validator does not find analogical claims in real letters, the most common real error. The runs measure the first draft only, without the review pass, on 3 synthetic profiles.
- The 2026-08-25 recommendation to keep `qwen2.5:7b` rested on 3 cases; this entry replaces it.
- Under the original rule of the plan, `qwen2.5:3b` and `gemma3:4b` also give `switch`, but only because the baseline is at the ceiling (differences of -0.031 and -0.144 in the share of flagged letters).

### Flow

```mermaid
flowchart LR
    G[Grounding set:<br/>65 pairs] --> W[Each model:<br/>3 letters for each pair]
    W --> V[Validator]
    V --> B{Baseline share<br/>at the ceiling?}
    B -->|Yes| S[Secondary analysis:<br/>S1, S2, technology]
    S --> C[qwen2.5:3b and gemma3:4b<br/>meet the rule]
    C --> D[Structure checks:<br/>gemma3:4b letters too short]
    D --> R[Recommend qwen2.5:3b]
```

## 2026-11-02 - Structured LLM output: JSON schema and strict parsing

### Context

Each LLM task that answers in JSON took the answer with the regex `\{.*\}` or with a cut from the first `{` to the last `}`, and used the default Ollama context of 4,096 tokens for every task (review items R13 and R14). On a fixed set of 43 cases, 15.5% of the answers did not parse strictly: the models wrote prose around the JSON. Two LLM calls (the deep trust analysis and the form-question fallback of LinkedIn Easy Apply) had wrong router arguments and had never returned a result.

### Decision

- Each JSON task has a Pydantic output model in `src/llm/structured.py`. The call site sends the model's JSON schema to Ollama as `format`, and the router sets `num_ctx` for each task (8,192 tokens for JD extraction and resume parsing, 4,096 for the others). The response-cache key includes both.
- The call site parses the whole answer with `parse_structured` (code fence removal, `json.loads`, `model_validate`). No regex, no brace search. A failure raises `StructuredOutputError` with the reason (`not_json`, `not_object`, or `schema`).
- A parse failure uses the existing fallback of the task, or gives no LLM result. It never uses the raw text as the answer.
- The `structured` eval suite (local only, it needs Ollama) measures the share of strict, rescued, and failed answers for the 9 main call sites.

### Consequences

- On the same set, strict answers went from 0.845 to 1.000 at all 9 sites (MLflow runs `ade9802558bf497ea05c2eceeaf40661` and `3882e8625b774a89bd32be9d891191e1`). Cover-letter validation, job classification, and resume analysis became 2 to 3 times faster, because the models no longer write prose or unused fields. Peak VRAM went from 6,846 to 6,444 MiB.
- Cloud fallback providers ignore the schema; `parse_structured` still accepts their JSON, also inside a code fence.
- A new JSON task needs an output model; the suite measures it only when it is added to the suite's cases.
- The deep trust analysis and the form-question fallback now return LLM results. The form-question fallback is part of the auto-apply path, which Step 5 decides on.

### Flow

```mermaid
flowchart LR
    C[Call site] -->|schema| R[Router: format, num_ctx]
    R --> O[Ollama]
    O --> P{parse_structured}
    P -->|ok| U[Output model]
    P -->|error with reason| F[Fallback or no LLM result]
```

## 2026-09-02 - Product version checkpoints (semver + tags)

### Context

The API and frontend advertised `0.1.0`, but there were no git tags, no changelog, and the version string was hard-coded. CI already publishes Docker images on `v*` tags, so release hooks existed without a deliberate checkpoint process. A large share of the product (pipeline, RAG, multi-agent, assessments, early cover letter, dashboard) was built before Cursor-assisted work; the first tag must not read as if the project started then.

### Decision

- Root `VERSION` is the single source of truth; FastAPI and `/api/version` read it (Docker copies to `/app/VERSION`).
- Keep `apps/frontend-ts/package.json` version in sync on each release.
- Maintain `CHANGELOG.md` (Keep a Changelog). Stay on 0.x: MINOR = feature checkpoint, PATCH = fix-only.
- Annotated tags `vX.Y.Z` are the checkpoints. First baseline tag: `v0.1.0` on the Phase A–C ship commit, documented as a **retroactive product checkpoint** that includes pre-Cursor foundation plus later commits through that tip. Do not invent `v0.0.x` tags for older history.
- Next cut after pending WIP lands: `v0.2.0` (separate ask).

### Consequences

- Operators can pin and compare concrete releases without erasing pre-Cursor progress in the changelog narrative.
- Pushing a `v*` tag can trigger the existing Docker publish job when Hub secrets are configured.

### Flow

```mermaid
flowchart LR
  versionFile[VERSION] --> api["/api/version"]
  versionFile --> changelog[CHANGELOG]
  changelog --> tag["git tag vX.Y.Z"]
  tag --> ci[CI_Docker_publish]
```

## 2026-08-29 - Claim-direction fabricated tech and active fit breakdown

### Context

NCS cover-letter analysis flagged `java` as fabricated when the letter said experience was in Python rather than Java and showed willingness to learn. Fit breakdown also showed education/projects at 0 in standard mode, which looked like parse failure.

### Decision

- Fabricated-technology checks use claim-direction: disclaimer and learn-intent mentions are not claims.
- `JobMatcher` breakdown returns only categories in the active weight set.
- Cover-letter assess remains standard mode; fresh-grad routing is a separate follow-up (auto-detect vs toggle).

### Consequences

- Honest gap disclosures no longer inflate proofread penalties.
- Fit UI/export no longer shows inert zero rows for unused scoring modes.

### Flow

```mermaid
flowchart LR
  letter[Letter_text] --> claimed[extract_claimed_technologies]
  claimed --> flag[flag_fabricated_technologies]
  weights[Active_weights] --> breakdown[Match_breakdown_keys]
```

## 2026-08-25 - Cover letter local model A/B (7b vs 4b) and Profile PDF

### Context

Cover-letter quality on local Ollama still matters when the host cannot safely load larger models. An earlier hop to `qwen3.5:9b` coincided with `DRIVER_IRQL_NOT_LESS_OR_EQUAL` (AMD StoreMI / GPU IRQL). The user wants quality gains on `qwen2.5:7b` and a careful compare with `qwen3.5:4b` only.

Separately, Profile needed a readable PDF summary export (not a resume rewrite).

### Decision

- Ship `GET /api/profile/export.pdf` + Profile **Download PDF** (reportlab summary; empty sections omitted).
- Tighten cover-letter writer/rewrite prompts for small models (paragraph budget; rewrite deletes unsupported claims — does not invent JD relevance).
- Document **Review & rewrite** as recommended for local `qwen2.5:7b`.
- Add `scripts/compare_cover_letter_models.py` with a hard allow-list of `qwen2.5:7b` and `qwen3.5:4b`, one-model-at-a-time unload, and cool-down. Reject `qwen3.5:9b`.
- **Measured winner (2026-08-25 sequential A/B, 3 fixed cases, validator mean):** `qwen2.5:7b` (mean 83.0) beat `qwen3.5:4b` (mean 77.67). Keep recommended default on `qwen2.5:7b`. Do not switch Settings defaults to 4b. Do not load `qwen3.5:9b` on this host for cover letters.

### Consequences

- Users can export a profile PDF without leaving the Profile page.
- Local drafting quality improves via prompt + optional review pass without loading 9B.
- Re-run `python scripts/compare_cover_letter_models.py` after prompt changes; report lands under `data/outputs/cover_letter_model_ab.json`.

### Flow

```mermaid
flowchart LR
  profilePdf[Profile_Download_PDF] --> summary[Structured_summary_PDF]
  draft[CL_draft_7b] --> review[Optional_review_rewrite]
  review --> validate[Deterministic_validator]
  ab[compare_script] -->|one_model_at_a_time| seven[qwen2.5_7b]
  ab --> four[qwen3.5_4b]
  ab -->|forbid| nine[qwen3.5_9b]
```

## 2026-08-21 - Cover letter Phase C JD application-instruction adherence

### Context

Phase B grounds optional company-mission briefs. Some JDs instead ask for a short “why this interests you” answer or to include a GitHub/portfolio link. A full grounded letter can still fail that ask.

### Decision

- Ship always-on conservative regex detection for two patterns only: length-constrained why-interest, and explicit inclusion asks.
- On why-interest detection: **replace** the letter with a short answer sized to the stated range (not append).
- Mission brief is optional grounding; Phase C does not require `enable_company_mission`.
- Soft validation issues for length mismatch and missing inclusions; relax TOO_SHORT / FEW_PARAGRAPHS / NO_CALL_TO_ACTION in short-answer mode.
- No Settings kill switch in v1. Human review gate: inspect one real JD short-answer before live use.

### Consequences

- Generate may silently switch to short-answer format when detection matches.
- Missed detection still produces a normal letter (safe default).

### Flow

```mermaid
flowchart TD
  jd[JD text] --> detect[Regex detect]
  detect -->|none| standard[Standard letter]
  detect -->|why_interest| short[Short answer REPLACE]
  detect -->|inclusion_only| standard
  mission[Phase B brief if any] -.-> short
  short --> validate[Length and inclusion checks]
  standard --> validate
```

## 2026-08-20 - Cover letter Phase B company-mission spike

### Context

Phase A (JD PDF/DOCX text extract) is shipped. Phase B must not enable a live `enable_company_mission` toggle until the user reviews real search+verify output. Spike axis is name ambiguity and entity structure (not obscure foreign companies), using three pipeline companies.

### Spike method

- Fixtures: `apps/backend-py/scripts/fixtures/company_mission_spike.json` (minimum JD disambiguators; full JD paste optional later).
- Script: `apps/backend-py/scripts/spike_company_mission_search.py` (DuckDuckGo HTML via `requests` + BeautifulSoup; no Cursor MCP; no new paid search API).
- Helpers: `apps/backend-py/src/generation/company_mission.py` (verify-against-JD-facts, legible skip reasons, extractive paraphrase fallback). Unwired to cover-letter generate.
- Artifact: `apps/backend-py/scripts/output/company_mission_spike_20260820T160132Z.json` (gitignored).
- Unit tests: `tests/unit/test_company_mission.py` (9 passed), including synthetic Akro-Mils collision skip.

### Results (live run)

| Case | Status | Source | Notes |
|------|--------|--------|-------|
| Golden Agri-Resources (`pass_canary`) | **pass** | `https://www.golden-agri.com/sustainability/` | fact_match_ratio 1.0. Canary OK. |
| Akro AI (`reject_collision`) | **pass** (correct entity) | `https://www.thesaasnews.com/news/akro-raises-700000-pre-seed/` | JD-fact query kept results on Singapore AI / document-processing / pre-seed. No Akro-Mils in top fetches. Unit test still proves shelving pages skip. |
| Naval Group Far East (`entity_structure`) | **pass** (SG entity page) | `https://www.naval-group.com/en/singapore` | Page text names Naval Group Far East and Singapore Navy support; not a generic France-HQ-only blurb. fact_match_ratio 0.5. |
| Summit Soft (`expect_skip`) | **skip** (live) | — | Generic name + niche JD facts. Search returned topic pages (BSF / aquaculture), not the company. `skip_reason`: "company name ambiguous, no JD-fact match cleared threshold (no candidate cleared company-name and JD-fact gates)". Artifact: `company_mission_spike_20260820T160815Z.json`. |

Paraphrase samples (Ollama `qwen2.5:7b`):

- Golden Agri: focuses on sustainable agriculture and commodity trading / plantation operations.
- Akro: Singapore-based AI startup for automated document processing; pre-seed context retained.
- Naval Group Far East: maintenance and support for Formidable frigates and Singapore Navy floating sea barrier.

### User review (2026-08-21)

- Three go-criteria accepted as genuine (not technicalities): canary, collision avoidance with verifiable Akro funding source, subsidiary-specific Naval paraphrase.
- Known gaps retained: (1) first trio never exercised live skip — addressed by Summit Soft probe above; (2) Golden Agri excerpt was footer-ish — paraphrase luck; harden substantive extraction before trusting default-on.
- Recommendation accepted: core logic strong enough; keep toggle default **off** until product wire; live skip now observed.

### Decision

- Spike search path (DDG HTML) is **adequate** for these cases; do not add Brave by default.
- Verify-or-skip helpers are worth keeping. Live skip path rendered a legible `skip_reason`.
- Product wire shipped (2026-08-21): Settings `cost_limits.enable_company_mission` default **off**; `resolve_company_mission` in cover-letter generate; `mission_context` on response; writer uses brief only when present; 28s resolve deadline + per-request timeouts; main-content / anti-boilerplate excerpt extraction.
- Do not treat footer-tolerant paraphrase as proof that extraction is production-ready — hardening is in place; re-check Golden Agri excerpts if enabling for daily use.

### Consequences

- Toggle remains default off. Operators opt in from Settings.
- Cover-letter generate without the toggle behaves as before (`mission_context.status=disabled`).
- Follow-up: optional UI surfacing of `mission_context` on the Cover Letter page.

### Flow

```mermaid
flowchart LR
  fixtures[JD fixtures] --> query[Build search query]
  query --> search[DuckDuckGo HTML]
  search --> fetch[Fetch top pages]
  fetch --> verify[Score vs JD facts]
  verify -->|pass| paraphrase[Ollama or extractive]
  verify -->|skip| reason[Legible skip reason]
  paraphrase --> report[Spike JSON report]
  reason --> report
```

## 2026-08-15 - Careers@Gov delayed OpenGovSG dump (Phase 1)

### Context

Source id `careersatgov` was reserved. JobStreet Singapore is already shipped. The user asked to continue Careers@Gov on a public path: re-spike live JSON, then accept a delayed public dump if live search is still no-go. No Playwright, no login, no OData URLs from env.

### Spike (Phase 0 repeat) — live search no-go; delayed dump go

Live `jobs.careers.gov.sg`:

- Next.js App Router HTML (RSC `self.__next_f.push`). No `__NEXT_DATA__`. No `/_next/data/` JSON.
- Homepage is a large shell. Job cards are not inlined as `jobTitle` / `postingNo` JSON.
- `robots.txt` allows `/`, disallows `/api/`, and points to `sitemap.xml`.
- Sitemap (2026-08-15) lists about 2,182 public job URLs (about 1,889 `hrp`, 293 `greenhouse`). That is a URL index, not a search JSON contract.
- Guessed `/api`, `/api/jobs`, `/odata`, `/graphql`, `/api/v1/jobs`, `/api/v1/search` return HTML 404. HTML mentions `/api/v1/auth` only.
- Job HTML and `RSC: 1` payloads are Flight/RSC chunk graphs, not a documented job JSON API.
- Do not scrape those HTML/RSC pages. Do not call `/api/` (robots disallow). Do not hunt OData secrets.

`data.gov.sg`:

- Public catalogue search returns workforce statistics (staff strength, inflow/outflow, MOM vacancy counts). There is no Careers@Gov job-listings dataset.

OpenGovSG delayed dump (go):

- Public processed file: `https://raw.githubusercontent.com/opengovsg/careersgovsg-jobs-data/main/data/job-listings.json` (MIT).
- About 11 MB, about 1,900 rows. Schema is documented in that repository. Fields include title, agency, dates, JD text, platform (`hrp` / `greenhouse` / `workable`).
- Git history shows updates about twice per day. Last dump commit seen in the spike: 2026-08-14 08:10 UTC (about 0.5-2 days behind the live board).
- Upstream OData URLs stay unpublished. Job Raider must not read them from env.

Rate / ToS: one dump download, local keyword filter, cap 60 rows. Cache the dump in process for 6 hours. Personal-use tooling.

### Decision

- Ship `JobSource.CAREERSATGOV` + `CareersAtGovScraper` as a **delayed catalog**, not live search.
- Default `CAREERSATGOV_ENABLED` off. Operators must set `CAREERSATGOV_ENABLED=1` to register the source.
- Skip HTTP when the search location is outside Singapore or remote (`SINGAPORE_SCOPED_SOURCES`).
- Set `last_seen_at` from dump `Last-Modified`, not wall-clock now. Store `catalog_kind=delayed_dump` and `dump_snapshot_at` on listing metadata.
- Do not present dump rows as live "just posted".
- Do not implement Playwright, login, or international JobStreet.

### Consequences

- SourceSelector shows `careersatgov` via `GET /jobs/sources` only when the kill switch is on.
- Singapore Jobs search can return CAG rows after opt-in, with snapshot time in metadata.
- Catalog may mix MCF, JobStreet, and delayed CAG rows for related vacancies. Existing dedupe applies.

### Flow

```mermaid
flowchart TD
  Search["Jobs or Pipeline search"] --> Geo{"Singapore or remote?"}
  Geo -->|no| Skip["Skip Careers@Gov"]
  Geo -->|yes| Enabled{"CAREERSATGOV_ENABLED?"}
  Enabled -->|no| Unreg["Not in ScraperManager"]
  Enabled -->|yes| Dump["GET public OpenGovSG job-listings.json"]
  Dump --> Filter["Local keyword filter cap 60"]
  Filter --> Map["Map row to JobListing last_seen_at = dump snapshot"]
  Map --> Catalog["catalog.json upsert"]
  Catalog --> UI["SourceSelector careersatgov"]
```

## 2026-08-15 - JobStreet Singapore public JSON adapter (Phase 1)

### Context

MCF Phase 1 is in daily use. The user asked to look into JobStreet, then Careers@Gov. Source id `jobstreet` was already reserved. JSearch remains the JobStreet-adjacent path for other countries. Dedicated JobStreet must be Singapore only (`jobstreet.com.sg` / `sg.jobstreet.com`). No login, no Playwright, no MY/PH/ID hosts.

### Spike (Phase 0) — go

- Official SEEK partner GraphQL requires a partnership and OAuth. Out of scope.
- Deprecated Chalice v4 (`/api/chalice-search/v4/search`) returns HTTP 404.
- Public v5 search is live: `GET https://sg.jobstreet.com/api/jobsearch/v5/search`.
- Required query params: `siteKey=SG-Main`, `sourcesystem=houston`, `keywords`, `where=Singapore`, `page` (one-based), `pageSize`, `locale=en-SG`.
- No login or session cookie on a capped probe. Caps stay at 20 per page, max 3 pages, max 60 results.
- Search card fields: `id`, `title`, `companyName` / `advertiser`, `locations` (`countryCode`, `label`), `teaser`, `bulletPoints`, `salaryLabel`, `workTypes`, `workArrangements`, `listingDate`.
- Full JD is not in the search payload. Public GraphQL `POST https://sg.jobstreet.com/graphql` accepts `{ jobDetails(id) { job { id title content abstract } } }` without login. `content` is HTML.
- Host rule: `www.jobstreet.com.sg/api/jobsearch/v5/search` ignores keywords and `where` and returns about 170k Australian jobs. The adapter must call `sg.jobstreet.com` only. Public listing URLs stay on `www.jobstreet.com.sg/job/{id}`.
- Rate and ToS: same personal-use stance as MCF. Prefer stop over aggressive pagination. Official partner API is the long-term documented path if SEEK grants access.

### Decision

- Ship `JobSource.JOBSTREET` + `JobStreetScraper` with the same caps and kill switch pattern as MCF (`JOBSTREET_ENABLED`).
- Skip HTTP when the search location is outside Singapore or remote.
- Drop cards whose `countryCode` is not `SG`.
- Map teaser plus bullet points as the search description. Optional GraphQL detail fetch is for `get_job_details` only (not every search row).
- Do not add Malaysia, Philippines, or Indonesia JobStreet sources.
- JSearch stays enabled and still follows the search location.

### Consequences

- SourceSelector shows `jobstreet` via `GET /jobs/sources` when enabled.
- Set `JOBSTREET_ENABLED=0` to unregister the scraper without code changes.
- Catalog may contain both JSearch and JobStreet rows for the same vacancy. Existing catalog dedupe applies.

### Flow

```mermaid
flowchart TD
  Search["Jobs or Pipeline search"] --> Geo{"Singapore or remote?"}
  Geo -->|no| Skip["Skip JobStreet HTTP"]
  Geo -->|yes| Host["GET sg.jobstreet.com v5 search"]
  Host --> Filter["Keep countryCode SG only"]
  Filter --> Map["Map card to JobListing"]
  Map --> Catalog["catalog.json upsert"]
  Catalog --> UI["SourceSelector jobstreet"]
  Detail["GET job details"] --> GQL["POST sg.jobstreet.com/graphql jobDetails"]
```

## 2026-08-15 - Careers@Gov Phase 0 spike (no-go for live adapter)

### Context

Careers@Gov source id `careersatgov` is reserved. Geography policy already treats it as Singapore-scoped. The user asked for a public-JSON spike after JobStreet.

### Spike (Phase 0) — no-go

- `https://www.careers.gov.sg/` and `https://jobs.careers.gov.sg/` are Next.js HTML shells.
- Guessed public paths (`/api`, `/odata`, `/api/jobs`) return HTML 404. No MCF-style search JSON on the public host.
- OpenGovSG publishes a processed dump at `github.com/opengovsg/careersgovsg-jobs-data` (`data/job-listings.json`). That is a third-party daily snapshot, not a live board search API. The repo treats the upstream OData URLs as confidential secrets. Do not hunt for or hardcode those URLs.
- Some agencies also post via public Greenhouse or Workable APIs. That is a partial inventory, not Careers@Gov search.

### Decision

- Do not ship a Careers@Gov scraper in this pass.
- Do not scrape HTML, logins, or confidential OData.
- Keep `careersatgov` reserved on request models and in `SINGAPORE_SCOPED_SOURCES`.

### What would unblock

- A documented public search or detail JSON on `jobs.careers.gov.sg` that works with capped anonymous HTTP, or
- An official PSD open-data API, or
- An explicit later decision to consume the published OpenGovSG dump as a delayed catalog (full-file download, not keyword search).

### Flow

```mermaid
flowchart TD
  Spike["Careers@Gov Phase 0"] --> Hosts["careers.gov.sg and jobs.careers.gov.sg"]
  Hosts --> HTML["Next.js HTML only"]
  HTML --> NoGo["No live adapter"]
  Dump["OpenGovSG published dump"] --> Later["Optional later catalog path"]
```

## 2026-08-15 - Singapore boards are Singapore/remote only

### Context

Jobs search defaults to location Singapore. MCF listings use district names (`Islandwide`, `D07 Middle Road...`) that do not contain "Singapore", so the text post-filter dropped every row.

### Decision

- Treat MyCareersFuture and Careers@Gov as Singapore-scoped sources. Match Singapore/SG without requiring that word in the district string.
- Allow Remote when the listing is remote or hybrid.
- Do not query these boards for other countries. Overseas MCF rows stay excluded from Singapore searches.
- Careers@Gov is not scraped yet; the same geography rule is reserved for Phase 2.
- Dedicated JobStreet, if added, is JobStreet Singapore only. Do not add Malaysia / Philippines / Indonesia JobStreet sources until Singapore is fully working. JSearch stays the current JobStreet-adjacent path and still follows the search location.

### Consequences

- Default Singapore Jobs search keeps MCF district listings.
- A New York search with MCF selected returns no MCF rows and does not call the MCF API.

### Flow

```mermaid
flowchart TD
  Search["Jobs search"] --> Geo{"Singapore-scoped source?"}
  Geo -->|no| Text["location_matches on listing text"]
  Geo -->|yes| Scope{"Requested location"}
  Scope -->|"Singapore / SG / empty"| Keep["Keep unless overseas"]
  Scope -->|Remote| Remote{"Remote or hybrid?"}
  Remote -->|yes| Keep
  Remote -->|no| Drop["Drop"]
  Scope -->|other country| Skip["Skip board / drop listing"]
```

## 2026-08-14 - MyCareersFuture public JSON adapter (Phase 1)

### Context

Singapore inventory gaps: MCF and Careers@Gov are not covered by LinkedIn/JSearch well. Plan locked public HTTP/JSON only, no login, no Playwright for SG boards in v1.

### Spike (Phase 0) — go

- Endpoint: `GET https://api.mycareersfuture.gov.sg/v2/jobs?search=&limit=&page=`
- No login, CAPTCHA, or undocumented auth headers on a capped probe.
- Useful fields: `uuid`, `title`, `postedCompany`, `description`, `salary`, `skills`, `metadata` (`expiryDate`, `jobDetailsUrl`, posting dates), employment types, address, position levels.

### Decision

- Ship `JobSource.MYCAREERSFUTURE` + `MyCareersFutureScraper` with hard caps (20/page, max 3 pages, max 60 results), rate limit ~1.5s, kill switch `MCF_ENABLED`.
- Treat the endpoint as personal-use tooling, not an official developer API. Prefer stop over aggressive pagination.
- Do not store board credentials on resume profiles. MCF needs none.
- Defer Careers@Gov and dedicated JobStreet until MCF is stable in daily Jobs search.

### Consequences

- SourceSelector shows `mycareersfuture` via `GET /jobs/sources` when enabled.
- Catalog upsert refreshes `last_seen_at`; expiry maps from MCF `expiryDate`.
- Set `MCF_ENABLED=0` to unregister the scraper without code changes.

### Flow

```mermaid
flowchart TD
  Search["Jobs or Pipeline search"] --> Manager["ScraperManager"]
  Manager --> MCF["MyCareersFuture"]
  MCF --> Cap{"MCF_ENABLED and page caps"}
  Cap -->|off or over cap| Stop["Stop"]
  Cap -->|ok| HTTP["Public JSON HTTP"]
  HTTP --> Map["Map to JobListing"]
  Map --> Catalog["catalog.json upsert"]
  Catalog --> UI["SourceSelector"]
```

## 2026-08-14 - Applications Expired bucket

### Context

Jobs already hide expired catalog listings. Applications had no join to `listing_status`, so saved or applied jobs whose posting had closed stayed indistinguishable from live ones.

### Decision

- Join catalog status onto dashboard and detail by `application_id` == `job_id`. Missing catalog rows (external `ext-` ids) stay unknown, not expired.
- Show an Expired badge on All/Saved/Hidden. Add an Expired tab and summary count. Do not hide expired from All: the user already tracked the application.
- No live URL HEAD check.

### Consequences

- Expired is a triage bucket, not a delete.
- Re-scraping a listing updates `last_seen_at` and can move it out of Expired.

### Flow

```mermaid
flowchart TD
  Dash["GET applications dashboard"] --> Catalog["catalog.json by job_id"]
  Catalog -->|hit| Status["listing_status"]
  Catalog -->|miss| Unknown["no listing_status"]
  Status --> All["All tab plus Expired badge"]
  Status --> Tab["Expired tab"]
  Unknown --> All
```

## 2026-08-14 - Job Fit explanation must not invent transferable fit

### Context

Heuristic Job Fit correctly scored a Facilities Coordinator JD as skip (40/100). The on-demand explanation still listed Python/Docker as strengths “applicable to work order scheduling” and told the candidate to retrain into facilities and Microsoft Office.

### Decision

- Reuse skip verdict and the cover-letter domain-overlap check as a weak-fit context.
- Strengths and prep talking points may only name literal resume/JD overlaps. Analogical glue is forbidden.
- On weak fit, improvements recommend skipping unless the candidate intends a career change. Do not recommend unrelated retraining.
- Cover-letter “Explain this letter” treats analogical bridges as concerns.

### Consequences

- The score stays heuristic. Only the prose changes.
- A matching software JD is unchanged: strengths may still cite matched skills.

### Flow

```mermaid
flowchart TD
  Score["Heuristic Job Fit"] --> Explain["Explain this score"]
  Explain --> Weak{"Skip or low domain overlap?"}
  Weak -->|yes| Literal["Literal overlaps only. Recommend skip."]
  Weak -->|no| Normal["Strengths from matched skills"]
```

## 2026-08-14 - Cover letter analogical overclaim on low JD overlap

### Context

Proofread already rejected mismatched JDs (Facilities Coordinator vs an AI/LLM resume). The writer still invented relevance: resume-true facts (Python, LlamaIndex, evaluation pipelines) mapped onto JD-only duties (“similar to work orders”, “prepared me for facility statistics”). Review & rewrite treated missing JD mapping as a factual gap and could push the drafter to connect harder.

### Decision

- Compute a cheap JD-vs-resume domain overlap. Below 0.15, inject mismatch writer rules: mention company and role, restate resume facts, omit unsupported duties, do not analogize.
- Change the standing connect rule: only map experience onto job requirements that also appear on the resume.
- On mismatch, drop selector project-alignment reasons so the prompt cannot teach invented fit.
- Reviewer: missing JD mapping is not a factual gap. Analogical bridges are. On mismatch, prepend a rewrite guard so Review & rewrite cannot demand more JD mapping.
- New hard-fail issue `analogical_claim`: glue phrases (`similar to`, `prepared me for`, `is like`, …) whose target contains JD-only duty words. Triggers one grounding rewrite. Soft `ungrounded_claims` stay score-only.

### Consequences

- A deliberately mismatched JD should produce a short honest restatement, not a forced-fit story.
- A nearby tech JD with extra stack is still covered by tech redaction; analogical “Django is similar to React” is now a hard fail.
- One extra rewrite call when analogical glue survives the first draft.

### Flow

```mermaid
flowchart TD
  JD["Job description"] --> Overlap["JD vs resume domain overlap"]
  Overlap -->|below 0.15| Mismatch["Mismatch writer rules"]
  Overlap -->|0.15 or above| Normal["Connect only to resume-supported requirements"]
  Mismatch --> Write["First draft"]
  Normal --> Write
  Write --> Review{"Review and rewrite on?"}
  Review -->|yes and mismatch| Guard["Do not request more JD mapping"]
  Review -->|yes and overlap| ReviewNorm["Normal critique"]
  Guard --> Proof["Deterministic proofread"]
  ReviewNorm --> Proof
  Write --> Proof
  Proof --> Analog{"analogical_claim?"}
  Analog -->|yes| Rewrite["One grounding rewrite"]
  Analog -->|no| Score["Score-based result"]
  Rewrite --> Proof2["Proofread again"]
```

## 2026-08-13 - Cover letter hard-fail and JD-stack redaction

### Context

The omit + proofread work flagged fabricated technologies, inflated duration, and bad percentages, but two holes remained. The writer prompt still listed JD Required Skills and the raw description (TensorFlow / AWS / React), so the model kept echoing them. Proofread only subtracted points; with `strict_mode=False` a letter could stay `is_valid` and look sendable.

### Decision

- Redact known technologies that are not on the resume from the writer job context. List only overlapping JD skills. Do not name missing tools in the first-write prompt.
- Hard-fail issues (`fabricated_technology`, `inflated_duration`, `inconsistent_metric`, `fabricated_experience`) force `recommendation=reject` and `is_valid=False` regardless of numeric score. Scope inflation and technique mismatch stay as score penalties (they are noisier).
- After a hard-fail proofread, rewrite once using a structured critique, then proofread again.
- Deep (LLM) validation cannot override a deterministic hard-fail.

### Consequences

- First-write prompts no longer teach JD-only stacks.
- Proofread “Ready to send” cannot appear on a letter that names resume-absent tools or invents years/%.
- A bad first draft costs one extra writer call.

### Flow

```mermaid
flowchart TD
  JD["Job description"] --> Redact["Redact resume-absent tech"]
  Profile["Profile skills"] --> Redact
  Redact --> Write["Writer first draft"]
  Write --> Proof["Deterministic proofread"]
  Proof --> Hard{"Hard-fail issues?"}
  Hard -->|yes| Rewrite["One grounding rewrite"]
  Rewrite --> Proof2["Proofread again"]
  Proof2 --> Reject["is_valid false if still hard-fail"]
  Hard -->|no| Send["Score-based approve / revise"]
```

## 2026-08-13 - Listing lifecycle catalog (age / last-seen)

### Context

Jobs search was live-only. `GET /jobs/{id}` and `POST /jobs/{id}/score` returned 501. Pipeline snapshots used file mtime, not per-listing last-seen, so stale LinkedIn/JSearch cards stayed in the Jobs list with no Expired or Scraped today signal.

### Decision

- Keep JSON file storage. Add `last_seen_at` on `JobListing` (optional; fall back to `scraped_at`). Do not default it to `now()` on load.
- Canonical catalog `data/listings/catalog.json` keyed by `job_id`. Upsert on live search and pipeline dedupe. Timestamped snapshot files remain for pipeline history; cleanup skips the catalog.
- Status is computed at read time: expired when the application deadline has passed, or last-seen age is at least 30 days. An old `posted_date` stays active if the listing was seen recently. No live URL HEAD check in v1.
- Jobs UI hides expired listings by default and offers Show expired plus Scraped today filters.

### Consequences

- `GET /jobs/{id}` and `POST /jobs/{id}/score` read the catalog (404 until a search or Discover run stores the job).
- Overnight, yesterday's shortlist is no longer Scraped today; it stays active until the 30-day last-seen window.

### Flow

```mermaid
flowchart TD
  Scrape["Search or Discover"] --> Catalog["catalog.json last_seen_at"]
  Catalog --> Status{"Deadline passed or last-seen 30 days?"}
  Status -->|yes| Expired["expired hidden by default"]
  Status -->|no| Active["active plus Scraped today when same day"]
  Catalog --> Get["GET /jobs/id"]
  Catalog --> Score["POST /jobs/id/score"]
```

## 2026-08-13 - Cover letter omit + hard-fail for JD-driven fabrication

### Context

Cover letters for JDs that asked for stacks and years beyond the resume invented proficiency claims (Node, TensorFlow, Azure), inflated duration (“over 2 years” vs ~1 year), and misstated relative gains (“nearly 46%” from 52%→78%). Soft grounding also passed missing JD skill terms into the overlap vocabulary, which could legitimize JD echo.

### Decision

- Two-layer defense: harden modern/classic write+rewrite rules (omit absent tools; no pivot-confession letters; no invented years/%) and filter ``keywords_to_emphasize`` to resume-supported names before prompting.
- Soft ungrounded ``jd_terms`` = job title + company only. Named tech remains enforced by ``FABRICATED_TECHNOLOGY``.
- New hard checks: ``flag_inflated_duration_claims`` (merged non-overlapping experience intervals + optional skill years) and ``flag_inconsistent_percent_claims`` (accept absolute points or relative % within 2 pts). Qualitative “nearly doubled” without endpoints is out of scope for v1.
- Issues ``inflated_duration`` / ``inconsistent_metric`` (−10 each) in the existing severity-weighted penalty cap.

### Consequences

- Proofread should hard-fail reproduced fabrications even when the model ignores prompt rules.
- Letters that correctly restate resume numbers (26 pp or ~50% relative for 52→78) are not flagged.
- Duration findings depend on accurate dated ``experience`` on the stored profile.

### Flow

```mermaid
flowchart TD
  JD["JD + selection keywords"] --> Filter["Filter keywords to resume SoT"]
  Filter --> Writer["Write / rewrite with omit rules"]
  Writer --> Letter["Letter body"]
  Letter --> Tech["FABRICATED_TECHNOLOGY"]
  Letter --> Years["inflated_duration merged intervals"]
  Letter --> Pct["inconsistent_metric A% to B% vs Z%"]
  Letter --> Soft["soft ungrounded title/company only"]
  Tech --> Penalty["severity-weighted penalty"]
  Years --> Penalty
  Pct --> Penalty
  Soft --> Penalty
  Penalty --> UI["Proofread UI"]
```

## 2026-08-12 - Verbatim Technical Skills section extraction

### Context

LLM resume parsing asked for a short categorized skills object and exemplified umbrella domains (`Machine Learning`, `Web Development`). The model summarized a ~20-item Technical Skills line into ~11 skills, which made Strength Assessment counts and cover-letter tech allowlists incomplete. An early merge then unioned LLM/project-stack names back in, overshooting to ~26 unique skills.

### Decision

- Deterministically parse the Technical Skills / Skills section (split on commas / `|` / bullets / newlines).
- When that section exists, it is the **sole** source of `profile.skills` (verbatim, case-insensitive dedupe). Project/experience tech stacks stay on those entities and do not inflate the skills count.
- When a Projects section lists per-project tech lines, each project's `technologies` are overwritten from **that project block only** (corrects LLM misattribution such as Experience PostgreSQL onto Agent-C, and under-inclusion on long stacks). Blank lines between a project name and its tech line (common in PDF extraction) still bind; wrapped tech lines are merged. Bullet/prose body text is never comma-split into tags, even when it contains commas.
- Experience/project `description` is never shown again as `highlights[0]`: if description is empty, bullet 1 becomes the description and is removed from the list; if description already matches bullet 1, that bullet is dropped.
- Project `description` that is only the same tech-stack line as `technologies` is cleared (and hidden in Profile UI) so the stack is not shown twice as prose and tags.
- Resume JSON mapping is null-safe and per-entry isolated: null list items, scheme-less project URLs, bad GPA, and null `target_job`/`apprenticeship` no longer throw into rule-based fallback (which wiped Experience/Projects). Rule-based wipe is limited to LLM call / JSON extract failures.
- Each successful resume parse records `metadata.resume_parse` (`parsed_at`, `duration_ms`, `model`, `provider`, `method`) and exposes it on `GET /profile` / upload response for Profile UI confirmation.
- Profile/UI datetime display format and timezone are local Appearance preferences (system default, profile-location inference, or manual IANA zone); they do not sync to the backend. Shared ``formatDate`` / ``formatDatetime`` apply them across the app.
- When no Skills section is found, fall back to LLM/lexicon skills and reject invented umbrella domains unless the exact phrase appears on the resume.
- Keep LLM input truncation, but always run section extraction on the full resume text.
- Profile UI counts and cover-letter grounding continue to read `profile.skills`.

### Consequences

- Re-upload (or re-parse) the resume after deploy; stored profiles are not auto-migrated.
- Strength Assessment and radar percentages update from the corrected `profile.skills` length/categories.
- Naming Azure OpenAI / Google Gen AI only on a project card does not put them on the Technical Skills allowlist unless they also appear in the Skills section.

### Flow

```mermaid
flowchart TD
  Resume["Resume text"] --> Section{"Technical Skills section found?"}
  Section -->|yes| Skills["profile.skills = section tokens deduped"]
  Section -->|no| LLM["LLM or lexicon skills filtered"]
  LLM --> Skills
  Skills --> UI["Strength count + radar"]
  Skills --> Ground["Cover-letter tech allowlist"]
  Resume --> Projects["Per-project tech lines from Projects section"]
  Projects --> ProjectTags["project.technologies overwritten"]
```

## 2026-08-11 - Hard-flag JD-only technologies in cover letters

### Context

Cover-letter soft grounding merged JD text into the overlap vocabulary, so the model could copy preferred stacks from the job description (AWS, Kubernetes, MongoDB, Redis) into the letter without a hard fail when sentence overlap still looked plausible. Feedback asked for a simpler source of truth: every named technology in the letter must appear on the resume Technical Skills list.

### Decision

- Allowlist = `profile.skills` excluding soft skills and spoken languages.
- Detect named tools via a curated tech lexicon with alias folding (`k8s` -> `kubernetes`).
- New hard issue `FABRICATED_TECHNOLOGY` (−10 each, same band as technique mismatch).
- Stop passing raw `job.description` into soft ungrounded overlap as JD terms.
- Writer prompts (modern + classic) forbid naming tech absent from Technical Skills.

### Consequences

- JD-only stacks no longer look "grounded" via soft overlap.
- Project/`experience.technologies` are not a second allowlist in v1.
- Ordinary English is not flagged; only lexicon-matched names.

### Flow

```mermaid
flowchart TD
  Letter["Generated letter"] --> Detect["Match curated tech lexicon"]
  Profile["profile.skills Technical SoT"] --> Allow["Allowed tech names"]
  Detect --> Diff["Techs in letter not in allowlist"]
  Diff --> Hard["FABRICATED_TECHNOLOGY hard flag + penalty"]
  Diff --> Details["details.fabricated_technologies"]
```

## 2026-07-28 ? Cover letter grounding uses severity-weighted penalties

### Context

Deterministic cover-letter proofreading flags ungrounded sentences, scope inflation, and technique mismatches. Early scoring applied a flat content deduction per issue type (for example ?20 for any ungrounded claims). Soft vague wording and fabricated scope therefore produced similar scores, even when writing quality improved.

### Decision

Score grounding findings by severity and count instead of a flat per-issue hit:

- Soft ungrounded (weak overlap): ?3 each
- Hard ungrounded (overclaim verbs such as deployed / production / shipped): ?10 each
- Scope inflation: ?12 each
- Technique mismatch: ?10 each
- Cap the grounding bucket at ?50

Issue enums still surface findings for manual review. Only the numeric content score uses the weighted penalty. The validation `details.grounding_penalty` object records the breakdown for UI and debugging.

### Consequences

- Content scores track writing improvement more clearly.
- Soft CTA phrasing no longer equals leadership inflation.
- Callers that assumed a fixed ?20/?15/?15 grounding hit must read `grounding_penalty` instead.

### Flow

```mermaid
flowchart LR
  Flags["Grounding findings"] --> Classify["Classify soft / hard / scope / technique"]
  Classify --> Weight["Apply per-hit weights"]
  Weight --> Cap["Cap at 50"]
  Cap --> Content["Subtract from content score"]
```

## 2026-08-01 ? Neon and Retrowave local color schemes

### Context

Users want optional playful palettes without replacing the default Raid ops look or the light/dark toggle.

### Decision

Add a third appearance layer: `data-scheme` with `default` (Raid), `neon`, and `retrowave`. Persist in localStorage. Remap CSS design tokens for both light and dark. Keep cinematic atmosphere independent.

### Consequences

- Settings Appearance gains a color-scheme picker.
- New schemes require only CSS token packs plus labels; no page rewrites.
- Avoid shipping many schemes until these two are stable in daily use.

## 2026-08-02 ? DISC current-state polish and session safety

### Context

DISC needed clearer work-style framing and tighter submit validation before adding more visualizations. A pre-existing risk allowed client ``session_id`` values to influence result filenames.

### Decision

- Frame DISC as workplace-style practice, not a full personality inventory.
- Validate answers (full coverage, Most != Least) and require UUID ``session_id`` before save.
- Keep richer charts and ladder-based recommendations on standby.

### Consequences

- Invalid DISC submits return HTTP 400.
- Result files stay under ``data/disc_results/`` for UUID session ids only.

## 2026-08-05 - LLM page enrichers stay loosely coupled (ScrapeGraphAI on standby)

### Context

LinkedIn (and similar) detail enrichment still fails when selectors or JSON-LD miss, leaving empty shortlist descriptions. ScrapeGraphAI is a popular LLM+graph scraping option that could help, but better libraries or in-house prompts may appear quickly. Wiring any one vendor deep into `linkedin_scraper` or the pipeline would make swap-out expensive.

### Decision

Do **not** adopt ScrapeGraphAI (or any LLM page enricher) as a core scrape dependency yet. If a spike later proves value, integrate only behind a narrow port:

- Interface such as `JobDetailEnricher` (URL or HTML in; structured fields out, at least `description`)
- Optional/pluggable backend (CSS/JSON-LD first; LLM enricher as fallback only)
- No changes to JSearch or the default search-card scrape path
- Soft dependency (optional extra), feature-flagged, capped per run
- Ollama-first config; no managed cloud API required for the OSS path

Success metrics for any future spike: empty-JD rate down, latency/cost within budget, no auth regressions vs current Playwright session.

### Consequences

- Core pipeline remains deterministic HTML/API scrape + existing post-text LLM tools
- Tomorrow's better enricher can replace the adapter without rewriting scoring, RAG, or shortlist contracts
- Research stays on standby until go/no-go criteria from the considerations list are met

## 2026-08-06 - Appearance UX inspired by Odysseus, housed in Settings

### Context

Odysseus exposes themes in a dedicated Theme window: a swatch-card grid (Themes) plus a Customize panel (colors, harmony, font and layout, save/import/export). Job Raider already has light/dark, cinematic atmosphere, and `data-scheme` presets (Raid, Neon, Retrowave). Users want a richer theme experience without leaving the Settings pattern used by the rest of the product.

### Decision

- Keep Appearance inside **Settings** (not a separate Theme mini-window or top-level tab page).
- Borrow Odysseus **display patterns**: preset cards with three color swatches and a strong selected state; later a Customize section for token-level colors and layout density.
- Grow a **curated** preset list that includes Job Raider-only schemes (Gunmetal, Stained glass, Hackerman) and selected Odysseus-overlap schemes (Terminal, Midnight, Paper, etc.). Do not port the full Odysseus catalog (skip gpt/claude/cute/organs unless explicitly requested later).
- Continue implementing presets as CSS token remaps under `data-scheme` so schemes stay loosely coupled from components.

### Consequences

- Settings swatch grid covers the full curated catalog (Raid through Stained glass).
- Customize (pickers / harmony / density) is phase-two and optional.
- Theme work stays localStorage-only and orthogonal to light/dark and cinematic.

## 2026-08-07 - LLM response cache is allowlisted (kind A only)

### Context

Settings already exposes ``enable_cache`` / ``cache_ttl``, and ``ResponseCache`` exists, but the LLM router never consulted it. "Caching" also conflates four mechanisms: exact response reuse (A), provider prompt-prefix caching (B), Ollama model warm/keep_alive (C), and embedding TTL (D, already live). Wiring everything behind one toggle would risk stale creative cover letters and false cost confidence.

### Decision

- Treat Settings ``enable_cache`` / ``cache_ttl`` as **kind A (response cache) only**. Provider prefix cache (B) and Ollama keep_alive (C) stay separate future work with their own flags.
- Wire ``ResponseCache`` inside ``LLMRouter.generate`` / ``generate_async``.
- Cache only an **allowlist** of TaskTypes that are low-creativity and often re-run on identical inputs: ``validation``, ``jd_extraction``, ``resume_parsing``.
- Additional guard: cache only when ``temperature <= 0.3`` (covers current extract/parse/validate call sites). Creative tasks (cover-letter write/rewrite, assessment generation, etc.) never hit the cache even if Settings cache is on.
- Fail open: cache read/write errors must not block generation.
- Mark ``LLMResponse.cached`` on hits; expose hit/miss counts on router stats.
- Do **not** enable Anthropic ``cache_control`` or Ollama ``keep_alive`` in this change.

### Consequences

- Re-running the same validate/extract/parse request within TTL avoids a second model call.
- Cover-letter generation quality and novelty are unchanged.
- Phases 2+ (prompt hygiene, cloud prefix cache, keep_alive) remain gated in ``tasks/todo.md`` (now in ``tasks/archive/legacy/todo-done.md``).

## 2026-08-07 - Paste JD paths normalize and structure without LLM

### Context

Cover-letter (and resume-analysis) paste flows assumed users would supply clean text, but real use is highlight-drag from LinkedIn/careers pages. Those paths built a ``JobListing`` with only a raw ``description``, skipping ``normalize_job_description`` and ``JDExtractor``. ``JobMatcher`` then awarded the full skills weight when ``job.skills`` was empty, so paste assess scores were optimistically high.

### Decision

- Add ``build_job_listing_from_paste`` (rules only, no LLM): normalize text, then rule-extract skills/requirements/responsibilities while preserving user title/company/location and the full cleaned description.
- Wire cover-letter manual/assess/validate/explain-fit and resume-analysis JD paste through that helper.
- When structured required skills are empty, score skills from description overlap against the profile (mid weight baseline; never full weight).

### Consequences

- Paste and scrape ingestion share the same normalizer.
- Fit scores on paste are less inflated.
- LLM ``JD_EXTRACTION`` on every paste remains optional future work if rules prove thin.

## 2026-08-07 - All JD paste surfaces share one structuring path

### Context

Paste is not limited to the cover-letter tab. Users also drag-copy full JDs into resume analysis, applications track-external, jobs classify/trust/cover-letter payloads, and CLI analyze. Leaving any of those on raw blobs reintroduces optimistic matcher scores and HTML crumb prompts.

### Decision

- Treat every user-supplied job description string as paste input.
- Route full listings through ``build_job_listing_from_paste`` / ``build_job_listing_from_job_data``.
- Route metadata-only storage (applications) through ``clean_pasted_job_description``.
- Do not apply this to LinkedIn profile paste (different domain) or assessment sessions that load jobs by id.

### Consequences

- One module owns paste hygiene for JD text.
- Interview prep from tracked external apps receives cleaned stored descriptions.
- New paste features should import the helper rather than building ``JobListing`` ad hoc.

## 2026-08-07 - Messy JD paste fixtures drive normalizer/extractor hardening

### Context

Highlight-drag pastes routinely include LinkedIn UI chrome, HTML crumbs, mid-sentence cuts, and prose with no section headers. Rules-only structuring must stay honest on those shapes without LLM cost on every paste.

### Decision

- Keep a fixture pack under ``tests/fixtures/jd_paste/`` with golden expectations for clean text, skills, and requirements.
- Harden ``normalize_job_description`` for LinkedIn chrome and trailing highlight cuts.
- Harden ``JDExtractor`` for whole-line section headers, broader skills, and salary patterns that ignore experience years.
- Defer optional LLM ``JD_EXTRACTION`` fallback and frontend paste hints until real-hunt fixtures show rules are thin.

### Consequences

- Paste regressions are caught in unit CI before matcher/LLM paths see bad structure.
- Real job-hunt pastes (PII-stripped) can extend the pack without changing the paste helper API.

## 2026-08-07 - LinkedIn profile normalize and LLM cache flags B/C

### Context

LinkedIn profile paste and URL fetch text included UI chrome (Show more, Connect, follower counts). Assessment freeform and cover-letter bodies lacked bounds. Optional JD LLM extract, Anthropic prompt-prefix cache, and Ollama keep_alive needed settings-backed toggles.

### Decision

- Add ``normalize_linkedin_profile_text`` and ``normalize_user_prose`` in ``text_normalizer.py``; wire LinkedIn analyze/fetch and prose fields.
- Scope Playwright ``fetch_profile_text`` to ``main`` / card selectors before ``body`` fallback.
- Add ``CostLimits.enable_jd_llm_extract``, ``enable_prompt_cache``, ``ollama_keep_alive`` (defaults off/unset).
- Router passes prompt cache and keep_alive into Claude/Ollama clients; cover-letter manual paste may opt into LLM JD extract.

### Consequences

- Profile analysis prompts are cleaner without LinkedIn button noise.
- Three cache kinds are distinct in settings UI: response (A), Anthropic prompt (B), Ollama keep_alive (C).
- JD paste LLM fallback remains opt-in to control API cost.

## 2026-08-07 - Assessment prompt templates restored under prompts

### Context

``question_answering`` and assessment generation/evaluation templates were nested under top-level ``job_scraping`` in ``prompt_templates.yaml``, so ``AssessmentEngine`` could not load ``prompts["assessment_generation"]``.

### Decision

Move those templates back under ``prompts`` and leave ``job_scraping`` with keywords/locations/experience levels only. Keep assessment ``SESSION NONCE`` at the end of the user template for prefix stability.

### Consequences

- Assessment generation loads templates correctly again.
- Phase 2 nonce placement is preserved for future Anthropic prefix cache.

## 2026-08-08 - Default search location Singapore

### Context

The operator is based in Singapore. Config and UI defaults still preferred US metros (San Francisco, New York, Seattle).

### Decision

Set default locations to ``Singapore`` then ``Remote`` in ``search_config.yaml``, ``scoring_config.yaml``, and ``job_scraping`` defaults. Prefill Jobs search and Pipeline location fields with ``Singapore``.

### Consequences

- Fresh searches and pipeline runs target Singapore without profile prefill.
- Profile target locations still override when the user enables profile-target prefill.

## 2026-08-10 - Opt-in classic cover letter style

### Context

TheJobInterviewGuide-style formal letters are useful for some applications, but adopting that template as the only path would undo modern grounding and reopen generic openings.

### Decision

- Add ``style: modern|classic`` (default ``modern``) on cover-letter generate/validate.
- Classic changes structure (salutation, current/prior impact arc, sincerely + name) while keeping shared grounding rules.
- Export formatter continues to supply date/sender chrome; classic LLM output must not emit postal letterhead.
- Soften generic-opening validation only for ``classic``.

### Consequences

- Users can choose formal structure without replacing the modern default.
- Grounding and no-invention constraints remain for both styles.
