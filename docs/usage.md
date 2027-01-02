# Job Raider - User Guide

## Quick Start

### Prerequisites

- Python 3.11+
- WSL 2 (Windows) or Linux/macOS
- NVIDIA GPU with 8GB+ VRAM (recommended)
- Ollama installed (for local models)
- Anthropic API key (optional, for fallback)

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/job-raider.git
cd job-raider

# Run setup (creates apps/backend-py/.venv, installs Python + Node deps)
./setup.sh

# Pull Ollama models
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b

# Configure backend credentials
cp apps/backend-py/.env.example apps/backend-py/.env
# setup.sh writes a random API_KEY into both env files; they must match
# Edit apps/backend-py/.env — add ANTHROPIC_API_KEY, RAPIDAPI_KEY if needed
# Auth is required unless AUTH_DISABLED=1 is set in the backend .env

# Configure frontend
cp apps/frontend-ts/.env.example apps/frontend-ts/.env.local
# Edit apps/frontend-ts/.env.local — BACKEND_API_URL and the same API_KEY
```

### Running Locally

```bash
# Start both services together, in one split view (mprocs; q quits)
make dev

# Or start them individually
make dev-api          # FastAPI backend on :8000
make dev-frontend     # Next.js dashboard on :3000
```

Open http://localhost:3000 in your browser.

## Discover then review on Jobs

Default Pipeline mode is **Discover**: scrape through score/RAG, persist a shortlist, and stop. Apply is never the silent default.

```mermaid
flowchart LR
  Pipeline["Pipeline Discover"] --> Score["Scrape to score/RAG"]
  Score --> Shortlist["Persist shortlist"]
  Shortlist --> Jobs["Jobs review"]
  Jobs --> Save["Save / skip"]
  Jobs --> Apply["Apply selected or one-by-one"]
```

1. On **Pipeline**, leave mode as Discover (recommended). Start the run.
2. When complete, open **Review on Jobs** (or go to Jobs). The feed shows the latest shortlist with a run banner (counts and run id).
3. Review listings, Save, or Apply one-by-one (dry-run by default). No automatic submit after discover.
4. To apply on the company site, open the job and follow [Apply on the company site](#apply-on-the-company-site).
5. Optional: switch Pipeline to **Full pipeline (advanced)** for detect/generate/submit stages (still defaults to dry-run).

OCR / vision models are not used in this flow — job listings are text scraped from boards.

### Pipeline page options

The **Advanced options** panel on the Pipeline page gives the same controls as the CLI flags. You do not need a terminal to use them.

```mermaid
flowchart TD
  Mode{"Run mode"} -->|Discover| D["Stop stages: Scrape to Semantic Re-rank"]
  Mode -->|Full| F["Stop stages: all stages"]
  F --> Pace["Submission delay and hourly cap"]
  D --> Run["Start run"]
  Pace --> Run
  Fresh["Fresh graduate scoring"] --> Run
```

| UI control | CLI flag | Range | Default | Modes |
|------------|----------|-------|---------|-------|
| Fresh graduate scoring | `--fresh-grad` | on or off | off | Discover, Full |
| Stop after stage | `--stop-at` | stages of the mode | all stages | Discover, Full |
| Delay between submissions (s) | `--submission-delay` | 0.5 to 60 | 2 | Full |
| Max submissions per hour | `--max-submissions` | 1 to 100 | 30 | Full |

- In Discover mode, the last stage you can select is Semantic Re-rank. The API rejects a later stop stage.
- When you change from Full to Discover, a stop stage that Discover does not have is cleared.
- The **Fresh graduate** switch on the Jobs search bar applies the same scoring to a direct search.

### Basic Usage

#### Interactive Mode

```bash
cd apps/backend-py
python main.py --interactive
```

This will guide you through:
1. Providing your resume path
2. Entering job keywords
3. Specifying locations
4. Choosing sources
5. Confirming options

#### CLI Mode

```bash
# Basic search with dry run
cd apps/backend-py
python main.py \
  --resume my_resume.pdf \
  --keywords "python engineer" \
  --locations "new york remote" \
  --dry-run

# Full pipeline with submission
cd apps/backend-py
python main.py \
  --resume my_resume.pdf \
  --keywords "fintech AI" \
  --locations "remote" \
  --sources linkedin jsearch \
  --no-dry-run

# Stop after scoring
cd apps/backend-py
python main.py \
  --resume my_resume.pdf \
  --keywords "SWE" \
  --stop-at score_and_rank
```

## Command-Line Options

### Required Arguments

| Option | Description |
|--------|-------------|
| `--resume PATH` | Path to your resume (PDF or DOCX) |
| `--keywords WORDS` | Job keywords to search (space-separated) |
| `--locations LOCS` | Job locations (space-separated) |

### Optional Arguments

#### Search Options

| Option | Description | Default |
|--------|-------------|---------|
| `--sources` | Sources to search | all |
| `--target-keywords` | Additional profile keywords | - |
| `--target-locations` | Additional profile locations | - |
| `--target-experience` | Experience levels | - |

#### Pipeline Options

| Option | Description | Default |
|--------|-------------|---------|
| `--dry-run` | Simulate submissions | true |
| `--no-dry-run` | Enable actual submissions | - |
| `--skip-submission` | Skip submission entirely | false |
| `--stop-at STAGE` | Stop after this stage | - |

Resume from a stage is not available. The pipeline does not save the output of each stage, so every run starts at the scrape stage.

#### Scoring Options

| Option | Description | Default |
|--------|-------------|---------|
| `--min-score` | Minimum relevance (0-100) | 60 |
| `--fresh-grad` | Enable fresh graduate scoring mode | false |
| `--scam-threshold` | Scam confidence (0-1) | 1.0 |
| `--max-jobs` | Jobs to present | 20 |

**Fresh Graduate Mode:**
When `--fresh-grad` is enabled, the scoring algorithm adjusts to prioritize projects and education over work experience:

- **Projects (35%)** - Academic projects, portfolio, hackathons
- **Skills (30%)** - Technical skills match against job requirements
- **Education (20%)** - Degree level, major relevance, GPA
- **Experience (10%)** - Internships, part-time work (reduced weight)
- **Location (5%)** - Geographic preferences

The minimum score threshold is also reduced to 50 (from 60) to increase opportunities for entry-level candidates.

#### Submission Options

| Option | Description | Default |
|--------|-------------|---------|
| `--submission-delay` | Delay between submissions (sec) | 2.0 |
| `--max-submissions` | Max submissions per hour | 30 |

#### Storage Options

| Option | Description | Default |
|--------|-------------|---------|
| `--data-dir` | Data storage directory | data |
| `--results-dir` | Results directory | data/results |

#### Logging Options

| Option | Description | Default |
|--------|-------------|---------|
| `--log-level` | Logging level | INFO |
| `--log-file` | Log file path | stdout only |

## Usage Examples

### Example 1: First-Time User

```bash
# Interactive mode for first-time setup
cd apps/backend-py
python main.py --interactive
```

### Example 2: Remote Job Search

```bash
cd apps/backend-py
python main.py \
  --resume ~/Documents/my_resume.pdf \
  --keywords "remote python engineer" \
  --locations "remote united states" \
  --dry-run
```

### Example 3: Target Specific Companies

```bash
cd apps/backend-py
python main.py \
  --resume ~/resume.pdf \
  --keywords "fintech blockchain" \
  --locations "new york san francisco" \
  --sources linkedin \
  --min-score 70
```

### Example 4: High-Volume Application

```bash
cd apps/backend-py
python main.py \
  --resume ~/resume.pdf \
  --keywords "software engineer" \
  --locations "remote" \
  --max-jobs 50 \
  --no-dry-run
```

### Example 5: Fresh Graduate Search That Stops After Scoring

```bash
cd apps/backend-py
python main.py \
  --resume ~/resume.pdf \
  --keywords "python" \
  --fresh-grad \
  --stop-at score_and_rank
```

## Pipeline Stages

### Stage 1: Scrape

Scrapes job listings from configured sources.

```bash
# Specific sources only
cd apps/backend-py
python main.py \
  --resume resume.pdf \
  --keywords "python" \
  --locations "remote" \
  --sources linkedin jsearch
```

### Stage 2: Deduplicate

Removes a listing only when it has the same job ID as an earlier
listing. Other listings stay. Possible duplicates get a flag with a
reason (the same cleaned URL, or the same company, title, and location).

Before the comparison, the stage removes a bracketed ending from a company
name when the ending is only the initials of that name. For example,
"Alpha Beta Council (ABC)" becomes "Alpha Beta Council". Thus one employer has
one name for all sources.

### Stage 3: Filter Scams

Flags potential scam listings using 10 indicators. The default action is
`flag`: the pipeline keeps every posting and records the score. Use
`--scam-threshold` to set the score that counts as a flag (default 1.0).

### Stage 4: Filter by Profile

Filters listings matching your profile preferences (keywords, locations, experience levels, and optional `exclude_internships`).

### Stage 5: Score and Rank

Scores listings by relevance (0-100 scale).

```bash
# Adjust minimum score
cd apps/backend-py
python main.py \
  --resume resume.pdf \
  --keywords "python" \
  --locations "remote" \
  --min-score 70
```

### Stage 6: Detect Auto-Submit

Identifies "Easy Apply" opportunities.

### Stage 7: Present Selection

Shows ranked list for selection.

```bash
# Adjust number of jobs presented
cd apps/backend-py
python main.py \
  --resume resume.pdf \
  --keywords "python" \
  --locations "remote" \
  --max-jobs 30
```

### Stage 8: Generate Resumes

Creates tailored resumes for selected jobs.

### Stage 9: Submit Applications

Submits applications (auto-submit where possible).

```bash
# Dry run (default)
cd apps/backend-py
python main.py --resume resume.pdf --keywords "python" --locations "remote"

# Actual submissions
cd apps/backend-py
python main.py --resume resume.pdf --keywords "python" --locations "remote" --no-dry-run

# Skip submission entirely
cd apps/backend-py
python main.py --resume resume.pdf --keywords "python" --locations "remote" --skip-submission
```

## LinkedIn Profile Analysis

The **LinkedIn Analysis** page evaluates your profile for inbound recruiter attraction and recommends improvements. Open it from the sidebar at `LinkedIn Analysis`.

### Input options

The page provides four tabs so you can provide a profile in the way that suits you:

1. **LinkedIn URL** — paste a public LinkedIn profile URL and click **Analyze**. The backend attempts to fetch the page text using the credentials configured in `apps/backend-py/.env` (`LINKEDIN_EMAIL` and `LINKEDIN_PASSWORD`). The fetched content is merged with anything else you supply before the LLM analyzes it.
2. **Search Profiles** — find LinkedIn profiles by keywords, name, title, company, or location. Results appear as selectable cards. Click **Use this profile** on a result to copy its URL into the LinkedIn URL tab and switch to it. Searching requires the same LinkedIn credentials as the URL tab.
3. **Paste Profile Text** — paste the raw text of a LinkedIn profile (or any bio) directly. This works without LinkedIn credentials.
4. **Fill Sections Manually** — enter structured fields such as headline, summary, experience, education, skills, and career goals. This also works without LinkedIn credentials.

### Requirements for URL fetch and people search

URL-based analysis and people search rely on an authenticated LinkedIn session. Set these variables in `apps/backend-py/.env`:

```bash
LINKEDIN_EMAIL=your-linkedin-email@example.com
LINKEDIN_PASSWORD=your-linkedin-password
```

If the credentials are missing or the session cannot start, the URL tab falls back to analyzing only the data you provided, and the Search tab displays a service-unavailable message.

### Interpreting the results

The analysis card shows:

- **Overall score** — a 0–100 recruiter-attraction score.
- **Section scores** — per-section scores and feedback for headline, summary, experience, and so on.
- **Insights** — prioritized recommendations such as keyword gaps, content issues, and profile structure.
- **Action plan** — concrete steps to improve the profile.
- **Generated headline options** and **summary rewrite suggestions** — ready-to-use copy alternatives.

### Programmatic example

You can also call the analysis endpoint directly:

```bash
# Analyze from a LinkedIn URL
curl -s -X POST http://localhost:8000/api/profile/analyze-linkedin \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"profile_url": "https://www.linkedin.com/in/janedoe"}' | jq .

# Search for profiles
curl -s -X POST http://localhost:8000/api/profile/search-linkedin \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"keywords": "senior python engineer", "limit": 5}' | jq .
```

## Working with Results

### Generated Resumes

Resumes are saved to `data/results/resumes/`:

```
data/results/resumes/
├── {job_id}.pdf
└── {job_id}.docx
```

### Application Tracking

Applications are tracked in `data/results/applications/`:

```bash
# View application status
cat data/results/applications/{app_id}.json
```

### Pipeline Results

Each run saves results to `data/results/pipeline_run_*.json`:

```bash
# View latest run
ls -lt data/results/pipeline_run_*.json | head -1
cat data/results/pipeline_run_TIMESTAMP.json
```

## Offline Evaluation

The `eval` command scores one part of the system on a labeled dataset. Each run writes a JSON report and, when MLflow is available, one MLflow run. The run records the git commit, whether tracked files had changes, and the SHA-256 of the dataset, so each number can be traced to the code and data that produced it.

```mermaid
flowchart LR
    D[Labeled dataset<br/>tests/fixtures/eval/suite] --> S[Suite runner]
    S --> M[Metrics and run metadata]
    M --> R[JSON report<br/>data/eval/suite]
    M --> F{MLflow reachable?}
    F -->|Yes| L[MLflow run]
    F -->|No| W[Warning; report kept]
```

Suites available now: `grounding` (the deterministic cover-letter grounding validator), `scam`, `emscad`, and `dedupe` (deterministic; `python main.py eval --help` shows an example for each), `ranking` (job ranking, see "Ranking Suite" below), and `structured` and `writer` (LLM output; they need Ollama, see "Structured-Output Suite" and "Writer Model Comparison" below). The default dataset of `grounding` is the labeled main set in `tests/fixtures/eval/grounding`. The holdout set in `tests/fixtures/eval/grounding_holdout` is not for routine runs: it ran one time, and its README explains why.

Run the grounding suite on the main set (from `apps/backend-py`):

```bash
python main.py eval grounding
```

Run a suite on another dataset folder (from `apps/backend-py`):

```bash
python main.py eval grounding --dataset path/to/dataset
```

Write the JSON report only, without an MLflow run:

```bash
python main.py eval grounding --dataset path/to/dataset --no-mlflow
```

MLflow store: when `MLFLOW_TRACKING_URI` is set, runs go to that server (for example `http://localhost:5000`). When it is not set, runs go to a local SQLite file, `apps/backend-py/data/mlflow.db`, with artifacts in `apps/backend-py/data/mlartifacts`. Open the local store in the MLflow UI:

```bash
mlflow ui --backend-store-uri sqlite:///data/mlflow.db
```

### CI Gate for the Grounding Suite

CI fails when a change makes the grounding checks worse on the main set. The suite is deterministic, so the gate pins counts, not ratios: for each label, the false positives and the false negatives must stay at or below the pins in `tests/fixtures/eval/grounding/thresholds.json`. The sentence-level counts of `ungrounded_claims` are pinned in the same way. The file also pins the SHA-256 of the main set, so a changed dataset fails before any count is compared.

```mermaid
flowchart LR
    T[thresholds.json] --> S{Dataset SHA-256 equal?}
    S -->|No| F1[Fail: pin a new baseline]
    S -->|Yes| R[Run the suite on the main set]
    R --> C{Each count at or below its pin?}
    C -->|No| F2[Fail: worse counts and their cases]
    C -->|Yes| P[Pass; counts below a pin are listed]
```

The CI backend job runs the gate as part of `pytest tests/`. Run only the gate (from `apps/backend-py`):

```bash
python -m pytest tests/unit/test_grounding_thresholds.py -q
```

Change a pin only in the same commit as the change that moves it:

1. Run `python main.py eval grounding` and note the MLflow run.
2. Edit the count in `thresholds.json`. When the main set changed, also set the new `dataset_sha256`.
3. Add an entry to `changes` with the date, the reason, and the MLflow run. A pin that goes up accepts a worse count, so its reason must say why.

### Structured-Output Suite

Each LLM task that answers in JSON has an output model in `src/llm/structured.py`. The call site sends the model's JSON schema to Ollama (`format`), and the router sets the context size of the task (`num_ctx`: 8,192 tokens for JD extraction and resume parsing, 4,096 for the other tasks). The call site then checks the whole answer with `parse_structured`: no regex, and no cut from the first `{` to the last `}`. When the answer does not match, the call site logs the reason (`not_json`, `not_object`, or `schema`) and uses its fallback.

```mermaid
flowchart LR
    C[Call site] -->|messages, task,<br/>JSON schema| R[LLM router]
    R -->|format and num_ctx| O[Ollama]
    O --> P{parse_structured}
    P -->|Matches the model| U[Use the answer]
    P -->|not_json, not_object,<br/>or schema| F[Log the reason;<br/>use the fallback]
```

The `structured` suite measures this on a fixed set of 43 synthetic cases for the 9 call sites in `OUTPUT_MODELS`: selection, resume writing, resume validation, resume analysis, cover-letter review, cover-letter validation, resume parsing, JD extraction, and job classification. The suite runs the real component of each site 3 times for each case, with the response cache off, and sorts each answer:

- `strict`: the whole answer is one JSON object that matches the output model.
- `rescued`: only the text from the first `{` to the last `}` matches (what the old regex took).
- `failed`: neither.

The suite also records the answers in which the old parsing found no JSON object, the prompts that filled the context, the peak GPU memory, the calls that did not reach Ollama, and the model of each task. It loads one model at a time and unloads each model after its cases. It needs Ollama, so it runs locally, not in CI; its unit tests use a fake router and run in CI.

Before you run it, make sure that no other model is loaded in Ollama and that no pipeline is running (the GPU limit is one model of 7B or smaller at a time). Run the suite (from `apps/backend-py`):

```bash
python main.py eval structured
```

Results of Step 3.7 on the same set (dataset SHA-256 `2fce5d52...`):

| Run | MLflow run | Strict | Rescued | Failed | Peak VRAM |
|-----|------------|--------|---------|--------|-----------|
| Before (regex parsing, no schema) | `ade9802558bf497ea05c2eceeaf40661` | 0.845 | 0.132 | 0.023 | 6,846 MiB |
| After (schema and strict parsing) | `3882e8625b774a89bd32be9d891191e1` | 1.000 | 0 | 0 | 6,444 MiB |

Limits: the inputs of the set are short (the longest prompt is about 1,330 tokens), so the set measures the answer format, not long inputs. The suite reads the context length from Ollama one time for each model, so its report cannot show the 8,192 tokens of JD extraction and resume parsing; the router's unit tests check that value.

To add a JSON task: add its output model to `src/llm/structured.py`, send `Model.model_json_schema()` as `response_schema`, and parse with `parse_structured`. When the suite must measure the task, also add it to `OUTPUT_MODELS`, to `SITE_TASK_TYPES` and `run_case` in `src/evaluation/suites/structured.py`, and to `tests/fixtures/eval/structured/cases.jsonl`. A changed set has a new SHA-256, so its runs do not compare with the runs above.

### Writer Model Comparison

The `writer` suite measures one local cover-letter writer model on the grounding set. For each of the 65 profile-job pairs, the production writer (`CoverLetterWriter.write`, temperature 0.8) writes 3 letters with a fixed selection, and the deterministic validator checks each letter. The labels of the grounding cases belong to their fixed letters, so the suite uses only the jobs and the profiles. Each run is one model and one MLflow run. The report gives `unfilled_placeholder_rate`, the share of first drafts with a token such as `[Company]`.

```mermaid
flowchart LR
    G[Grounding set:<br/>65 profile-job pairs] --> W[One model writes<br/>3 letters for each pair]
    W --> V[Validator checks<br/>each letter]
    V --> R[Report and MLflow run]
    R --> C[compare_writer_reports.py:<br/>pair by pair against the baseline]
    C --> D{Interval below 0 and<br/>no more fabricated technology?}
    D -->|Yes| S[switch]
    D -->|No| K[keep the baseline]
```

The main metric is `ungrounded_claims_rate`, the share of the model's letters that the validator flags for unsupported claims. On real generated letters, this check has a precision of 0.875 and a recall of 0.778 at the letter level (Step 3.2). The report also gives the shares for `fabricated_technology`, `fabricated_experience`, and `scope_inflation`, the share of valid letters, the mean score, the median word count, the latency, and the peak VRAM. A letter from the writer's template fallback or from another model is counted, not scored.

The run stays local:

- Only the models in `WRITER_MODELS` (`src/evaluation/suites/writer.py`) can run: `qwen2.5:7b`, `qwen3.5:4b`, `qwen2.5:3b`, and `gemma3:4b`. These are the models of 7B or smaller that are approved for this host.
- The run stops before any call when the cover-letter writing route in Settings does not use Ollama with the requested model. It also turns off the route's fallback provider and the response cache for the run.
- The model is unloaded after the run, also when the run stops with an error.

Before you run it, make sure that no other model is loaded in Ollama and that no pipeline is running. Run one model (from `apps/backend-py`):

```bash
python main.py eval writer --model qwen2.5:7b
```

Change the number of letters for each pair (the default is 3):

```bash
python main.py eval writer --model qwen2.5:7b --samples 1
```

Compare a model with the baseline `qwen2.5:7b`. Give the two report files that the runs printed, the baseline first:

```bash
python scripts/compare_writer_reports.py data/eval/writer/BASELINE.json data/eval/writer/OTHER.json
```

The script compares the two models pair by pair: for each pair, the difference in the share of flagged letters, and a 95% bootstrap interval of the mean difference (2,000 resamples, seed 0). It prints `switch` only when the whole interval is below 0 and the other model's `fabricated_technology` rate is not higher.

On the grounding set, the validator flags nearly every letter, so that share is at its ceiling. Use the secondary analysis instead (the baseline report first):

```bash
python scripts/compare_writer_reports.py data/eval/writer/BASELINE.json data/eval/writer/OTHER.json --secondary
```

It compares the mean count of flagged ungrounded sentences in a letter (S1) and the share of letters with `scope_inflation` (S2), pair by pair with the same bootstrap. It prints `switch` only when the S1 interval is below 0, the S2 interval is not above 0, and the `fabricated_technology` rate is not higher. Also compare the word counts and the structure checks in the reports: a model with short letters has fewer sentences to flag. The results and the decision for the default writer are in `docs/decision-log.md`.

Limits: the validator does not find analogical claims (work credited to duties that only the job names), which is the most common error in real letters. The suite measures the first draft only, without the review pass.

### Ranking Suite

The `ranking` suite measures how well each method ranks jobs for a profile. The set in `tests/fixtures/eval/ranking` has 2 synthetic profiles, 70 constructed jobs, and 140 labels: `2` (apply), `1` (maybe), and `0` (not relevant). Each method ranks all 70 jobs for each profile. The suite reports NDCG@10 (the label is the gain) and recall@10 (the share of the jobs labeled `2` that are in the top 10), for each profile and as the mean.

```mermaid
flowchart LR
    S[Ranking set:<br/>2 profiles, 70 jobs,<br/>140 labels] --> H[heuristic]
    S --> B[bm25]
    S --> D[dense]
    H --> F[hybrid: RRF of dense and<br/>BM25, then 0.4 heuristic<br/>+ 0.6 fused score]
    B --> F
    D --> F
    H --> M[NDCG@10 and recall@10]
    B --> M
    D --> M
    F --> M
    M --> G{heuristic and BM25<br/>at or above their pins?}
    G -->|No| X[CI fails]
    G -->|Yes| P[CI passes]
```

| Method | What it ranks by | Where it runs |
|--------|------------------|---------------|
| `heuristic` | The score of `JobMatcher`, with the profile's matcher mode | CI and local |
| `bm25` | BM25 over the job chunks; a job has the score of its best chunk | CI and local |
| `dense` | The similarity between the profile chunks and the job chunks | Local; needs `nomic-embed-text` |
| `hybrid` | `RAGRanker.re_rank`, as the pipeline runs it | Local; needs `nomic-embed-text` |

Run the heuristic and BM25 methods (from `apps/backend-py`; this needs no model):

```bash
python main.py eval ranking
```

Run all four methods (WSL, from `apps/backend-py`; the embedding model loads on the GPU):

```bash
python main.py eval ranking --methods heuristic,bm25,dense,hybrid
```

Results on 2026-11-04, after the R4 and R5 fixes (git `0794d5c`, dataset SHA-256 `6f5dbeaa...50c1`, MLflow run `d0cc16f055ba4dd1a9fa5982cde70743`, peak VRAM 2,652 MiB):

| Method | NDCG@10 mean | Recall@10 mean | `fresh_ml` NDCG@10 | `mid_backend` NDCG@10 |
|--------|------|------|------|------|
| bm25 | 0.915 | 0.784 | 0.864 | 0.967 |
| hybrid | 0.851 | 0.739 | 0.766 | 0.935 |
| heuristic | 0.818 | 0.568 | 0.767 | 0.869 |
| dense | 0.806 | 0.614 | 0.681 | 0.932 |

Hybrid is the method that the pipeline uses. BM25 alone is the best method on this set. Before the fixes, hybrid had NDCG@10 0.707; `docs/decision-log.md` has the causes and the reason that the pipeline keeps hybrid.

Limits:

- The set has 2 profiles and 70 clean constructed jobs. Lexical matching can be easier on clean text than on real postings, so these numbers compare the methods on this set only.
- No weight or constant is tuned on this set.
- The suite ranks all 70 jobs. The pipeline ranks only the jobs that pass the heuristic gate (60), so its group of candidates is smaller.
- The hybrid score comes from ranks. The best job of a weak group gets a fused score of 1.0.
- The cross-encoder is off by default, and the suite does not measure it.

CI fails when a change makes the heuristic or BM25 ranking worse. The two methods are deterministic, so the gate pins NDCG@10 and recall@10 for each profile with no margin: each metric must stay at or above its pin in `tests/fixtures/eval/ranking/thresholds.json`. The file also pins the SHA-256 of the set, so a changed set fails before any metric is compared. Dense and hybrid need the embedding model, so they are not in this gate; unit tests with fixed scores cover the hybrid logic (`tests/unit/test_rag_hybrid.py`).

The CI backend job runs the gate as part of `pytest tests/`. Run only the gate (from `apps/backend-py`):

```bash
python -m pytest tests/unit/test_ranking_thresholds.py -q
```

Change a pin only in the same commit as the change that moves it:

1. Run all four methods and note the MLflow run.
2. Edit the metric in `thresholds.json`. When the set changed, also set the new `dataset_sha256`.
3. Add an entry to `changes` with the date, the reason, and the MLflow run. A pin that goes down accepts a worse ranking, so its reason must say why.

## Multi-Agent API

The multi-agent system exposes career-coaching endpoints under `/api/agents/*`. These are read/write REST endpoints protected by the standard `X-API-Key` header (omitted below for brevity; required when `API_KEY` is set on the backend).

### Check Agent System Status

In the app, open **Metrics** and scroll to **Agent system**. The card shows coordinator and message bus health, the task totals, and one row for each agent (state, tasks, success rate, average time, load). It refreshes every 15 seconds. The card is read-only. To shut down the agent system, use the API (see Other Endpoints).

```mermaid
flowchart LR
  Card["Metrics: Agent system card"] -->|every 15 s| Status["GET /api/agents/status"]
  Card -->|every 15 s| Perf["GET /api/agents/performance"]
  Status --> Coord["Agent coordinator"]
  Perf --> Coord
```

To check from a terminal:

```bash
# Verify the agent system is initialized and ready
curl -s http://localhost:8000/api/agents/status | jq .
```

A healthy response returns `coordinator_running: true`, `communication_healthy: true`, and one registered agent (`career_coach`, state `ready`). If the system failed to initialize at startup, this endpoint returns HTTP 503.

### Trigger Career Analysis

```bash
# Analyze a user profile against optional target jobs
curl -s -X POST http://localhost:8000/api/agents/career-analysis \
  -H "Content-Type: application/json" \
  -d '{"profile": {"name": "Jane Doe", "skills": ["python", "fastapi"]}, "target_jobs": []}' | jq .
```

### Analyze Skill Gaps

```bash
# Compare a profile against one or more target jobs
curl -s -X POST http://localhost:8000/api/agents/gap-analysis \
  -H "Content-Type: application/json" \
  -d '{"profile": {"skills": ["python"]}, "target_jobs": [{"title": "Senior Backend Engineer"}]}' | jq .
```

Task endpoints (`career-analysis`, `gap-analysis`, `upskilling-roadmap`, `career-goals`) are rate-limited and return a `task_id` for tracking:

```json
{"success": true, "data": {"task_id": "<uuid>", "agent": "career_coach", "task_type": "gap_analysis", "status": "submitted"}}
```

### Other Endpoints

```bash
# Per-agent performance metrics
curl -s http://localhost:8000/api/agents/performance | jq .

# Agent-system health
curl -s http://localhost:8000/api/agents/health | jq .

# Career recommendations
curl -s "http://localhost:8000/api/agents/recommendations?limit=5" | jq .

# Gracefully shut the agent system down
curl -s -X POST http://localhost:8000/api/agents/shutdown | jq .
```

See [Architecture - Multi-Agent Layer](architecture.md#multi-agent-layer) for the component design and request flow.

## When a source fails

A morning discover run searches several job sources. One source can fail for every keyword while others work. The app records each source in run status, on the Pipeline page, in the Telegram digest, and in a quick check command.

```mermaid
flowchart TD
    R[Discover run] --> S[Scrape stage: per-source searches]
    S --> H[Run status: source_health]
    H --> P[Pipeline Live Monitor: Sources table]
    H --> D[Telegram digest: Sources with errors line]
    C[make sources-check] --> S
```

**Pipeline page.** Open **Live Monitor** for the active or last run. The **Sources** table lists each source with searches, failed, skipped, listings, and the first error (short text, no secrets).

**Telegram digest.** When any source has a failed or skipped search, the digest adds one line after the date header, for example: `Sources with errors: MyCareersFuture (2 of 6), JSearch (1 of 6)`. The line is also sent on a day with no new jobs.

**Early stop.** MyCareersFuture, JSearch, and LinkedIn run their searches one at a time, side by side. JSearch stops for the run after its first HTTP 403 or 429. LinkedIn searches have 15 seconds between them. When LinkedIn refuses a search (HTTP 429 or 999, or a sign-in page), the app waits 60 seconds and tries that search once more. LinkedIn stops for the run if it refuses the search again, or at the next refusal after 3 waits. MyCareersFuture stops after 2 failed searches in a row, because each failed search can take about 100 seconds of time-outs and retries. The other searches of that source show as skipped. This keeps a run well inside the 15-minute limit of the morning webhook call.

**LinkedIn descriptions.** A LinkedIn search result has no job description, and a job without one scores low. LinkedIn refuses many requests, so a pipeline run does not open the page of each job. The scoring stage opens the pages of the 15 best LinkedIn jobs (by title), and then scores those jobs again. When LinkedIn refuses a page, the app waits 60 seconds and tries that page once more. At the next refusal it stops. The run result shows the counts in `stage_results.score_and_rank.descriptions`.

```mermaid
flowchart LR
    A[Search cards: title only] --> B[First score]
    B --> C[Open the pages of the 15 best LinkedIn jobs]
    C --> D[Scam check and second score]
    D --> E[Final ranking]
```

**Quick check.** From the project root:

```bash
make sources-check
```

The command runs one small search per registered source and prints one line each (OK or a short error). The JSearch line uses one call on your RapidAPI plan.

**Default sources.** A run with no sources selected uses the default set: JSearch, MyCareersFuture, Careers@Gov, and company sites. LinkedIn and JobStreet are listed on the Jobs and Pipeline pages but are not selected by default. LinkedIn refuses most searches, and its rules do not allow automated access without permission. JSearch also finds jobs that are posted on LinkedIn. Set `CAREERSATGOV_ENABLED=false` in `apps/backend-py/.env` to turn off the delayed Careers@Gov feed.

**LinkedIn on WSL.** If Chromium does not start and the error mentions `libasound`, install Playwright system packages through the backend virtual environment:

```bash
cd apps/backend-py && sudo .venv/bin/python -m playwright install-deps chromium
cd apps/backend-py && .venv/bin/python -m playwright install chromium
```

**JSearch limits.** If the first JSearch call returns HTTP 403 or 429, the run stops further JSearch searches for that run. Check your RapidAPI subscription and quota in the RapidAPI dashboard.

## Mark a digest job as applied

The morning digest can show **Applied** buttons in Telegram. One tap records that you applied on any site. Before the next digest run, the morning script sends that application to Job Raider as **applied elsewhere**.

```mermaid
sequenceDiagram
    participant M as morning.sh
    participant B as Job Raider API
    participant N as n8n digest
    participant T as Telegram
    participant L as Tap listener
    M->>B: sync unsent taps
    M->>N: digest webhook
    N->>T: send digest text
    M->>T: edit message to add buttons
    L->>T: getUpdates (callback only)
    M->>B: sync on the next morning
```

### Save the bot token

Run this once. The terminal does not echo the token.

```bash
make taps-token
```

### Start the tap listener

Run on the laptop only. The desktop skips the listener so two computers do not share one bot.

```bash
make taps-up
```

After you update the project, run `make taps-up` again. That restarts the listener with the new code. The morning script starts the listener only when it is not active, so a morning run alone does not load an update.

Check status:

```bash
make taps-status
```

Stop the listener:

```bash
make taps-down
```

`make taps-down` stops the listener until the next morning run, because `morning.sh` starts it again. To stop it until you start it yourself, delete the token file, then stop the listener.

Delete the token file:

```bash
rm "${XDG_CONFIG_HOME:-$HOME/.config}/job-raider/telegram-bot-token"
```

Stop the listener:

```bash
make taps-down
```

The listener uses long polling. Keep it running while you read digests on your phone. After a tap, the button becomes **Undo**. After the next morning sync, the button becomes **Sent**. Telegram keeps a tap for 24 hours. If the laptop is off for longer, the tap is lost and the button stays **Applied**.

### Morning script behaviour

`automation/wake/morning.sh` calls **sync** after the backend is healthy and **attach** after a successful digest webhook. It writes the day marker before **attach**. Errors in either step are logged only. The digest still runs once per day. If the token file exists and the listener is not active, the morning script starts the listener.

Do not call `setWebhook` on the bot. A webhook blocks `getUpdates`.

## Morning digest with n8n

n8n runs in WSL as a user service. The morning digest does not use an n8n timer. A script on Windows calls a secured webhook once per working day. The workflow then starts a discover run and sends the best new jobs to Telegram. You still read each job and apply yourself. The workflow cannot submit an application.

```mermaid
flowchart LR
    W[Windows wake or catch-up task] --> M[morning.sh]
    M --> H[POST digest webhook]
    H --> B{Backend health}
    B -- down --> M1[Telegram: start make app]
    B -- up --> P[Read saved targets]
    P --> R[Start discover, dry run]
    R --> Wt[Wait and read run status]
    Wt --> D[Drop applied and already sent jobs]
    D --> C[Find company site links]
    C --> T[Telegram: up to 15 jobs]
```

The n8n service stops when WSL stops. The script starts the backend and n8n when they are not healthy, then calls the webhook.

### Create the Telegram bot

1. Open Telegram and talk to BotFather.
2. Create a bot. Copy the bot token into n8n only. Do not put the token in a file in this repository.
3. Send any message to your new bot.
4. Read the chat id from Telegram. You will paste that id into the workflow Settings node as `telegram_chat_id`.

### Install and start n8n

The laptop must be on. Start the app first, then n8n. Install n8n once.

Install n8n:

```bash
make n8n-install
```

Start the app:

```bash
make app
```

Start n8n:

```bash
make n8n-up
```

Open the n8n page:

```text
http://127.0.0.1:5678
```

Create the owner account on that page. n8n stores that account in its own data folder on this machine.

### Add the two credentials

In n8n, create these credentials. The names must match the workflow.

- Header Auth, name `Job Raider API key`. The header name is `X-API-Key`. The value is the `API_KEY` that `make app` uses. Copy it from your own env file. This guide does not print it.
- Header Auth, name `Job Raider digest webhook`. The header name is `X-Digest-Key`. Create the value with `make digest-key` in WSL. The command prints the line once when it creates the file. It does not print the key again.
- Telegram API, name `Job Raider Telegram`. Paste the bot token from BotFather.

### Import the workflow

In n8n, import this file:

```text
automation/n8n/morning-digest.json
```

Then do these steps:

1. Open the Settings node. Set `telegram_chat_id` to your chat id. Leave `sources` empty to use the backend default. `min_score` is 50, `max_jobs` is 20, and `top_n` is 10.
2. Create a data table named `job_raider_sent_jobs` with two text columns, `job_id` and `sent_on`. The workflow records each job it sends so the next morning skips it. For each job, it adds one row with the job id and one row with the source, company, and title (`seen|source|company|title`). A job that comes back from another source with the same company and title is skipped. A job from the same source with a new id is a repost or a second opening. It is skipped when a job with the same company and title was sent in the last 30 days.
3. Open the Digest webhook node. The path is `job-raider-digest` and the method is POST. The node uses the `Job Raider digest webhook` credential.
4. Save the workflow and activate it.

When a job ad states the years of experience, the digest shows them on a line below the company, for example "Asks for 1-5 years". "Less than 2 years" in the ad gives "Asks for 0-2 years". Years that the ad only prefers are not shown. A job that is already closed is not in the digest. "Graduates welcome" shows when the ad says that fresh graduates can apply. When the ad text gives no years but the MyCareersFuture form does, the line is "5+ years in the job board form, not in the ad"; this value does not change the score. "Years not stated in the ad" shows when the ad gives neither, and "Years not known (ad text not loaded)" shows when the source gave no ad text.

**Jobs that invite fresh graduates.** The digest adds up to 5 jobs that invite fresh graduates to apply, in their own section at the top. A job is in this section when its title names graduates, or when its title or text says that fresh graduates can apply or that no experience is necessary. These jobs are added to the usual `top_n` jobs, so they do not remove a job from that list.

**AI jobs first.** In both sections, jobs with an AI title come first (for example "AI Engineer" or "Machine Learning Engineer"). The score sets the order of the AI jobs, and then of the other jobs. Only the title counts. The score of a job does not change.

To find these jobs, a fresh graduate run also searches the jobs that MyCareersFuture marks "Fresh/entry level". It reads a maximum of 40 of these jobs for each keyword. If this extra search fails, the run keeps the usual jobs and does not try the extra search again.

```mermaid
flowchart LR
    A[Usual search] --> C[Filter and score]
    B[Entry-level search on MyCareersFuture] --> C
    C --> D[Remove jobs that were sent before]
    D --> E{Invites fresh graduates?}
    E -->|Yes, first 5| F[Fresh graduates invited: AI jobs first]
    E -->|No, or after the first 5| G[Other top matches: 10 jobs, AI jobs first]
    F --> H[Telegram digest]
    G --> H
```

**Company site links.** Before the digest is sent, the app looks for each job on the employer's own site. When it finds a page, the job gets one more link:

- "Apply on company site": the page is the job page, and the page or its address says Singapore.
- "Careers page": the page is on a Singapore address (`.sg`), but the app did not confirm that it is the page of this job. Search for the job there.

Many jobs have no such link, because the app shows a link only when it is sure of the company. A job from Company site or Careers@Gov has no such link, because "View job" already opens the official site. A job from a recruitment agency has no such link either, because the site of the agency is not the site of the employer. One digest uses at most 20 web searches and 90 seconds. If the search fails or is too slow, the digest is sent without these links. The setting for "Find company site" also controls this search.

```mermaid
flowchart LR
    A[Digest text] --> B[Search the company site of each job]
    B --> C{Page verified?}
    C -->|Yes| D[Add the link to the job]
    C -->|No, or an error| E[Keep the job as it is]
    D --> F[Telegram digest]
    E --> F
```

The backend must answer on port 8000 when the digest runs. The script in the next section starts it when it is not already running. If `make app` moved the backend off port 8000, change `backend_url` in the Settings node.

### Stop n8n and read the log

Stop n8n:

```bash
make n8n-down
```

Read the service log:

```bash
journalctl --user -u job-raider-n8n
```

### Use the app on two computers

Only one computer sends the morning digest. Each computer keeps its own list of sent jobs, so two computers would send two digests. `setup.sh` asks one time if the computer is the laptop or the desktop.

| Computer | App | Morning digest |
| --- | --- | --- |
| Laptop | Yes | Yes, after you set up n8n and import the Windows tasks |
| Desktop | Yes | No. `make wake-task` and `morning.sh` stop with a message |

```mermaid
flowchart TD
    S[setup.sh] --> Q{Which computer?}
    Q -- laptop --> L[Save laptop]
    Q -- desktop --> D[Save desktop]
    L --> A[morning.sh can send the digest]
    D --> N[morning.sh sends nothing]
```

Show the saved choice:

```bash
make device
```

Set this computer as the desktop:

```bash
make device DEVICE=desktop
```

Set this computer as the laptop:

```bash
make device DEVICE=laptop
```

Choose the computer without a question during setup:

```bash
./setup.sh --device=desktop
```

The choice has these limits:

- A computer with no saved choice works as the laptop. An earlier installation continues to send the digest.
- The choice stays on the computer and is not in Git. If you set the two computers as laptops and import the tasks on both, you get two digests.
- The choice does not stop a digest that you start by hand in n8n.
- The profile, the settings, the found jobs, the letters, and the application records are not shared between the computers.

### Run the digest from Windows

Two Windows tasks call the same script `automation/wake/morning.sh`. You import the tasks yourself. This repository does not create the tasks and does not change Windows power settings.

| Task | Time | Role |
| --- | --- | --- |
| Job Raider morning digest | 09:50 Mon to Fri | Wakes the laptop when it is plugged in |
| Job Raider digest catch-up | 10:00 Mon to Fri and at sign-in | Runs the digest when the laptop was off or asleep at 10:00, or on battery at 09:50 |

The script runs at most one digest per calendar day. It writes a marker file after a successful webhook answer, but only when the backend was running. It skips Saturday and Sunday, skips when the marker exists, and skips after the cut-off time (default 18:00). Before 10:00 it waits until 10:00, then checks the marker again.

A busy laptop can start the backend slowly. The script waits up to 45 minutes for the backend (`DIGEST_BACKEND_TRIES=9` tries of `DIGEST_BACKEND_WAIT_SEC=300` seconds) and starts it again if it stopped. If the backend still does not answer, the script calls n8n, and n8n sends the message "the backend is not running". The script then writes no marker, so the next run on that day, for example at sign-in, tries again.

Change the digest time or cut-off without editing the task files by setting environment variables for the WSL command (defaults are `DIGEST_AT=10:00` and `DIGEST_CUTOFF=18:00`). The task XML does not set these variables yet; add them in Task Scheduler if you need different values.

Create the webhook key file when it is missing:

```bash
make digest-key
```

Write the task XML files:

```bash
make wake-task
```

The command prints two import lines. Run each line in Windows. Each line has this shape:

```text
schtasks /Create /TN "Job Raider morning digest" /XML "<path to the wake XML>"
schtasks /Create /TN "Job Raider digest catch-up" /XML "<path to the catch-up XML>"
```

```mermaid
flowchart TD
    A[Wake task 09:50, plugged in only] --> M[morning.sh]
    B[Catch-up 10:00 or sign-in, any power] --> M
    M --> L{Lock free and weekday before cut-off?}
    L -- no --> X[Exit]
    L -- yes --> T{Before DIGEST_AT?}
    T -- yes --> W[Wait until DIGEST_AT]
    T -- no --> U[Start backend and n8n if needed]
    W --> U
    U --> H{Backend answers in 45 minutes?}
    H -- yes --> P[POST n8n digest webhook]
    H -- no --> Q[POST n8n digest webhook: n8n sends the not running message]
    Q --> V[Write no marker, a later run tries again]
    V --> S
    P -- 2xx --> K[Write sent marker]
    P -- error --> R[Log code, no marker]
    K --> S[Stop backend if this script started it]
    R --> S
```

The wake task runs only when the laptop is plugged in. This stops the laptop from waking on battery, for example in a bag, where it can get too hot. Two settings do this:

- The wake task does not start on battery. `make wake-task` writes this setting into the wake XML file.
- Windows allows wake timers only when plugged in. Open Control Panel, then Power Options, then "Change plan settings", then "Change advanced power settings". Under Sleep, "Allow wake timers", set "On battery" to Disable and "Plugged in" to Enable.

```mermaid
flowchart LR
    T[09:50 wake timer] --> P{Plugged in?}
    P -- no --> N[Laptop stays asleep; catch-up can run later]
    P -- yes --> W[Laptop wakes, morning.sh runs]
```

The wake task can wake the laptop from sleep only. It does not start a laptop that is shut down or in hibernate. The catch-up task runs when you sign in, or at 10:00 with `StartWhenAvailable`, so a late start still gets one digest before 18:00.

Read the log for today:

```text
automation/wake/logs/morning-YYYY-MM-DD.log
```

Remove the tasks:

```text
schtasks /Delete /TN "Job Raider morning digest"
schtasks /Delete /TN "Job Raider digest catch-up"
```

## Docker Usage

### Starting Services with Docker

The recommended way to run Job Raider is via the Docker startup script:

```bash
# Start all services (auto-detects available ports)
bash docker-run.sh
```

This script:
1. Finds available ports starting from 8000 (API), 11434 (Ollama), and 3000 (frontend)
2. Stops any existing containers
3. Builds images if needed
4. Starts all services in detached mode
5. Displays the assigned ports and access URLs

### Version and releases

The product version is the root `VERSION` file (also returned by `GET /api/version`). Annotated tags `vX.Y.Z` are checkpoints; see [Deployment - Version checkpoints](deployment.md#version-checkpoints-semver--git-tags) for the bump/tag/push ritual and [`CHANGELOG.md`](../CHANGELOG.md) for release notes.

### Manual Docker Commands

```bash
# Start all services
docker-compose up -d

# View running containers
docker-compose ps

# View logs
docker-compose logs -f

# View logs for a specific service
docker-compose logs -f backend

# Stop all services
docker-compose down

# Rebuild and restart
docker-compose up -d --build
```

### Accessing the API

Once containers are running, the FastAPI interactive documentation is available at:

```bash
# If port 8000 is available
http://localhost:8000/docs

# If port 8000 is taken, the script assigns the next available port
http://localhost:8001/docs
```

Check assigned ports with:

```bash
docker ps --filter "name=job-raider" --format "table {{.Names}}\t{{.Ports}}"
```

### Accessing the Web Dashboard

The Next.js dashboard runs on port 3000:

```bash
http://localhost:3000
```

**Dashboard Features:**

**Theme Toggle:**
- Light/dark mode toggle button at bottom of sidebar
- System theme detection with manual override
- Theme persists across sessions
- Both themes feature the Odysseus design with sharp borders and red accents

**Navigation Pages:**
- **Dashboard** - System health, API costs, recent pipeline runs
- **Pipeline** - Discover (default: scrape and score) or advanced full pipeline; optional Use profile targets
- **Jobs** - Review latest discover shortlist, or live search; optional Use profile targets; apply is explicit. In job detail, **Find company site** looks for the company's own page. See [Apply on the company site](#apply-on-the-company-site).
- **Applications** - Track saved and applied jobs (Simulate Apply for dry-run paths)
- **Profile** - Manage profile, skills, experience, and Job Targets (keywords, locations, experience, exclude internships). After upload, shows parse time, duration, and model. The skills radar scores categories from CV evidence (proficiency, years, core skills, experience/project mentions), emphasizes top skills within each category, and scales scores to your profile shape so axes are not artificially balanced. Use **Download PDF** to export a structured profile summary (identity, summary, experience, education, skills, certifications). Empty sections are omitted. This is a readable report, not a resume rewrite.
- **Assessment** - DISC work-style assessment and skill-based technical interview practice
- **Resume Analysis** - AI-powered resume parsing and gap analysis
- **LinkedIn Analysis** - Inbound-attraction scoring and recruiter-focused profile recommendations
- **Cover Letter** - Paste a job description, or upload a PDF/DOCX to fill the JD field, then generate/review and export. Upload extracts text only; you must still click Generate. After generate, the result shows model, stage timings (draft / review / rewrite / total), and LLM token consumption (total, with prompt/completion split when available). Two export actions: **Export full analysis** (JSON snapshot for quality control and model compares — job details, fit score/breakdown, letter text, writer settings, timing/tokens, proofread scores, reviewer feedback, timestamp) and **Export cover letter PDF** (letter body only). Fit assess uses standard JobMatcher weights (keyword / skills / experience / location); the breakdown lists only scored categories. Keyword points are overlap between your Job Targets keywords and the JD, not raw JD term density. Proofread scores use severity-weighted grounding: vague wording costs less than fabricated scope or technique mismatches. Fabricated-technology checks ignore honest disclaimers and learn-intent phrasing (for example “rather than Java” or “eager to pick up Java”). The UI shows flagged sentences and the grounding deduction breakdown before you send. If a scanned PDF has no text layer, paste the JD text instead. Optional Settings toggle **Company mission grounding** (default off) may attach a verified web mission brief; ambiguous companies skip without inventing mission text. When mission grounding passes, the result shows numbered **Sources** citations above the letter (winning page first, up to two same-site corroborating pages, max 3). Cross-domain near-misses are not cited. Phase C (always on) scans every pasted JD for submission asks: length-constrained “why this interests you” blocks (any confident lines/sentences/words range near interest/mission cues—not only “3–4 lines”) and explicit include-link asks. When a length ask is detected, Generate **replaces** the full letter with that short answer. Inclusion asks inject profile URLs when present. A banner shows detections while you edit the JD; review output before a live application.
- **Career Coach** - Agent-backed career guidance (requires an active profile)
- **Metrics** - Cost tracking, outcome statistics, cover-letter model comparison, and agent system status
- **Logs** - Recent API log records with level, component, and text filters (secrets removed)
- **Settings** - Ollama host, small/large model selection from installed tags, API keys, generation params, cost limits (company-mission grounding for cover letters, default off; **Company site search**, default on); optional **color scheme** swatch grid (Raid through Stained glass), **Cinematic atmosphere** (local, off by default), and **Date & time** format/timezone prefs (system, profile location, or manual IANA; applies app-wide via ``formatDate`` / ``formatDatetime``)

**DISC Work Style Assessment:**
- Employer-style Most/Least forced-choice practice (not a full personality inventory)
- 24 questions across 4 categories (Leadership, Communication, Work Style, Problem Solving)
- Relative D/I/S/C profile for this attempt, plus heuristic job-type match suggestions
- Practice for real DISC-style workplace screens

**Jobs Search Features:**
- Default feed: latest Pipeline discover shortlist (`GET /api/pipeline/shortlist/latest`)
- Location filtering with post-processing to ensure accuracy
- Source selection (LinkedIn, JSearch for 50+ boards)
- Experience level filtering
- Remote-only toggle
- Opt-in **Use profile targets** (default off) to prefill from Profile Job Targets
- Real-time job classification and trust analysis

#### Job Targets and Suggest from CV

```mermaid
flowchart LR
    P[Parsed profile] --> B[Suggest from CV]
    B --> K[Keywords box]
    K --> S[Save job targets]
    S --> T[Stored targets]
    T --> U[Use profile targets on Pipeline or Jobs]
```

On the **Profile** page, **Job Targets** holds search keywords (job titles), locations, and experience filters. Click **Suggest from CV** to fill **Keywords** with 5 to 8 job titles from your parsed profile. The titles come from a fixed list of common job titles (for example Software Engineer, AI Engineer, Data Engineer, and Data Analyst), so each title is one that job postings use. The app uses your skills, projects, and education to pick from the list. It does not read the CV file again. Edit the list, then click **Save job targets**. Nothing is saved until you click Save.

When the model output is weak, the app may build titles from your skills list. You still edit and save.

**Use profile targets** on the Pipeline or Jobs page copies these keywords into the run form.
- Apply and Save are per-job actions (no auto-apply after discover)

### Apply on the company site

Use job detail to find the same job on the company's own website. The portal link stays on the page. The app does not submit the company form.

```mermaid
flowchart TD
    Open["Open a job on the Jobs page"] --> Find["Click Find company site"]
    Find --> Switch{"Company site search on?"}
    Switch -->|No| Off["Turn the search on in Settings"]
    Switch -->|Yes| Search["Send the company name, the job title, and the word careers to DuckDuckGo"]
    Search -.-> Privacy["No profile data is sent"]
    Search --> Check{"Verified page?"}
    Check -->|Exact posting| Exact["Link: Apply on company site"]
    Check -->|Careers page only| Careers["Link: Company careers page"]
    Check -->|Nothing verified| None["No link. The message lists each skipped host."]
    Exact --> Files["Download the application files"]
    Careers --> Files
    Files --> Submit["You submit the form on the company site"]
    Submit --> Mark["Click Applied on company site"]
    Mark --> Portal["The portal copy shows Applied"]
    Portal --> Skip["A later pipeline run skips that job"]
```

#### The two link levels

Click **Find company site** in job detail. The button shows "Searching company site..." while the search runs. The app then shows one of these results:

| Result | What you see | Meaning |
|---|---|---|
| Verified posting | **Apply on company site** | The page is the job posting. The page names the company. The page title matches the job title. |
| Careers page only | **Company careers page** | The page is the company's careers page. The exact posting was not verified. |
| Nothing verified | No company page was verified. Use the portal link. | The app shows no company link. The message lists each skipped host and the reason. Use the portal link. |

The app shows a link only after it verifies the page. The app does not guess a link. A page that fails the check is not shown.

When nothing is verified, each skipped host is one line. The reason is one of these: portal, not an ATS or company domain, fetch failed, company not named, company not named in the page title, title does not match, or fetch limit. The line has the host name only. It has no page text.

The app keeps the last result for that job. **Find company site** shows the kept result when one exists. Click **Search again** to run the search again. The new result replaces the kept result. Open another job and the previous result leaves the screen. No search runs for the new job until you click **Find company site**.

When the search fails, a message says "Company site search failed. Try again." The button stays **Find company site**.

#### Company site search

Open **Settings**. In the **Cost Limits** card, use the switch **Company site search**. The switch is on by default. Click **Save Settings** after you change the switch.

When the switch is off, **Find company site** does not search. Job detail shows "Company site search is off. Turn it on in Settings."

The search uses the company name from the job. It drops a trailing legal suffix, such as "Pte Ltd". It sends that name, the job title, and the word "careers" to DuckDuckGo. It does not send your profile, your CV, or other personal data.

The app opens a result when the host is a known applicant tracking system, or when a host label is the full company name. It also opens the main host label when that label is the initials of the company words, the first word of the company, or one hiring prefix plus that word. The main label is the part just before the public suffix, for example harbourline in jobs.harbourline.com.sg, not a city subdomain or the suffix itself. The prefixes are lifeat, join, careersat, workat, and jobsat. For those three main labels, the page title must name every word of the company. A host that only contains a company word elsewhere is not opened. A page on an unknown site is not opened. A link is shown only when the opened page names every word of the company name.

#### Application files

Job detail shows **Application files** above the action row.

Download a generated file with one of these controls:

- **Download CV (PDF)**
- **Download CV (DOCX)**
- **Download Cover letter**

When no file exists, the section says "No application files yet". When some files exist, each missing file has its own line. The line names the file and says "not generated yet". A missing cover letter also says "Letters that need review are on the Cover Letter page."

Copy the files onto the company form. The app does not send the form.

#### Applied on company site

**Applied on company site** is next to a verified link. The button is not shown when no page was verified.

Click **Applied on company site** after you submit on the company site. The app records the method "Company site" and the address of the verified page.

The portal copy of the same job then shows **Applied**. A later pipeline run skips that job. The Applications page shows the method "Company site".

When the job already shows **Applied**, job detail does not show **Find company site**.

**Ollama model choice (Settings):**
- Lists models from the configured Ollama host (Compose `ollama:11434` or desktop `host.docker.internal:11434`)
- **Small (fast / high volume):** job scoring, project and keyword selection, validation, quick Q&A, trust checks, cover-letter review
- **Large (quality / writing):** JD extraction, resume parsing/writing/analysis, LinkedIn analysis, classification, cover-letter drafting, assessment generation and evaluation
- Recommended defaults remain `qwen2.5:3b` and `qwen2.5:7b`; any installed model may be saved as your default
- Local cover letters are drafted with `qwen2.5:7b` by default (see the 2026-11-05 entry of `docs/decision-log.md`). A saved Settings route wins over the default. Close other GPU-heavy apps before you write letters: `qwen2.5:7b` needs about 5 GB, and a guard moves the work to the CPU when the GPU is 90% full. Enable **Review & rewrite** on the Cover Letter page for one critique and rewrite pass; it improves structure. Do not use `qwen3.5:9b` or other models above 7B on hosts with GPU IRQL / StoreMI instability; compare writer models one at a time with `main.py eval writer` (see "Writer Model Comparison").

### Company career sites as a job source

The **Company site** source reads jobs directly from company job boards. It is a pipeline source, as LinkedIn and MyCareersFuture are. It is not the same as **Find company site**: that button finds the apply page for a job that you already have. This source adds new jobs.

The source reads public job boards on five services: Greenhouse, Lever, Ashby, SmartRecruiters, and Workable. It does not sign in. It does not submit a form. Many large employers use other systems (for example Workday, Oracle, or their own sites). The source cannot read those boards.

```mermaid
flowchart TD
    Settings["Settings: turn on Company career sites"] --> Targets["Add target companies: names or board links"]
    Targets --> Save["Save Settings"]
    Save --> Link["A board link: stored at once, no search"]
    Save --> Name["A name: waiting for the next run"]
    Run["Pipeline run with Company site selected"] --> Names["Search for waiting names: up to 6 searches"]
    Names --> Keywords["Search with your keywords: the remaining searches"]
    Keywords --> Read["Read known boards: up to 20 boards, 40 requests"]
    Link --> Read
    Read --> Filter["Keep jobs that match a keyword and Singapore"]
    Filter --> Jobs["Jobs page: badge Company site"]
    Names -.->|search blocked| Stop["Stop searching for this run. Names stay waiting."]
    Keywords -.->|search blocked| Stop
    Names --> WebSearch["Web search: Tavily when key is set, else DuckDuckGo"]
    Keywords --> WebSearch
```

#### Tavily web search (optional)

Board discovery, **Find company site**, and company research for cover letters use one web search entry point.

1. Create a free API key at [Tavily](https://app.tavily.com/).
2. In `apps/backend-py/.env`, set `TAVILY_API_KEY=` to that key.
3. Restart the backend so it reads the new value.

When the key is set, searches use Tavily first. When the key is missing, searches use DuckDuckGo only.

When Tavily rejects the key or the monthly quota is used up, the app logs one warning, uses DuckDuckGo for that search and for later searches until you restart the backend. It does not use a second backup service.

The run record lists `provider` (`tavily` or `duckduckgo`) on each company-site discovery search.

#### Turn the source on

1. Open **Settings**.
2. In the **Company career sites** card, turn on the switch **Company career sites**. The switch is off by default.
3. In the **Target companies** card below it, write your company names or board links. That card is read only while the switch is off. Your saved list is kept when the switch is off.
4. Click **Save Settings**.
5. On the **Pipeline** page, open **Sources**. Select **Company site**.

The switch in **Company career sites** controls only this job source. The **Company site search** switch in **Cost Limits** is for the **Find company site** button on jobs you already have. It does not add jobs.

If **Company site** is not in the **Sources** menu after you turn on the switch, the backend `.env` file can override the switch. Make sure that `COMPANY_SITES_ENABLED` is not set to `false`.

#### Target companies

Use the **Target companies** card. Write one company per line in **Target companies**. Each line is a company name or a board link.

When **Company career sites** is off, this card is greyed out and the list cannot be edited. Turn on **Company career sites** to change the list. Saving while the switch is off does not clear your saved lines.

- **Board link.** Use a link on one of these hosts: `boards.greenhouse.io`, `job-boards.greenhouse.io`, `jobs.lever.co`, `jobs.eu.lever.co`, `jobs.ashbyhq.com`, `careers.smartrecruiters.com`, `jobs.smartrecruiters.com`, or `apply.workable.com`. The app stores the board when you save. It does not search the web for a link.
- **Company name.** The app searches for the board at the start of the next pipeline run. Write the full name. A short name of fewer than five letters, such as "NCS", matches only a board with exactly that name, or a board name that starts with it and a separator (for example `ncs-group`).

Do not write the names of the five services (for example "Greenhouse"). The app searches all five services for each name.

Under the list, each line shows its state:

| State | Meaning |
|---|---|
| board found (provider and board name) | The app found a board. Pipeline runs read it. |
| waiting for the next run | The app has not finished the search for this name. |
| no board found | The app searched all five services and found no matching board. |
| not a supported job board link | The link is not on one of the hosts above. |

When a name shows **no board found**, click **Search again** on that row. The app saves this change immediately, and the name goes back to **waiting for the next run**. You do not need to click **Save Settings**. The click does not save other changes that you made on the page.

When you remove a line, the board that the app found stays in the board list. Pipeline runs continue to read it.

#### Search limits

Each pipeline run can do 10 web searches for boards:

- Target names can use up to 6 searches. Each name can use up to 5 searches (one for each service). The search stops at the first service that has a matching board.
- Your pipeline keywords use the remaining searches to find more boards.
- When no names are waiting, the keywords can use all 10 searches.

A long list of names can need several runs. A name that is not complete at the end of a run continues at the next service in the next run.

Each run then reads up to 20 known boards, with up to 40 requests and a delay of one second between requests. The boards of your target companies are read first. Then the run reads boards found by keyword search: boards that were never tried first, then the boards with the oldest try.

A read that fails counts as a try, so a broken board goes to the back of the queue. When a board found by search answers HTTP 404 three times in a row, the app does not read it again. The boards of your target companies are always read. To make the app read such a board again, add its board link to **Target companies**.

```mermaid
flowchart LR
    Queue["Queue: target boards, never tried, oldest try"] --> Try["Read the board"]
    Try -->|success| Back["Back of the queue. 404 count is 0"]
    Try -->|other error| Back
    Try -->|HTTP 404| Count{"404 three times in a row?"}
    Count -->|no| Later["Back of the queue. 404 count goes up"]
    Count -->|"yes, and not a target"| Gone["Not read again"]
```

#### Which jobs the source keeps

The source keeps a job when both of these are true:

- A pipeline keyword is in the job title or description as a whole phrase. For example, the keyword "Backend Development" does not match a job that has only "backend".
- The job location is in Singapore, or the job is remote and your profile allows remote work.

SmartRecruiters boards do not give a job description in their list. For those boards, the source checks the title only.

A company-site job and the same job on a job portal become one job after the deduplicate stage. The portal job stays. The company name, the title, and the location must agree.

The company name of a board is the first of these that the app finds:

```mermaid
flowchart LR
    User["Name that you typed"] --> Stored["Name from the board service, stored"]
    Stored --> Known["Known name in the app, for a board link that is only initials"]
    Known --> Ask["Name from the board service, asked now"]
    Ask --> Slug["Text from the board link"]
```

The known names are in `apps/backend-py/src/scrapers/company_sites/company_name.py`. Add a name there when a board shows only initials and the job portals show the full name.

On the **Jobs** page, a job from this source has the badge **Company site**. In job detail, the apply button is **Apply on company site**. **Find company site** is not shown for these jobs.

#### Blocked searches

Searches use Tavily when `TAVILY_API_KEY` is set, and DuckDuckGo when it is not or when Tavily quota or key errors forced fallback for this backend process.

DuckDuckGo can block automated searches for some hours. Tavily can return a server error or time out. When a search is blocked and there is no DuckDuckGo fallback for that query:

- The run stops all board searches for that run.
- A name that was in progress stays **waiting** at the same service.
- The run continues and reads the boards that are already known.
- The run record shows the error under `discovery` in the scrape stage.

The app does not try to get past the block. Wait some hours, or fix Tavily connectivity, or restart the backend after a Tavily quota fallback if you add a new key. Then run the pipeline again.

**Find company site** and the company research for cover letters use the same search. During a block, they show a search error.

#### Troubleshooting

| What you see | Check |
|---|---|
| **Company site** is not in **Sources** | The switch is on and saved. `COMPANY_SITES_ENABLED` in the backend `.env` is not `false`. |
| The run finds 0 company-site jobs | Open the run record. In the scrape stage, each company-site search lists the boards it read, with a count and an error for each board. A count of 0 with no error means that the board had no job that matched your keywords in Singapore. |
| All names stay **waiting** | The run record shows a `discovery` error. Searches were blocked, or Tavily failed without fallback. Check `provider` on discovery rows. Set or refresh `TAVILY_API_KEY`, or wait and retry DuckDuckGo. |
| A name shows the wrong board | Remove the line and add the full company name or a board link. |

### Logs page

The **Logs** page (sidebar, between Metrics and Settings) shows the recent API log records. The API keeps the last 2000 records at INFO level or higher in memory. The API removes secrets from each record before it keeps it: values of environment variables with KEY, TOKEN, SECRET, PASSWORD, or DSN in the name, and known API key patterns. The buffer clears when the API restarts. Use `docker compose logs` for older records.

```mermaid
flowchart LR
    A[API loggers] --> B[Ring buffer handler]
    B -->|Remove secrets| C[(Last 2000 records)]
    D[Logs page] -->|GET /api/logs<br/>level, component, q| C
    C --> D
```

| Control | Function |
|---|---|
| Level | Show records at this level or higher (INFO, WARNING, ERROR, CRITICAL). |
| Component | Show records from one logger name prefix. |
| Search | Show records that contain the text. |
| Auto-refresh | Read new records every 3 seconds. |
| Copy | Copy the records on screen to the clipboard. |

### Cover letter opening

In the modern style, the app writes the first sentence: "I am applying for the <title> role at <company>." The model writes the rest of the letter. Notes in brackets after the job title are left out. When the title or the company is missing, the app adds no sentence.

The app removes headings and sentences at the start of the model text that only name the job or the employer. A classic letter keeps its own role line.

The proofread also finds a letter that starts with "At <company>". Then the writer rewrites the letter one time. If the rewrite of the opening adds a false claim, the app keeps the first draft.

```mermaid
flowchart LR
    A[Model writes the letter] --> B[Remove headings and repeated role lines]
    B --> C[Add the first sentence of the app]
    C --> K[Remove figures that are not on the CV]
    K --> G[Remove padding]
    G --> D{Proofread}
    D -->|No problem| L
    D -->|False claim or abrupt opening| F[Rewrite one time]
    F --> H{Project shown as job work?}
    H -->|No| L{Too short?}
    H -->|Yes| I[Split the paragraph and keep the first sentence]
    I --> L
    L -->|No| N[Add the greeting and the sign-off]
    L -->|Yes| M[Write one new letter]
    M --> N
    N --> E[Show the letter]
```

### Cover letter greeting and sign-off

The app adds these parts to a modern letter as the last step. The model does not write them.

- The greeting is "Dear <company> Hiring Team,". The app leaves out legal endings such as "Pte. Ltd." and notes in brackets. When the company is not known, the greeting is "Dear Hiring Team,".
- The sign-off is "Yours sincerely," with your name from the profile on the next line.

When the job advertisement gives a contact name, change the greeting to that name before you send the letter. The word count on the proofread card does not include the greeting and the sign-off. A classic letter keeps its own greeting and sign-off. A short answer has none.

### Cover letter length and padding

A modern letter has a target of 120 to 180 words. A classic letter has a target of 200 to 350 words.

The app removes padding from a modern letter. Padding is a sentence, or the last clause of a sentence, that gives no new fact from the CV. Examples are "This experience aligns with your needs" and a fact that the letter gives two times. This step uses no model. It only deletes text, so it cannot add a false claim.

The step does not change these parts:

- The first sentence of the app and the last paragraph.
- A sentence with a link or a new number. The proofread must report a false number.
- A sentence that names a project or an employer for the first time.
- A sentence with facts from the verified company brief.

The step stops when the letter would have fewer than 100 words or fewer than 3 paragraphs. The proofread flags a modern letter that has fewer than 90 or more than 300 words. The limits for a classic letter are 150 and 400 words.

When a modern letter has fewer than 90 words, the app writes one new letter. It uses the new letter only when that letter is long enough and has no serious error.

### Figures in cover letters

A model can invent a result, for example "reduced review time by 30%". The app compares each number in a modern letter with the numbers on the CV. When a number is not on the CV, the app removes the clause or the sentence. It also removes "doubled" and "from weeks to days" when the CV does not say this.

The step has these limits:

- It compares numbers only. It does not see that a CV number is used for the wrong fact.
- It does not check small counts in words, such as "three projects".
- The proofread, and not this step, compares "5 years" with the dates on the CV.
- It does not change a classic letter.

The proofread score does not prove that each claim is true. Read each letter before you send it.

### Model comparison (cover letters)

The **Model comparison** card on the Metrics page runs the safe cover-letter A/B of `qwen2.5:7b` and `qwen3.5:4b` on three fixed job fixtures. The API loads one model at a time, unloads it, and waits 20 seconds before the next model. The API logs each run to MLflow (experiment `cover_letter_model_compare`) and saves the report to `apps/backend-py/data/outputs/cover_letter_model_ab.json`.

```mermaid
flowchart TD
    A[Run compare button] --> B[Confirm GPU warning]
    B --> C{Allow-list and installed?}
    C -->|No| D[Error toast: 400]
    C -->|Another run active| E[Error toast: 409]
    C -->|Yes| F[For each model]
    F --> G[Generate each fixture letter]
    G --> H[Score with validator]
    H --> I[Unload model and cool down]
    I --> F
    F -->|Done| J[Save JSON report]
    J --> K[Log run to MLflow]
    K --> L[Card shows winner and MLflow link]
```

Rules:

- The API accepts only the allow-list models. It refuses `qwen3.5:9b` and larger models.
- Both models must be installed. Pull a missing model on Settings, Local models.
- Only one compare runs at a time.
- Do not run other heavy GPU work during a compare.

The card shows the winner, the mean validator score, the number of valid cases, the mean generation time, and a link to the MLflow run.

**Command-line compare (optional):**

The same compare also runs from the command line. It writes the same report and logs to MLflow.

Dry-run (checks the allow-list and installed tags, no generation):

```bash
python scripts/compare_cover_letter_models.py --dry-run
```

Full compare from `apps/backend-py` with `.venv` active:

```bash
python scripts/compare_cover_letter_models.py --models qwen2.5:7b qwen3.5:4b
```

Compare without MLflow logging:

```bash
python scripts/compare_cover_letter_models.py --no-mlflow
```

Measured A/B (2026-08-25, three fixed JDs): `qwen2.5:7b` mean validator score 83.0 beat `qwen3.5:4b` at 77.67. Keep the recommended large/writer default on `qwen2.5:7b`.

### Pulling Ollama Models

Use **Settings > Local models** in the app. The card lists the installed models, pulls a model with a progress bar, and deletes a model after you confirm. The backend calls the Ollama HTTP API. The app does not use `docker exec` or the Docker socket.

```mermaid
flowchart LR
  Card["Settings: Local models"] --> API["/api/settings/ollama/*"]
  API --> Guards{"Guards"}
  Guards -->|pass| Ollama["Ollama HTTP API"]
  Guards -->|9B or more| Refuse400["Refuse pull"]
  Guards -->|pull running| Refuse409["Refuse second pull"]
  Guards -->|model in use| RefuseDelete["Refuse delete"]
```

- Only one pull runs at a time.
- The backend refuses a model of 9B parameters or more (for example `qwen3.5:9b`, `gemma3:12b`, `mixtral:8x7b`). This host is unstable under large models.
- You cannot delete a model that model routing or RAG embedding uses. These models show **In use**. Change routing first.

To pull from a terminal instead:

```bash
# Pull models into the Ollama container
docker exec job-raider-ollama ollama pull qwen2.5:3b
docker exec job-raider-ollama ollama pull qwen2.5:7b

# List available models
docker exec job-raider-ollama ollama list
```

### GPU Support

GPU acceleration is automatically available when:
1. An NVIDIA GPU is present on the host
2. The NVIDIA Container Toolkit is installed
3. Docker is configured with the NVIDIA runtime

Verify GPU passthrough:

```bash
docker exec job-raider-ollama nvidia-smi
```

### Docker Troubleshooting

#### Port Already Allocated

If you see `Bind for 0.0.0.0:8000 failed: port is already allocated`:

```bash
# Use docker-run.sh which auto-detects available ports
bash docker-run.sh

# Or manually find what's using the port
lsof -i :8000
docker ps --format "table {{.Names}}\t{{.Ports}}"
```

#### GPU Not Detected in Container

If Ollama logs show CPU-only inference:

```bash
# Check host GPU
nvidia-smi

# Check NVIDIA runtime is registered
docker info | grep -A 3 Runtimes

# Restart Docker Desktop (WSL) to pick up toolkit changes
```

## Best Practices

### 1. Start with Dry Run

Always start with dry-run mode:

```bash
cd apps/backend-py
python main.py --resume resume.pdf --keywords "python" --locations "remote" --dry-run
```

### 2. Adjust Score Threshold

Find the right threshold for your goals:

```bash
# Higher quality, fewer matches
--min-score 80

# Balanced (recommended)
--min-score 60

# More matches, lower quality
--min-score 50
```

### 3. Use Specific Keywords

Better keywords = better matches:

```bash
# Too broad
--keywords "software engineer"

# Better
--keywords "python backend engineer"

# Best
--keywords "python django backend engineer fintech"
```

### 4. Check Scam Detection

Review scam filtering in logs:

```bash
# Run with debug logging
python main.py --resume resume.pdf --keywords "python" --log-level DEBUG
```

### 5. Monitor Submissions

Track submission history:

```bash
# Check application status
ls data/results/applications/
```

## Troubleshooting

### Issue: No jobs found

**Solutions:**
- Try broader keywords
- Add more locations
- Check if sources are accessible
- Lower `--min-score`

### Issue: Too many false positives

**Solutions:**
- Increase `--min-score` (try 70-80)
- Use more specific keywords
- Check scam detection logs

### Issue: Submissions failing

**Solutions:**
- Ensure `--dry-run` is disabled
- Check rate limiting settings
- Verify platform credentials
- Review error logs

### Issue: Ollama models not working

**Solutions:**
```bash
# Check Ollama is running
ollama list

# Pull missing models
ollama pull qwen2.5:3b
ollama pull qwen2.5:7b

# Check GPU support
nvidia-smi

# Check models from backend-py
cd apps/backend-py
python scripts/check_ollama_models.py
```

## Advanced Usage

### Custom Configuration

Set the search keywords and locations on the Pipeline page, or save job targets in your profile.

The scoring weights and thresholds are constants of `JobMatcher` in `apps/backend-py/src/scoring/matcher.py`. No configuration file changes them:

| Constant | Use |
|---|---|
| `DEFAULT_WEIGHTS` | Points for each category in standard mode, total 100 |
| `FRESH_GRAD_WEIGHTS` | Points for each category in fresh graduate mode, total 100 |
| `DEFAULT_THRESHOLD`, `FRESH_GRAD_THRESHOLD` | The lowest score that passes |

### Programmatic Usage

```python
import sys
sys.path.insert(0, 'apps/backend-py')

from src.pipeline.orchestrator import PipelineOrchestrator, PipelineConfig
from src.models.user_profile import UserProfile
from src.extractors.resume_parser import ResumeParser

# Load profile
parser = ResumeParser()
profile = parser.parse("my_resume.pdf")

# Configure pipeline
config = PipelineConfig(
    keywords=["python", "engineer"],
    locations=["remote"],
    dry_run=True,
)

# Run pipeline
orchestrator = PipelineOrchestrator(config=config, user_profile=profile)
result = orchestrator.run()

print(f"Jobs scraped: {result.jobs_scraped}")
print(f"Jobs applied: {result.jobs_applied}")
```
