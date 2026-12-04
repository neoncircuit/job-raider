# Hand-over: The Rewrite Fixes Project-Employer Misattribution

For the coding agent (opencode). Read, in this order: `CLAUDE.md`, `AGENTS.md`, `tasks/index.md` (Agent workspace), `tasks/todo.md`, then `task.md` in this folder.

## State on hand-over (2026-12-04)
- `main` has the letter-overclaim change (ede8f33). No code written for this task.
- The code facts in `task.md` were checked against `main` on 2026-12-04.

## Workspace
- Work on the branch `task/misattribution-rewrite` in the main checkout. Do not make a clone, a copy, or a worktree. Do not create another `.venv` or `node_modules`; use `apps/backend-py/.venv`.
- First check that `git status` is clean, then create the branch from `main`. The user stops the app before you start.
- Commit on the branch after each step, with the attribution lines the repo uses. Do not merge into `main` and do not push.

```mermaid
flowchart LR
    A[git switch -c task/misattribution-rewrite] --> B[Red tests]
    B --> C[A1 to A4]
    C --> D[Grounding suites before and after]
    D --> E[Measure old and new path]
    E --> F[A5, checks, report]
```

## Steps
1. Red tests (first Acceptance Criterion). Record how many failed before the code.
2. Run both grounding suites before any code change and save the reports.
3. A1 to A4. Run both grounding suites again; the numbers must be equal.
4. Measurement (Ollama with `qwen2.5:7b`). Keep the measure script and its output in `~/scratch/misattribution/` (small files only, no repo copies). Before the run, check the script with a stub: a letter whose before and after sets are equal must count as 0 new hard-fail issues.
5. A5 and the full backend checks.

## Rules
- Keep the user's real CV text, names, employers, projects, and email out of code, tests, and the report. Use made-up names.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- Never run `apps/backend-py/scripts/mypy_gate.py --update`.
- Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Tracked files must contain no full host paths (`test_no_host_paths.py`).
- Documentation in ASD-STE100 Simplified Technical English, with no emojis.

## Report
Add your report as a new section at the end of this file. Do not delete or rewrite the sections above it. Title: "Agent report: Misattribution Rewrite". Include the branch and its commits, the red test count, the grounding numbers before and after, the number of misattributed drafts, the old-path and new-path table against the fixed rule, and the check results.

## Commit
`feat(letters): the rewrite fixes project-employer misattribution`
