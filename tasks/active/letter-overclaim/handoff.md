# Hand-over: Letter Overclaim Triggers the Rewrite

For the coding agent (opencode). Read, in this order: `CLAUDE.md`, `AGENTS.md`, `tasks/index.md` (Agent workspace), `tasks/todo.md`, then `task.md` in this folder.

## State on hand-over (2026-12-04)
- `main` is at 481e37b. No code written for this task.
- The code facts in `task.md` were checked against `main` on 2026-12-04.

## Workspace (new rule, 2026-12-04)
- Work on the branch `task/letter-overclaim` in the main checkout. Do not make a clone or a copy of the repo, and do not create another `.venv` or `node_modules`. Use the existing `apps/backend-py/.venv` and `apps/frontend-ts/node_modules`.
- Before you start, check that `git status` is clean, then create the branch from `main`. The user stops the app before you start.
- Commit on the branch as you work, with the attribution lines the repo uses. Do not merge into `main` and do not push. The user applies the branch after review.

```mermaid
flowchart LR
    A[git switch -c task/letter-overclaim] --> B[Red tests]
    B --> C[O1 to O5]
    C --> D[Grounding suite before and after]
    D --> E[Writer suite and rewrite measure]
    E --> F[Checks, report]
    F --> G[User: review, Yes, apply it]
```

## Steps
1. Red tests (Acceptance Criteria, first two items). Record how many failed before the code.
2. Run the grounding suite before any code change and save the report. Then O1 to O3 in the backend, and run the grounding suite again; the numbers must be equal.
3. O4 and O5.
4. Measurements (O6). Ollama must be running with `qwen2.5:7b`. The writer does not change in this task, so write the letters on the branch: run the writer suite, then let the measure script validate the written letters with the new check and run the rewrite on each flagged letter. Keep the measure script and its output under `~/scratch/overclaim/`, not in the repo.
5. O7 and the full checks.

## Rules
- Keep the user's real CV text, names, employers, projects, and email out of code, tests, and the report. Use made-up names.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- Never run `apps/backend-py/scripts/mypy_gate.py --update`.
- Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Tracked files must contain no full host paths (`test_no_host_paths.py`).
- Documentation in ASD-STE100 Simplified Technical English, with no emojis.

## Report
Add your report as a new section at the end of this file. Do not delete or rewrite the sections above it. Title: "Agent report: Letter Overclaim". Include the branch name and its commits, the red test count, the grounding suite numbers before and after, the writer suite share, the rewrite measure table, and the check results.

## Commit
`feat(letters): an unsupported overclaim triggers the grounding rewrite`
