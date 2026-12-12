# Notes: target-claim-detect

Planned 2026-12-11 from the follow-up of `tasks/archive/misattribution-detect/`.

## Baseline (2026-12-11, detector on main 0163fe7)

```mermaid
flowchart LR
    L[780 saved letters, attempt 3] --> D[Drafts and final letters]
    D --> T[Target findings: 44 distinct sentences]
    T --> R[Read: 0 claims of past work at the target]
    D --> W[Drafts rewritten only for a target finding: 20]
```

- Data: the 6 runs of letter-voice attempt 3 (`~/scratch/voice/a3/out/`, 130 letters each), scored with the detector on main.
- Target findings: 44 distinct sentences, 40 from drafts and 4 from final letters. The list is in `~/scratch/misdetect/target_alarms.jsonl` (scratch, outside the repository; fixture names only).
- All 44 were read. None says that the project was done at or for the target company. The patterns:
  - relevance to the target's work: "directly relevant to the search tasks at Fieldnote Education", "much like the task of reviewing changes before release at Rivermark Credit";
  - the target's needs or values: "an essential aspect of your team's ethos at Cedar Kiln Analytics", "a skill set critical for Glasswater Clinic";
  - future work: "continue developing robust search solutions at Redcedar Mutual", "will help address the dock's label queue issues at Northwind Parcel";
  - a job line that the role-word skip does not cover: "positions me well for the role of Data Platform Engineer at Stonebridge Civic Tech", "your role as an API Engineer at Oaklane Archives";
  - one garbled third-person heading: "Machine Learning Engineer at Rivermark Credit Ilan Okoro implemented ...". The voice check already flags it.
- Drafts: 40 of 780 have a target finding. In 20 of them the target finding is the only hard-fail issue, so the draft got a full model rewrite for a false alarm.

## Correction to the misattribution-detect replay note

The misattribution-detect notes said that 7 of 27 replay tries dropped the project. A recount with the project of each finding gives 1 of 27 (one Finch Classifier try). The first count chose the project by a name search, and the two Campus Queue letters also name Finch Classifier. The archived note is corrected. So the repair does not need a change for this.

## Attempted Approaches
- None before 2026-12-13.

## Review (2026-12-13)

Branch `task/target-claim-detect`. Not merged and not pushed.

```mermaid
flowchart TD
    S[Sentence names a profile project] --> M{"at/for + target company, no role word before it?"}
    M -- no --> Z[No target finding]
    M -- yes --> K[Clause up to at/for]
    K --> Q{Cue word in the clause?}
    Q -- yes --> Z
    Q -- no --> P{"I or we plus a past verb, or a workplace opener?"}
    P -- no --> Z
    P -- yes --> F[Target finding]
```

Changed files:

- `apps/backend-py/src/generation/cover_letter_grounding.py`
- `apps/backend-py/tests/unit/test_project_employer_attribution.py`
- `CHANGELOG.md`

The target-company rule now keeps a finding only when the clause states past work. The employer rules, the intern rule, the paragraph carry, the workplace rule, the critique, the repair, and the frontend are unchanged.

### Tests

Red first: the 7 relevance sentences each returned a target finding. The run stopped after 5 failures. Each failure was that finding.

Green after the change: those 7 sentences return no finding. The 4 past-work sentences stay flagged, with employer Copperline Transit. `test_project_employer_attribution.py`: 49 passed. The existing target tests pass with no change to their expectations.

### Grounding

| Dataset | Tree | micro.precision | micro.recall | clean_false_positive_rate | sentence.false_negatives |
|---|---|---:|---:|---:|---:|
| default | main | 0.6535 | 0.9706 | 1.0 | 25.0 |
| default | branch | 0.6535 | 0.9706 | 1.0 | 25.0 |
| holdout | main | 0.6111 | 1.0 | 0.9091 | 3.0 |
| holdout | branch | 0.6111 | 1.0 | 0.9091 | 3.0 |

Recall did not drop. False negatives did not rise. The clean false-positive rate did not rise.

### Checks

| Check | Result |
|---|---|
| black --check | pass |
| ruff | pass |
| mypy gate | 0 new errors |
| pytest | 2885 passed |

Reviewer work still open: rescore of the 780 letters (`~/scratch/misdetect/target_alarms.jsonl`) and one live paste.

## Reviewer results (2026-12-13)

```mermaid
flowchart LR
    L[780 letters, drafts and finals] --> O[Old detector, main 86b2b9c]
    L --> N[New detector, branch]
    O --> C[Compare findings]
    N --> C
```

The reviewer ran the backend checks again on the branch: black and ruff pass, mypy gate 177 known and 0 new, pytest 2885 passed.

| Rule | Result | Pass |
|---|---|---|
| (a) listed target alarms that still give a target finding | 0 of 44 (limit 2) | yes |
| (b) non-target findings lost | 0 of 698 | yes |
| (c) new target findings | 0 | yes |

- Old: 743 findings over drafts and final letters. New: 707.
- 9 findings are new, and none is a target finding. Each is on a draft sentence that had a target finding before. The sentence is now flagged by the paragraph rule: a profile employer is named earlier in the same paragraph (for example Northstar Ledger). The detector keeps one finding for each sentence, so the target finding hid these before. The fixture review of misattribution-rewrite (attempt 2) judged this paragraph pattern real.


## Live check (2026-12-13)

The user generated one letter with the merged code and pasted the "Copy results" output.

- No misattribution finding of any kind.
- No sentence links a profile project to the target company with "at" or "for". The acceptance criterion allows this ("or the letter has no such sentence").
- The new rule was not seen to fire on a real letter. The reviewer rescore of 780 letters covers the rule.
- Writer issues seen in the letter, not in scope: the opening line starts with "At <company>, I am excited", the job title is not named, and the selected project is not named.

## Closure (2026-12-13)

```mermaid
flowchart LR
    B[Brief e7af79f] --> C[Cursor build]
    C --> R[Reviewer rescore: 0 of 44, 0 of 698 lost, 0 new]
    R --> M[Merge fb42de0]
    M --> P[Push 55a1a42, CI green]
    P --> L[Live check passed]
    L --> A[Archived]
```

All acceptance criteria are met. The task folder moves to `tasks/archive/target-claim-detect/`.

## Blockers / Questions
- None.
