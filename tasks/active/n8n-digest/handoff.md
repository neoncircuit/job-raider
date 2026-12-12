# Hand-over: n8n Morning Shortlist Digest, attempt 2

For the coding agent (Cursor or opencode). Continue on branch `task/n8n-digest` in the main checkout. Attempt 1 work is on that branch, uncommitted. Keep what this brief keeps, and change the rest. Do not make a clone, a worktree, or a new `.venv`. The only new `node_modules` is the one that `npm ci` makes in `automation/n8n/`. Read `task.md` and `notes.md` in this folder first.

Rules:
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder.
- Never put an API key, a bot token, a chat id, a password or a host path in a committed file.
- The workflow must never call a route that submits an application, and must never send `mode: "full"` or `dry_run: false`.
- Never run `scripts/mypy_gate.py --update`.
- Do not install Docker Engine, a second Node, or n8n globally.

## Why attempt 2

The `docker` command in WSL is Docker Desktop. With Docker Desktop, `network_mode: host` is the Docker Desktop VM, so n8n was not on the Ubuntu loopback and could not reach the backend on `127.0.0.1:8000`. A native n8n process in WSL shares the loopback with `make app`.

## What to build

```mermaid
flowchart TD
    P[automation/n8n/package.json: n8n 2.50.9] --> I[make n8n-install: npm ci]
    I --> U[make n8n-up: systemd user unit, n8n on 127.0.0.1:5678]
    B[automation/n8n/morning-digest.json] --> M[Import into n8n 2.50.9]
    U --> M
    M --> C[User adds credentials, chat id, schedule]
    G[test_n8n_workflow.py] --> B
    G --> P
```

### Keep from attempt 1

- `automation/n8n/morning-digest.json`. Import it into n8n 2.50.9 (step N2). Change node type versions only where 2.50.9 needs it.
- `apps/backend-py/tests/unit/test_n8n_workflow.py`, with the changes in N4.
- The `docs/usage.md` section and the CHANGELOG line, with the changes in N5.

### Remove from attempt 1

- `automation/n8n/compose.yml`.
- The `node` container-user exception in `apps/backend-py/tests/unit/test_no_host_paths.py`. Return that file to its state on `main`. No committed file needs the container path now.

### N1. Native n8n

- `automation/n8n/package.json`: `"private": true`, one dependency, `"n8n": "2.50.9"` (exact; no `^` or `~`), and `"engines": {"node": ">=24"}`. Make `package-lock.json` with `npm install` once, then use `npm ci`.
- Add `automation/n8n/node_modules/` to `.gitignore` if the root rule does not cover it.
- `automation/n8n/n8n.sh` (bash, `set -euo pipefail`), with these commands:
  - `install`: load nvm, check that `node -v` is 24 or later, run `npm ci` in `automation/n8n/`.
  - `up`: write `job-raider-n8n.service` to the systemd user folder (`systemctl --user` reads it from the user config folder), run `systemctl --user daemon-reload`, then `systemctl --user start job-raider-n8n`. The unit's `ExecStart` runs the n8n binary in `automation/n8n/node_modules/.bin/` with the nvm Node. The script finds both paths when it runs. Do not write those full paths into a tracked file.
  - `down`: `systemctl --user stop job-raider-n8n`.
  - `status`: `systemctl --user status job-raider-n8n --no-pager`.
- The unit sets these environment values. Use the names from n8n's environment variable reference (docs.n8n.io), and write the doc URL in `notes.md`:
  - listen address `127.0.0.1`, port `5678`;
  - `GENERIC_TIMEZONE` and `TZ` `Asia/Singapore`;
  - diagnostics, version notifications and the templates fetch off.
- The n8n data folder is n8n's default (the `.n8n` folder in the user's home folder). Do not set a host path in a tracked file.
- `Restart=on-failure`. Do not enable the unit at boot in this task, and do not turn on linger. The user decides that after check L4.

### N2. Workflow

The node list and the messages are as in attempt 1. Import `morning-digest.json` into the native n8n with the command line (`n8n import:workflow`, run with the same environment as the unit). If 2.50.9 rejects a node or a type version, rebuild that node in the 2.50.9 editor and export again. Data tables must be a built-in node in 2.50.9. If they are not, stop and report; do not switch to another store without the reviewer. The exported JSON must not contain credential values, a project id, or a creator id.

### N3. Makefile

`make n8n-install`, `make n8n-up` and `make n8n-down` call `automation/n8n/n8n.sh` with `install`, `up` and `down`. Add the three to `make help`, and remove the attempt 1 compose commands.

### N4. Guard test

Remove the compose-file cases. Add:
- `automation/n8n/package.json` pins `n8n` to an exact version: digits and dots only.
- `automation/n8n/n8n.sh` holds no full host path and no secret-shaped string.

Keep the workflow cases from attempt 1. Write the new cases first (red).

### N5. Documentation

Change the `docs/usage.md` section "Morning digest with n8n":
- `make n8n-install` once, then `make n8n-up`, open `http://127.0.0.1:5678`, make the owner account;
- the n8n service stops when WSL stops; the schedule fires only while WSL runs and `make app` runs;
- how to stop it (`make n8n-down`) and how to read its log (`journalctl --user -u job-raider-n8n`).

Remove Docker from the section. Change the CHANGELOG line to match. Each command is in its own code block, with a label before it.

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

From the repository root, install and start n8n:

```bash
make n8n-install
```

```bash
make n8n-up
```

Health check from Ubuntu:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:5678/healthz
```

## Report

Write a review section for attempt 2 in `notes.md`: the changed and removed files, the red and green test counts, the check results, the health check result, the doc URLs for the environment variable names, the import result on 2.50.9, and anything from N1 to N5 that you could not do. Tick the criteria that you did in `task.md`. Stop n8n with `make n8n-down` when you finish. Do not commit, merge or push.
