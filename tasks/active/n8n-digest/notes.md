# Notes: n8n-digest

Planned 2026-12-13 from the user's idea brief.

## Findings checked against main (2026-12-13, main e7af79f)

```mermaid
flowchart LR
    B[Idea brief findings] --> C[Code reading on main]
    C --> K[Kept: routes, fields, auth]
    C --> X[Changed: the app runs natively, not in Compose]
    N[n8n docs and licence] --> D[Decisions]
    K --> D
    X --> D
```

| Finding in the idea brief | Result |
|---|---|
| Every API route needs the `X-API-Key` header | Correct: `src/api/auth.py` `verify_api_key`; routers in `src/api/main.py` use `dependencies=_auth`. `GET /api/health` has no auth. |
| `GET /api/profile/` gives `target_job.keywords` and `target_job.locations` | Correct (`routes/profile.py`, about line 447). |
| `POST /api/pipeline/start` with `PipelineStartRequest` | Correct (`api/models/requests.py`, about line 74): `keywords` and `locations` required; `mode` default `discover` ("scrape through score/RAG only"), `dry_run` default true, `min_score` default 60, `max_jobs` default 20, `fresh_grad_mode` default false, `sources` default none. Returns `run_id`. |
| `GET /api/pipeline/status/{run_id}` | Correct (about line 406); 404 "Pipeline run not found" for an unknown run. |
| `GET /api/pipeline/shortlist/latest` | Correct (about line 555). Jobs have `job_id`, `title`, `company`, `url`, `relevance_score`, `recommendation`, `already_applied` (AppliedGuard), and the posting-age fields. New: the shortlist is the latest run of any kind, so a run that the user starts by hand can replace it. The workflow must compare the shortlist `run_id` with its own. |
| `GET /api/applications/dashboard?status=applied` | Correct (about line 543); `applied_date` and `current_status`. Only for the later reminder workflow. |
| Run state is in memory | Correct: `pipeline_runs` is a module dictionary (`routes/pipeline.py`, line 44). A backend restart during a run gives 404. |
| Backend port not published; put n8n on the Compose network | Not used. The user runs `make app` natively (`scripts/dev.sh` binds `127.0.0.1:$BACKEND_PORT`), so the backend is not on a Compose network. Decision: n8n in Docker with host networking. If port 8000 is busy, `make app` moves the backend to the next free port; the backend URL in the workflow Settings node must then change. |

Other facts:
- Docker 29.10.1 and Docker Compose v5.8.1 are installed in WSL.
- The WSL VM has 7.7 GB. With Ollama and the app, n8n must stay small (rule R5).

## n8n facts (from n8n's own documentation and GitHub, read 2026-12-13)

- Licence: Sustainable Use License 1.0 (`LICENSE.md` in the n8n repository). It allows use "for your own internal business purposes or for non-commercial or personal use". It does not allow providing n8n to others except free of charge for non-commercial purposes. Files with ".ee" in the name or folder need an Enterprise licence. A single user on their own laptop is a permitted use.
- Enterprise or Business only, not needed here: credential sharing, node and credential policies, environments, log streaming. No restriction was found for the Schedule Trigger, HTTP Request, Code or Telegram nodes; the node pages were not read, so the coding agent confirms this during the build.
- Current stable version: 3.5.6 (2026-12-10). Image `n8nio/n8n`, UI port 5678, data in the `.n8n` folder in the home folder of the image user `node` (SQLite database and the encryption key).
- The Docker Compose page of the docs adds a privileged "sandbox-runner" for the n8n Assistant and calls its isolation weak. This task does not use it.
- Workflow static data is experimental, is saved only by successful production executions, and is not available in manual test runs. The docs recommend data tables, which work in test runs. Decision: use a data table for the sent `job_id`s. If data tables are not available in 3.5.6 self-hosted, the coding agent reports it and stops.

## Attempted Approaches
- None before 2026-12-13.

## Blockers / Questions
- None.
