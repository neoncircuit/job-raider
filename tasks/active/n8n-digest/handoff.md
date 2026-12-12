# Hand-over: n8n Morning Shortlist Digest

For the coding agent (opencode). Make a new branch, `task/n8n-digest`, from `main`, in the main checkout. Commit your work on that branch. Do not make a clone, a worktree, a new `.venv`, or a new `node_modules`. Read `task.md` and `notes.md` in this folder first.

Rules:
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder.
- Never put an API key, a bot token, a chat id, a password or a host path in a committed file.
- The workflow must never call a route that submits an application, and must never send `mode: "full"` or `dry_run: false`.
- Never run `scripts/mypy_gate.py --update`.

## What to build

```mermaid
flowchart TD
    A[automation/n8n/compose.yml] --> U[make n8n-up: n8n on 127.0.0.1:5678]
    B[automation/n8n/morning-digest.json] --> I[Import into n8n]
    U --> I
    I --> C[User adds credentials, chat id, schedule]
    G[test_n8n_workflow.py] --> B
    G --> A
```

### N1. `automation/n8n/compose.yml`

- One service, `n8n`, image `n8nio/n8n:3.5.6`. Do not use `latest`.
- `network_mode: host`, so the container reaches the native backend at `http://127.0.0.1:8000`.
- With host networking, a `ports:` mapping does nothing. Bind the UI to loopback with n8n's own settings. Read n8n's environment variable reference (docs.n8n.io) and use the documented names for the listen address (127.0.0.1) and port (5678). Do not guess a name; write the doc URL in `notes.md`.
- Time zone `Asia/Singapore` (`GENERIC_TIMEZONE` and `TZ`).
- Turn off diagnostics (telemetry), version notifications and the templates fetch, with the documented variable names.
- A named volume (for example `job-raider-n8n-data`) for the n8n data folder: the `.n8n` folder in the home folder of the image user `node`.
- `test_no_host_paths.py` blocks that container path today. It allows only the app's own container user (`_CONTAINER_USER`). Change the guard to also allow the n8n image user `node` in a container home path, and add one line with that path to `ALLOWED_EXAMPLES`. Do not weaken the guard in any other way. Write the test change first (red).
- No other services. Do not add the assistant sandbox runner from n8n's compose example.

### N2. `automation/n8n/morning-digest.json`

Build the workflow in a running n8n 3.5.6 (from N1), then export it. The nodes, in order:

1. Schedule Trigger: 08:00, Monday to Friday.
2. Settings (a Set node): `backend_url` `http://127.0.0.1:8000`, `sources` (default: the backend default, so leave it out of the request when empty), `min_score` 50, `max_jobs` 20, `top_n` 10, `fresh_grad_mode` true, `telegram_chat_id` `SET_ME`.
3. HTTP GET `{backend_url}/api/health`, timeout 10 s. On an error: send "Job Raider digest: the backend is not running. Start it with make app." and stop.
4. HTTP GET `{backend_url}/api/profile/` with the header-auth credential "Job Raider API key" (header `X-API-Key`). When `target_job.keywords` or `target_job.locations` is empty: send "Job Raider digest: no saved target job titles or locations." and stop.
5. HTTP POST `{backend_url}/api/pipeline/start` with `keywords`, `locations`, `mode: "discover"`, `dry_run: true`, `fresh_grad_mode`, `min_score`, `max_jobs`, and `sources` when set. Keep `run_id`.
6. Loop: Wait 60 s, then GET `/api/pipeline/status/{run_id}`. Go on when `status` is `completed`. Send "run failed" with `error_message` (or "run lost" for a 404) when it is `failed`, the call gives 404, or 45 polls have passed. No endless loop.
7. HTTP GET `/api/pipeline/shortlist/latest`. If its `run_id` is not this run's `run_id`, send "run failed: the latest shortlist is from another run" and stop.
8. Code node (JavaScript): drop jobs with `already_applied`; drop jobs whose `job_id` is in the data table `job_raider_sent_jobs`; sort by `relevance_score`, highest first; keep `top_n`.
9. Data table: insert the kept `job_id`s with the date.
10. Telegram: one message. A line per job: score, title, company, "Open N days" or "Reposted Nx" when present, and the link. When no job is left: "Job Raider digest: no new jobs today (N scored)." Escape the text for the parse mode you use.

Credentials are referenced by name only: "Job Raider API key" (Header Auth) and "Job Raider Telegram" (Telegram API). The exported JSON must not contain credential values. If data tables are not available in n8n 3.5.6 self-hosted, stop and report; do not switch to another store without the reviewer.

### N3. Makefile

`make n8n-up` runs `docker compose -f automation/n8n/compose.yml up -d`. `make n8n-down` runs the same with `down`. Add both to `make help`.

### N4. Guard test `apps/backend-py/tests/unit/test_n8n_workflow.py`

Write it first (red), then add the files. Cases:
- The workflow file is valid JSON with a `nodes` list, and the compose file names the image with a version tag that is not `latest`.
- No secret-shaped string in either file: a Telegram bot token (`digits:35 characters`), an `X-API-Key` header with a literal value, or a run of 32 or more hex or base64 characters that is not an n8n node id (UUID). Show each pattern catching a bad sample in its own test.
- Every HTTP node uses a credential reference, not an inline header value.
- No request body sends `mode` other than `discover`, and none sends `dry_run` false. No URL contains `submit` or `apply` routes.
- The Telegram chat id in the committed file is `SET_ME`.

### N5. Documentation

In `docs/usage.md`, add "Morning digest with n8n", in ASD-STE100 with a mermaid diagram:
- create a Telegram bot with BotFather, and get the chat id;
- `make n8n-up`, open `http://127.0.0.1:5678`, make the owner account;
- add the two credentials (the API key is the `API_KEY` value that `make app` uses; the user copies it, the docs do not print it);
- import `automation/n8n/morning-digest.json`, set `telegram_chat_id`, check the schedule, activate;
- the laptop must be on, and `make app` must be running at the schedule time;
- if `make app` moved the backend to another port, change `backend_url`.

Each command is in its own code block, with a label before it. Add a CHANGELOG line under Unreleased.

## Checks before the report

From `apps/backend-py`, one at a time.

Format check:

```bash
.venv/bin/python -m black --check main.py scripts/ src/ tests/
```

Lint check:

```bash
.venv/bin/python -m ruff check main.py scripts/ src/ tests/
```

Type gate (never add `--update`):

```bash
.venv/bin/python scripts/mypy_gate.py
```

Full tests:

```bash
.venv/bin/python -m pytest -q
```

From the repository root, compose check:

```bash
docker compose -f automation/n8n/compose.yml config
```

## Report

Write a review section in `notes.md`: the changed files, the red and green test counts, the check results, the n8n doc URLs that you used for the environment variable names, and anything from N1 to N5 that you could not do. Tick the criteria that you did in `task.md`. Stop n8n with `make n8n-down` when you finish. Do not merge into `main` and do not push.
