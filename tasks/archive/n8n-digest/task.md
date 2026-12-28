# Task: n8n Morning Shortlist Digest

## Goal
A local n8n workflow starts a discover run every morning and sends the best new jobs to the user on Telegram. The user still reads, chooses and applies to every job. Nothing in this task can submit an application.

## Context
- Idea from the user (2026-12-13). The user runs the app natively with `make app`: the backend listens on `127.0.0.1:8000` in WSL, and Ollama runs in WSL systemd. The app's `docker-compose.yml` is not used on this laptop.
- User decisions (2026-12-13):
  - Attempt 1 (Docker with host networking) failed reviewer checks R3 and R5: the `docker` command in WSL is Docker Desktop, so host networking is the Docker Desktop VM, not Ubuntu. See notes.md.
  - Attempt 2 (user decision, 2026-12-13): n8n runs natively in WSL as a systemd user service, from npm, and calls the native backend at `127.0.0.1:8000`. No Docker.
  - The channel is Telegram. The message holds job titles, companies, scores and links, and no CV or profile data.
- The API routes and the n8n facts are checked in `notes.md`.

```mermaid
flowchart LR
    S[Schedule, 08:00 Mon-Fri] --> H{GET /api/health}
    H -- no answer --> FH[Telegram: backend not running]
    H -- ok --> P[GET /api/profile/: target keywords and locations]
    P --> R[POST /api/pipeline/start: discover, dry run]
    R --> W[Wait 60 s, GET /api/pipeline/status/run_id]
    W -- running --> W
    W -- failed, 404 or 45 min --> FR[Telegram: run failed]
    W -- completed --> L[GET /api/pipeline/shortlist/latest]
    L --> C{run_id is this run?}
    C -- no --> FR
    C -- yes --> D[Drop applied jobs and jobs sent before, top 10 by score]
    D --> T[Telegram: digest, or 'no new jobs']
    D --> M[Data table: record the sent job_ids]
```

## Plan, attempt 2 (fixed before any code change)
| Part | Change |
|---|---|
| N1 | `automation/n8n/package.json` with `n8n` pinned to exactly `2.50.9` (the newest version on npm on 2026-12-13; npm has no 3.x), and its `package-lock.json`. `automation/n8n/n8n.sh` with `install`, `up`, `down` and `status`: `install` runs `npm ci` in that folder with the nvm Node (24); `up` writes a systemd user unit `job-raider-n8n.service` (not tracked) and starts it; `down` stops it. The unit sets the UI to `127.0.0.1:5678`, time zone `Asia/Singapore`, and diagnostics, version notifications and templates off. Remove the attempt 1 file `automation/n8n/compose.yml`. |
| N2 | `automation/n8n/morning-digest.json`: the workflow of the diagram, importable. A "Settings" node at the start holds the backend URL, sources, minimum score, maximum jobs, the number of jobs in the message, and the Telegram chat id placeholder. Credentials are referenced by name only. |
| N3 | Makefile targets `n8n-install`, `n8n-up` and `n8n-down`, which call `automation/n8n/n8n.sh`. |
| N4 | Guard test `apps/backend-py/tests/unit/test_n8n_workflow.py`: the committed workflow file holds no secrets and cannot start an application submission. |
| N5 | `docs/usage.md`: a section "Morning digest with n8n" (create the bot, start n8n, add the two credentials, import, set the chat id and the schedule, activate), with a mermaid diagram. CHANGELOG line. |

Out of scope: the follow-up reminder workflow (a later task), any change to scoring or to the pipeline, any cloud LLM, any automatic submission.

## Decision rules (fixed before the change)
- R1. Red tests first: the guard test fails before the files exist, and each safety case fails on a bad sample.
- R2. Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest, including `test_no_host_paths.py`.
- R3. Reviewer: `package.json` pins `n8n` to an exact version (no `^`, `~` or `latest`); after `make n8n-up`, `ss -ltn` in Ubuntu shows `127.0.0.1:5678` and no `0.0.0.0:5678` or `*:5678`; a request from Ubuntu to `http://127.0.0.1:5678/healthz` gives 200.
- R4. Reviewer: the workflow imports into the native n8n with the n8n command line with no error.
- R5. Reviewer: 2 minutes after `make n8n-up`, with no workflow running, `systemctl --user show job-raider-n8n -p MemoryCurrent` is 700 MB or less (limit set by the user before the measurement; attempt 1 measured 541.6 MiB in Docker). If it is more, report the number and stop.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Acceptance Criteria
- [x] R1 and R2 by the coding agent for attempt 2, recorded in `notes.md`. (Attempt 1: red tests failed first; pytest 2894 passed. Attempt 2: 2 new cases failed first; pytest 2895 passed.)
- [x] R3, R4 and R5 by the reviewer, attempt 2. (2026-12-13: loopback only, healthz 200, import ok, 597.5 MB; see notes.md. Attempt 1 failed R3 and R5.)
- [x] (2026-12-13: one message, 10 jobs, scores 82 to 91; 10 rows recorded in the data table) L1. The user runs the workflow once by hand: one Telegram message arrives with at most 10 jobs, and no job in it has `already_applied`.
- [x] (2026-12-13: 10 new jobs, scores 70 to 82, none from the first message; 20 distinct job_ids in the data table) L2. The user runs it a second time: the message has only jobs that the first message did not have, or says that there are no new jobs.
- [x] (2026-12-13: the backend-down message arrived; the run took 1.4 s and stopped) L3. With the backend stopped, a run sends the "backend not running" message within 2 minutes and stops.
- [x] (2026-12-16: passed with the Windows task and the webhook, not with an n8n schedule) L4. The schedule fires once at the chosen time on a working day, and the message arrives. (Moved to `tasks/archive/digest-wake/` as W3 on 2026-12-13: the schedule needs the wake task first.)

## Status
`applied` (2026-12-13, merged to main. L1 to L3 passed on 2026-12-13. L4 moved to digest-wake as W3.)
