# Task: n8n Morning Shortlist Digest

## Goal
A local n8n workflow starts a discover run every morning and sends the best new jobs to the user on Telegram. The user still reads, chooses and applies to every job. Nothing in this task can submit an application.

## Context
- Idea from the user (2026-12-13). The user runs the app natively with `make app`: the backend listens on `127.0.0.1:8000` in WSL, and Ollama runs in WSL systemd. The app's `docker-compose.yml` is not used on this laptop.
- User decisions (2026-12-13):
  - n8n runs in Docker with host networking, from its own compose file, and calls the native backend at `127.0.0.1:8000`.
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

## Plan (fixed before any code change)
| Part | Change |
|---|---|
| N1 | `automation/n8n/compose.yml`: one `n8n` service, image `n8nio/n8n:3.5.6` (pinned), `network_mode: host`, UI on `127.0.0.1:5678` only, time zone `Asia/Singapore`, a named volume for the n8n data folder in the container, diagnostics and version notifications off. No other services (no assistant sandbox runner). |
| N2 | `automation/n8n/morning-digest.json`: the workflow of the diagram, importable. A "Settings" node at the start holds the backend URL, sources, minimum score, maximum jobs, the number of jobs in the message, and the Telegram chat id placeholder. Credentials are referenced by name only. |
| N3 | Makefile targets `n8n-up` and `n8n-down`. |
| N4 | Guard test `apps/backend-py/tests/unit/test_n8n_workflow.py`: the committed workflow and compose files hold no secrets and cannot start an application submission. |
| N5 | `docs/usage.md`: a section "Morning digest with n8n" (create the bot, start n8n, add the two credentials, import, set the chat id and the schedule, activate), with a mermaid diagram. CHANGELOG line. |

Out of scope: the follow-up reminder workflow (a later task), any change to scoring or to the pipeline, any cloud LLM, any automatic submission.

## Decision rules (fixed before the change)
- R1. Red tests first: the guard test fails before the files exist, and each safety case fails on a bad sample.
- R2. Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest, including `test_no_host_paths.py`.
- R3. Reviewer: `docker compose -f automation/n8n/compose.yml config` is valid; the image tag is not `latest`; after `make n8n-up`, `ss -ltn` shows `127.0.0.1:5678` and no `0.0.0.0:5678` or `*:5678`.
- R4. Reviewer: the workflow imports into the running container with the n8n command line with no error.
- R5. Reviewer: idle memory of the n8n container (`docker stats --no-stream`) is 500 MB or less. If it is more, report the number and stop.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Acceptance Criteria
- [ ] R1 and R2 by the coding agent, recorded in `notes.md`.
- [ ] R3, R4 and R5 by the reviewer.
- [ ] L1. The user runs the workflow once by hand: one Telegram message arrives with at most 10 jobs, and no job in it has `already_applied`.
- [ ] L2. The user runs it a second time: the message has only jobs that the first message did not have, or says that there are no new jobs.
- [ ] L3. With the backend stopped, a run sends the "backend not running" message within 2 minutes and stops.
- [ ] L4. The schedule fires once at the chosen time on a working day, and the message arrives.

## Status
`ready` (2026-12-13, brief for opencode)
