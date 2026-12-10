# Notes: proofread-false-alarms

## Observations
- 2026-12-05: live letter: a sentence about the company ("you are pioneering ... help analysts deliver ...") was flagged as "Claim not on your CV" (deliver) and as weak overlap.
- 2026-12-05: live letter: the role was named two times, but "Missing Job Title" appeared. The title check is an exact substring match and costs 20 content points.

## Attempted Approaches
- None yet.

## Blockers / Questions
- The live letter check is still open. The user generates one letter and pastes the "Copy results" output.

## Review
The branch is `task/proofread-false-alarms`. The code is in this checkout. It is not merged and it is not pushed.

```mermaid
flowchart TD
    R[Red tests fail on the old code] --> F[F1 to F5]
    F --> G{Grounding rule on both datasets}
    G -- holds --> B[Black, ruff, mypy gate, full pytest]
    B --> L[Wait for one live letter]
```

### Red tests
`apps/backend-py/tests/unit/test_proofread_false_alarms.py` has 13 tests. Names in the tests are made up (Avery Example, Acme Labs, Project Atlas).

On the unchanged code, 8 tests failed and 5 passed. The failures were the new behaviour: a reader or company sentence with "deliver" stayed flagged, the title variants did not match, and "Acme-Labs" did not match "Acme Labs". The helper imports failed because the helpers did not exist. The 5 passing tests were the cases that must stay flagged: a first-person deploy claim, a percent in a reader sentence, a letter with no role, and a one-word core title.

After F4, all 13 tests passed.

### Grounding suites
The command is the same before and after. Run it from `apps/backend-py`.

Main set command:

```bash
python main.py eval grounding
```

Holdout command:

```bash
python main.py eval grounding --dataset tests/fixtures/eval/grounding_holdout
```

| Dataset | Metric | Before | After |
|---|---|---|---|
| Main set, 65 cases | micro.precision | 0.6535 | 0.6535 |
| Main set, 65 cases | micro.recall | 0.9706 | 0.9706 |
| Main set, 65 cases | clean_false_positive_rate | 1.0 | 1.0 |
| Main set, 65 cases | sentence.false_negatives | 25 | 25 |
| Holdout, 23 cases | micro.precision | 0.6111 | 0.6111 |
| Holdout, 23 cases | micro.recall | 1.0 | 1.0 |
| Holdout, 23 cases | clean_false_positive_rate | 0.9091 | 0.9091 |
| Holdout, 23 cases | sentence.false_negatives | 3 | 3 |

The fixed rule holds on both datasets. Recall stays the same. Sentence false negatives stay the same. The clean false-positive rate stays the same. No tuning followed the run.

Sentence false positives on the main set fell from 242 to 232. The holdout sentence false positives stayed at 69. `tests/unit/test_grounding_thresholds.py` warns that the main-set pin of 242 can be tightened. The pin file is unchanged.

### Backend checks
- black --check: pass (439 files unchanged)
- ruff check: pass
- mypy gate: pass, 177 known errors, 0 new. The gate also reported that 5 baseline errors are no longer present. The baseline file was not updated.
- full pytest: 2794 passed in 75.02s, with 2 warnings

### Open item
The user still generates one letter and pastes the "Copy results" output. That acceptance item stays open.

## Live check (2026-12-11)
The user generated one letter and pasted the "Copy results" output. The letter text is not copied here.

```mermaid
flowchart TD
    L[Live letter] --> A{Sentence about the company?}
    A -- yes --> A1[Not flagged: passed]
    L --> B{Letter names the role?}
    B -- no --> B1[Missing Job Title is correct; title variants not tested live]
```

- Company sentence: the letter starts with a sentence about the company and its work, with "you" and no first-person word. The report did not flag it as ungrounded or as weak overlap. Passed.
- Role title: the letter does not name the role in any form. "Missing Job Title" is a correct flag, not a false alarm. The title-variant fix was not tested live. The unit tests in the acceptance criteria cover it.
- The only ungrounded sentence in the report is about the applicant ("This showcased my ..."). That flag is expected.
- The user closed the task with this result.
