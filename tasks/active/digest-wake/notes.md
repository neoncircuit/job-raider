# Notes: Wake the Laptop for the Morning Digest

## Why this task (2026-12-13)

```mermaid
flowchart TD
    Q[Digest at a fixed time] --> A{Laptop awake?}
    A -- no --> F1[No message]
    A -- yes --> B{WSL, n8n and backend running?}
    B -- no --> F2[No message, or 'backend not running']
    B -- yes --> OK[Digest arrives]
```

After checks L1 to L3 of n8n-digest, the user asked how the digest can run when they are asleep. Without help, the user must leave the laptop awake with `make app` open in a terminal. WSL stops a short time after its last terminal closes, and the n8n service does not start at boot.

Options that were looked at:
- A Windows scheduled task that wakes the laptop and starts the services (chosen by the user).
- Run the digest when the user starts the app (no fixed time). Not chosen: the user wants the list at a fixed time.
- `make dev` and `make app` start n8n. Not needed with the chosen option: the wake script starts n8n and the backend itself.

The user moved the digest from 08:00 to 10:00.

## Facts (2026-12-13)
- WSL 3.0.5, distro `ubuntu` with systemd on. Ollama starts with WSL.
- `scripts/dev.sh api` runs `uvicorn src.api.main:app --host 127.0.0.1 --port <port> --env-file apps/backend-py/.env`, with reload in dev mode. If port 8000 is busy, it moves to the next free port.
- The n8n service is `job-raider-n8n`. `automation/n8n/n8n.sh up` writes and starts it. It is not enabled at boot, and linger is off.
- n8n run times: two full runs took 3 minutes and 2 minutes. The workflow polls for up to 45 minutes, so the wait window ends at 10:50.
- The Windows wake-timer setting was not read (the `powercfg` query gave no output from WSL). The user checks it in W1.

## Attempted Approaches
- None before 2026-12-13.

## Laptop already on (2026-12-13)
The user asked what happens if the laptop is on at 09:50. The task runs the same way. A task with `InteractiveToken` that runs `wsl.exe` opens a console window, which would stay open until 10:50; if the user closes it, the script stops. The brief now requires no visible window (D2, R5, W1b).

## Blockers / Questions
- None.
