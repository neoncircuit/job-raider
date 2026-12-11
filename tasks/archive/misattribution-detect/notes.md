# Notes: misattribution-detect

## Observations
- 2026-12-11: a live letter had "I designed a platform ... at <project>". The proofread report listed the project under "Referenced projects", but it had no misattribution finding. The check needs an employer name, an intern word, or "at/for <target company>" in the sentence or the paragraph. A project name used as a workplace matches none of these.
- 2026-12-11: attempt 2b of `misattribution-rewrite` (paragraph repair) is on `main` (commits cda8298 and 83a5ac7). The status line of that task still says the branch waits to be applied.

## Baseline (2026-12-11)
Source: the six letter-voice attempt 3 runs in `~/scratch/voice/a3/out/` (A1 to A3 on `main` d0755d6, B1 to B3 on the letter-voice branch; 130 letters each, 780 in total). Final letter: the rewrite or repair output, or the draft when there was no rewrite. Scratch scripts: `~/scratch/voice/lv/scan_at_project.py`, `scan_left.py`, `scan_kinds.py`.

```mermaid
flowchart LR
    D[780 drafts] --> M[438 drafts with misattribution]
    M --> X[Rewrite and paragraph repair]
    X --> F[73 final letters still flagged]
    D --> W[9 final letters with 'at project', not flagged]
```

| Run | Drafts with misattribution | Final letters with misattribution | Fixed by the path | New in the final letter | Final letters with "at <project>" (not flagged) |
|---|---:|---:|---:|---:|---:|
| A1 | 70 | 11 | 59 | 0 | 1 |
| A2 | 77 | 13 | 64 | 0 | 2 |
| A3 | 76 | 10 | 67 | 1 | 1 |
| B1 | 68 | 10 | 59 | 1 | 1 |
| B2 | 73 | 14 | 60 | 1 | 3 |
| B3 | 74 | 15 | 59 | 0 | 1 |

- The path fixes 368 of 438 misattributed drafts (84%).
- Findings in the 73 flagged final letters (96 in total):
  - employer named in the same sentence: 47 (for example "During my tenure at Northstar Ledger, I developed a FastAPI service called Ledger Bridge ...");
  - employer named earlier in the same paragraph: 40;
  - target company: 9. The three read are about the job applied for: "I am applying for the Product Engineer role at Copperline Transit, leveraging my recent experience with Campus Queue", "a crucial responsibility for this role at Glasswater Clinic", "the Platform Engineer position at Bramble Post".
- "At <project>" sentences (made-up fixture names): "At Finch Classifier, I applied supervised fine-tuning ...", "In my role at Campus Queue, a Java application ...", "Similarly, at Finch Classifier, I used fine-tuning ...". Finch Classifier 7 times, Campus Queue 2 times.

## Implementation (2026-12-11)

```mermaid
flowchart LR
    D1[D1 workplace before project name] --> K[kind project_as_workplace]
    D2[D2 role word before at/for] --> S[Skip target false alarm]
    K --> D3[D3 critique line]
    K --> D4[D4 repair prompt line]
```

- D1: `_workplace_phrase_before_project` and `kind: project_as_workplace` in `flag_project_employer_misattribution`.
- D2: `_TARGET_ROLE_BEFORE_AT_FOR` skips the target-company rule for job-application lines.
- D3 and D4: critique and repair prompt updated per `handoff.md`.
- Red tests failed first on 8 cases (detector table, critique, repair prompt).
- No frontend change; empty `employer` already renders in the proofread panel.

### Rule results (agent)

| Dataset | | micro.recall | clean_false_positive_rate | sentence.false_negatives |
|---|---|---:|---:|---:|
| default | main | 0.9706 | 1.0 | 25.0 |
| default | branch | 0.9706 | 1.0 | 25.0 |
| holdout | main | 1.0 | 0.9091 | 3.0 |
| holdout | branch | 1.0 | 0.9091 | 3.0 |

| Check | Result |
|---|---|
| black, ruff | pass |
| mypy gate | 0 new errors |
| pytest | 2874 passed |
| `test_project_employer_attribution` + `test_misattribution_rewrite` | 51 passed |

Reviewer-only (not run here): rescore 780 letters, repair replay on 9 workplace letters, one live paste.

## Reviewer results (2026-12-11)

```mermaid
flowchart LR
    L[780 saved letters] --> O[Old detector, main 1b40f80]
    L --> N[New detector, branch]
    O --> C[Compare findings]
    N --> C
    N --> W[9 letters with at project]
    W --> R[Rewrite, then repair if still flagged, 3 samples]
    R --> V[Validate final letter]
```

The reviewer ran the backend checks again on the branch: black and ruff pass, mypy gate 177 known and 0 new, pytest 2874 passed.

### Rescore (no model calls)

| Rule | Result | Pass |
|---|---|---|
| (a) the 9 "at <project>" sentences are flagged | 9 of 9 (kind `project_as_workplace`) | yes |
| (b) target findings with a role word before "at" or "for" | old 4, new 0 | yes |
| (c) other old findings are kept | 92 of 92 kept, 0 lost | yes |

- Old: 96 findings in 73 letters. New: 102 findings in 79 letters.
- The new detector adds 10 findings, all `project_as_workplace`. Nine are rule (a). The tenth is "my work at **Finch Classifier**", which is also correct (the baseline scan did not see the bold markers).
- Correction to the baseline: only 4 of the 9 target-company findings have a role word before "at" or "for". The other 5 stay (for example "systems like those used at Fieldnote ..."). They are a different false-alarm pattern and are not in the scope of this task.

### Repair replay (qwen2.5:7b, branch code)

Each try starts from the saved letter, runs the grounding rewrite with the branch critique, then the paragraph repair if the finding is still there.

| Rule | Result | Limit | Pass |
|---|---|---|---|
| (1) tries with no misattribution finding | 27 of 27 (100%) | at least 70% | yes |
| (2) tries with a new hard-fail issue | 0 of 27 (0%) | at most 10% | yes |

- Every input letter was flagged with `project_as_workplace` by the branch validator. The repair step ran in 3 tries; the rewrite alone fixed the other 24.
- All 27 rewrites changed the letter. Most project sentences now read "in my <project> project" or "on my <project> project".
- Observation, not a rule: in 1 of 27 tries the final letter does not name the flagged project (one Finch Classifier try). The letter is clean, but the project content is lost. (Corrected 2026-12-11: the first count said 7 of 27, because the scratch check chose the project by a name search, and the two Campus Queue letters also name Finch Classifier. The recount uses the project of each finding.)

## Live check (2026-12-11)

```mermaid
flowchart LR
    G[User generates one letter on main] --> P[Proofread panel, Copy results]
    P --> Q{Project written as a workplace?}
    Q -- no --> OK[Pass: nothing to flag]
    Q -- yes --> F[Must be flagged]
```

- Report: "Ready to send", score 91. No misattribution finding and no target-company finding.
- The one referenced profile project is introduced as "My project, <project>", in its own paragraph with no employer. The letter has no "at <project>" wording.
- A sentence names a project at the employer ("In my role as ... at <employer>, I led a project called ..."). The user confirmed that this project was assigned work at that employer, so it is correctly not flagged.
- The application line ("I apply for the ... role") has no "role at <company>" wording, so the role-word fix was not seen live.
- Out of scope, seen in the report: a scope-inflation flag for "led a project", 3 soft ungrounded sentences, and the company name in lower case.
- Result: passed, because the letter has no project written as a workplace.

## Attempted Approaches
- None before 2026-12-11.

## Blockers / Questions
- None.
