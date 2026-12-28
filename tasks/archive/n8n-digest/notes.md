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
- Attempt 1 (2026-12-13): n8n 3.5.6 in Docker with `network_mode: host`. Failed reviewer checks R3 (UI not on the Ubuntu loopback) and R5 (541.6 MiB). Cause: the `docker` command in WSL is the Docker Desktop integration, not a native engine. The brief assumed a native engine. See "Reviewer results".
- Attempt 2 (2026-12-13, user decision): native n8n from npm as a systemd user service in WSL. Facts checked before the brief:
  - npm has no `n8n` 3.x. The newest version is 2.50.9 (dist-tag `latest`, 2026-12-10). It needs Node 24 or later; WSL has Node 24.22.3 from nvm.
  - systemd is on in WSL (`/etc/wsl.conf`), and the user manager runs. Linger is off.
  - The scheduled run can fire only while WSL runs. Check L4 tests this.
  - The memory limit for R5 is 700 MB, set before the measurement.

## Review (2026-12-13)

Branch `task/n8n-digest`. Not merged and not pushed. n8n was stopped with `make n8n-down`.

```mermaid
flowchart LR
    S[Weekday 08:00] --> H[GET /api/health]
    H -- error --> D[Telegram: backend is not running]
    H -- ok --> P[GET /api/profile/]
    P -- no targets --> T[Telegram: no saved targets]
    P -- targets --> R[POST /api/pipeline/start discover]
    R --> W[Wait 60 s, up to 45 polls]
    W --> L[GET shortlist/latest]
    L --> F[Drop applied and already sent jobs]
    F --> G[Telegram: one message]
    F --> M[Data table job_raider_sent_jobs]
```

### Changed files

- `automation/n8n/compose.yml`
- `automation/n8n/morning-digest.json`
- `Makefile`
- `apps/backend-py/tests/unit/test_n8n_workflow.py`
- `apps/backend-py/tests/unit/test_no_host_paths.py`
- `docs/usage.md`
- `CHANGELOG.md`

### Environment variable names

Listen address and port, diagnostics, version notifications, and templates:

```text
https://docs.n8n.io/deploy/host-n8n/configure-n8n/basic-configuration/use-environment-variables/deployment
```

The same three off switches are listed on the isolate page:

```text
https://docs.n8n.io/deploy/host-n8n/configure-n8n/basic-configuration/configuration-examples/isolate-n8n
```

Names used: `N8N_LISTEN_ADDRESS`, `N8N_PORT`, `N8N_DIAGNOSTICS_ENABLED`, `N8N_VERSION_NOTIFICATIONS_ENABLED`, `N8N_TEMPLATES_ENABLED`. The brief also sets `GENERIC_TIMEZONE` and `TZ` to `Asia/Singapore`.

Data tables are a core node in n8n 3.5.6. The node page is:

```text
https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.datatable
```

The workflow import accepted the Data table nodes. The table `job_raider_sent_jobs` is not created by the file. The user creates it in n8n before the first run. Columns: `job_id` and `sent_on`.

### Tests

Red first:

- The n8n container data path (the `.n8n` folder in the home folder of the image user `node`) matched the account-home rule.
- The workflow tests failed because `compose.yml` and `morning-digest.json` were missing. The run stopped after 5 failures.

Green after the change: `test_n8n_workflow.py` 8 passed, `test_no_host_paths.py` passed. Each secret pattern flags its own bad sample. A UUID is not flagged.

### Checks

| Check | Result |
|---|---|
| black --check | pass |
| ruff | pass |
| mypy gate | 0 new errors |
| pytest | 2894 passed |
| docker compose config | valid, image `n8nio/n8n:3.5.6` |

### Import

`n8n import:workflow` on image `n8nio/n8n:3.5.6` imported 1 workflow with no error. The export has the same node parameters. The committed file does not include the export fields `id`, `shared`, or `creatorId`. Those values belong to this local n8n instance.

### What this machine showed

The container log says `n8n ready on 127.0.0.1, port 5678`. Inside the container, `/healthz` on `127.0.0.1:5678` returns ok, and `/proc/net/tcp` shows `127.0.0.1:5678` only.

This shell's Docker is Docker Desktop. A connect from the Ubuntu shell to `127.0.0.1:5678` was refused, and Ubuntu `/proc/net/tcp` had no listener on 5678. Host networking is the Docker Desktop VM, not the Ubuntu network where `make app` binds `127.0.0.1:8000`. Reviewer rule R3 (`ss -ltn`) must be read on that Docker host. If the UI is not on the Ubuntu loopback, the workflow also cannot call the native backend at `127.0.0.1:8000`. No compose change was made after that check.

The log also says the internal Python task runner is missing and that internal runners are deprecated. The digest code nodes are JavaScript. The JS task runner registered. The assistant sandbox runner was not added.

### Still for the reviewer

- R3, R4, and R5.
- L1 to L4 are for the user, after the workflow is applied and activated.

## Reviewer results (2026-12-13)

```mermaid
flowchart LR
    U[Ubuntu: backend on 127.0.0.1:8000] -. refused .- N[n8n in Docker Desktop VM: 127.0.0.1:5678]
    W[Windows: localhost:5678] -. refused .- N
    N -- host.docker.internal:8000 --> X[Backend answers 400 Invalid host header]
```

The Docker command in WSL is the Docker Desktop integration (`docker info`: Docker Desktop 29.10.1; the native `docker` service is inactive). The brief assumed a native Docker Engine in WSL. That assumption was wrong. With Docker Desktop, `network_mode: host` is the network of the Docker Desktop VM, not the Ubuntu network.

| Rule | Result | Pass |
|---|---|---|
| R3 compose valid, tag not `latest` | valid, `n8nio/n8n:3.5.6` | yes |
| R3 `ss -ltn` in Ubuntu shows `127.0.0.1:5678` | not shown; connect from Ubuntu and from Windows refused | no |
| R4 import | not run by the reviewer (stopped after R3 and R5); the agent reports 1 workflow, no error | - |
| R5 idle memory 500 MB or less | 541.6 MiB (about 568 MB), same value 1 and 2 minutes after start | no |

Other measurements:
- From the container, `127.0.0.1:8000` is refused. `host.docker.internal:8000` reaches the backend, which answers `400 Invalid host header`.
- The container was started by the reviewer for the checks and then stopped (`docker compose down`). The named volume stays.

Decision rule: R3 and R5 failed. The reviewer reports the numbers and stops. No tuning after the run. The user decides the next approach.

## Review, attempt 2 (2026-12-13)

Branch `task/n8n-digest`. Not committed, not merged, and not pushed. n8n was stopped with `make n8n-down` after this review.

```mermaid
flowchart LR
    I[make n8n-install: npm ci] --> U[make n8n-up: user service]
    U --> H[healthz on 127.0.0.1:5678]
    W[morning-digest.json] --> M[n8n import:workflow]
```

### Changed and removed files

Removed:

- `automation/n8n/compose.yml`
- The container-user exception in `apps/backend-py/tests/unit/test_no_host_paths.py`. That file matches `main`.

Added or changed:

- `automation/n8n/package.json` (`n8n` `2.50.9`, exact)
- `automation/n8n/package-lock.json` (from one `npm install`, then `npm ci`)
- `automation/n8n/n8n.sh`
- `automation/n8n/morning-digest.json` (unchanged; import did not need a new type version)
- `apps/backend-py/tests/unit/test_n8n_workflow.py`
- `Makefile`
- `docs/usage.md`
- `CHANGELOG.md`

The root `.gitignore` rule `node_modules/` already ignores `automation/n8n/node_modules/`. No extra ignore line.

The systemd unit file is written outside the repository when `make n8n-up` runs. It is not tracked. The unit is not enabled (`is-enabled` is `static`). Linger stays off.

### Environment variable names

The names are the same as attempt 1. Deployment environment variables:

```text
https://docs.n8n.io/deploy/host-n8n/configure-n8n/basic-configuration/use-environment-variables/deployment
```

The three off switches:

```text
https://docs.n8n.io/deploy/host-n8n/configure-n8n/basic-configuration/configuration-examples/isolate-n8n
```

Names: `N8N_LISTEN_ADDRESS`, `N8N_PORT`, `GENERIC_TIMEZONE`, `TZ`, `N8N_DIAGNOSTICS_ENABLED`, `N8N_VERSION_NOTIFICATIONS_ENABLED`, `N8N_TEMPLATES_ENABLED`.

Data tables are a built-in node in the installed package (`n8n-nodes-base` Data table, versions 1 and 1.1). The node page is:

```text
https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.datatable
```

### Tests

Red first: the two new cases failed because `package.json` and `n8n.sh` did not exist yet (2 failed).

Green after the files: `test_n8n_workflow.py` 10 passed, `test_no_host_paths.py` passed.

### Checks

| Check | Result |
|---|---|
| black --check | pass |
| ruff | pass |
| mypy gate | 0 new errors (177 known; 5 baseline errors are fixed; baseline not updated) |
| pytest | 2895 passed |
| make n8n-install | pass (`npm ci`, n8n 2.50.9, Node 24.22.3) |
| healthz from Ubuntu | 200 |

### Import

`n8n import:workflow` on n8n 2.50.9, with the same environment names as the unit, imported 1 workflow with no error. No node type version was changed. The workflow file has no credential value, project id, or creator id.

### N1 to N5

N1 to N5 are done. R3 (`ss -ltn`), R4 (reviewer import), and R5 (memory at 700 MB or less) are for the reviewer.

## Reviewer results, attempt 2 (2026-12-13)

```mermaid
flowchart LR
    U[make n8n-up] --> S[systemd user unit job-raider-n8n]
    S --> L[n8n 2.50.9 on 127.0.0.1:5678]
    L --> H[healthz from Ubuntu: 200]
    L --> I[import: 1 workflow]
    S --> M[MemoryCurrent: 597.5 MB]
```

The reviewer ran the backend checks again on the branch: black and ruff pass, mypy gate 177 known and 0 new, pytest 2895 passed.

| Rule | Result | Pass |
|---|---|---|
| R3 exact pin | `"n8n": "2.50.9"` | yes |
| R3 listeners in Ubuntu | `127.0.0.1:5678` and `127.0.0.1:5679` (task broker) only; no `0.0.0.0` or `*` | yes |
| R3 healthz from Ubuntu | 200, 7 s after start | yes |
| R4 import with the n8n command line | "Successfully imported 1 workflow." | yes |
| R5 memory, 700 MB or less | 597,524,480 bytes (569.8 MiB, 597.5 MB) at 117 s after start | yes |

Other review points:
- Workflow scan: 24 nodes. The only pipeline mode is `discover`; no `dry_run` false; routes are health, profile, pipeline start, status and latest shortlist only; no submit or apply route; chat id `SET_ME`; no project id or creator id.
- `test_no_host_paths.py` is the same as on `main`.
- `automation/n8n/node_modules` uses 2.8 GB of disk.
- The reviewer stopped the service after the checks (`make n8n-down`).

## Blockers / Questions
- None.

## Closure (2026-12-28)
- All checks passed. The schedule check L4 passed through digest-wake and digest-catch-up.
