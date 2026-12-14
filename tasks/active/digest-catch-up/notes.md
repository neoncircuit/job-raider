# Notes: Catch-Up Digest When the Laptop Starts Late

```mermaid
flowchart LR
    B[Brief 2026-12-14] --> A[Attempt by Cursor or opencode]
    A --> R[Review: R3 and R4]
    R --> L[User checks L1 to L3]
```

## Findings (2026-12-14, brief)
- Digest-wake W2 failed: every Kernel-Power 42 event since 2026-12-08 is a Fast Startup shut down (TargetState 6, EffectiveState 5), not sleep. A wake timer cannot start the laptop from that state.
- The user wants the digest also when the laptop starts late, for example after a commute at 11:00.
- A manual run at 11:06 on 2026-12-14 sent the digest (10 jobs, n8n run about 3 minutes). The script webhook wait of 15 minutes leaves margin.
- Task Scheduler refused one run at 10:51 on 2026-12-14 (0x800710E0). The wake task has `StartWhenAvailable` false, so the reason for that run is also not known.
- Design choice: Task Scheduler `StartWhenAvailable` on a 10:00 trigger runs a missed start when the laptop is next on. The logon trigger covers a fresh start. The marker and the lock stop a second digest.

## Blockers / Questions
- None.
