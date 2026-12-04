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

## Agent report: Letter Overclaim

### Branch and commits

Branch: `task/letter-overclaim`.

Commits:

- `5764edf` - test(letters): add overclaim red tests.
- `6677e05` - feat(letters): add unsupported overclaim grounding.
- `c32dcc5` - feat(letters): show unsupported overclaims.
- `8be64d6` - fix(letters): keep launch and ship family forms narrow.
- `78492fb` - docs: record unsupported overclaim grounding.
- `b6d0cbc` - style(letters): format overclaim changes.

### Red tests

The first red test run stopped after 5 of 7 tests failed. The review fix added 1 test. The final focused suite passed: 8 of 8 tests.

### Grounding suites

The main baseline for the 65-case grounding suite is:

- `sentence.false_positives`: 242.
- `sentence.f1`: 0.2479.

The first branch run produced 243 false positives and 0.24719 F1. The newly broad `ship` family was the source. It added `ship` and `ships` forms outside the plan. The family fix removed `launch`, `launches`, `ship`, and `ships`. It kept `launched`, `launching`, `shipped`, and `shipping`.

After the fix:

- Main suite: 65 cases, `sentence.false_positives` 242, `sentence.f1` 0.2479.
- Holdout suite: 23 cases, `sentence.false_positives` 69, `sentence.f1` 0.1818.

The 65-case suite now equals the main baseline. The holdout suite is unchanged.

One concrete newly flagged sentence was:

`I treated a missing evaluation as a reason to wait, not as a reason to ship.`

It was newly matched by the broad `ship` form before the family fix.

### Writer suite

The writer suite ran with `qwen2.5:7b` and `--samples 1`.

- Written letters: 65.
- Unsupported-overclaim share: 12 of 65, or 18.5%.

### Rewrite measure

The fixed rule required at least 70% cleared and no more than 10% new hard-fail issues.

| Result | Count | Share |
|---|---:|---:|
| First drafts checked | 6 | 100% |
| Claims cleared | 6 | 100% |
| Claims still present | 0 | 0% |
| New hard-fail issues | 4 | 66.7% |

The clearing rule passed. The new-hard-fail rule failed. The rewrite run stopped. No rule tuning was made after the run.

The scratch script and output are under `~/scratch/overclaim/`.

### Checks

- Focused red tests: 8 passed.
- Backend full pytest: 2773 passed.
- Backend mypy gate: 177 known baseline errors, 0 new errors.
- Backend changed-file Ruff: passed.
- Backend changed-file Black: passed.
- Frontend ESLint: passed.
- Frontend TypeScript: passed.
- Frontend Vitest: 80 test files, 451 tests passed.
- Frontend Prettier: passed.

A full backend Black check would reformat one unrelated script plus 2 changed files. The changed files were formatted. A full backend Ruff check reported 8 pre-existing script errors outside this task. Changed Python files passed Ruff.
