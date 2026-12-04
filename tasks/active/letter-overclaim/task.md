# Task: Letter Overclaim Triggers the Rewrite

## Goal
A cover letter must not reach the user with a capability claim that the CV does not support, such as "deploying models into production" when the CV has no deployment or production work. Today the validator finds these sentences but only takes points off. After this task, such a sentence triggers the grounding rewrite, and the letter is marked reject if the claim survives the rewrite.

## Context (2026-12-04)
- `flag_ungrounded_sentences` (`apps/backend-py/src/generation/cover_letter_grounding.py`, about line 3299) already flags a sentence that has a word from `_OVERCLAIM_TOKENS` (line 107: deployed, deployment, production, launched, shipped, shipping, scaled, scaling, proven, delivering, delivered) when that word is not in the grounding corpus. The corpus is the CV bullets plus the job title and company (`cover_letter_validator.py`, `validate`, the `grounding_terms` list). Job description words do not ground these words.
- `_is_hard_ungrounded` (line 3417) separates these "hard" sentences from soft low-overlap sentences, but only for the score penalty (`_PENALTY_HARD_UNGROUNDED = 10`).
- Both kinds produce one issue, `UNGROUNDED_CLAIMS`. That issue is not in `HARD_FAIL_ISSUES` (`cover_letter_validator.py`, line 83), so `cover_letter_service.py` (line 415) does not run the grounding rewrite, and `src/pipeline/stages.py` (line 148) saves the letter.
- Example: the demo letter (`apps/frontend-ts/src/demo/seed/letter.json`) has the sentence "... I gained valuable experience preparing data pipelines and deploying models into production ...". The validation found it (`hard_ungrounded: 1`), and the letter still got `approve` with score 94.
- `deploying` is not in `_OVERCLAIM_TOKENS`; only `production` caught that sentence. `significant_words` does no stemming.
- The writer prompt already forbids these words (`cover_letter_writer.py`, rule 10, about line 63, and the same rule in the second rule set, about line 143). The model does not always obey it.
- Measurement: the grounding suite (`python main.py eval grounding`) keeps only `GROUNDING_LABELS` (`src/evaluation/suites/grounding.py`, `predict_issues`), so a new issue does not change its numbers unless it is added to the labels. The writer suite (`python main.py eval writer`, `src/evaluation/suites/writer.py`) writes letters and checks them with `CHECKS`, but it does not run the grounding rewrite.

```mermaid
flowchart TD
    W[Writer: first letter] --> V[Validator]
    V --> U{Sentence with an overclaim word not on the CV?}
    U -- no --> S[Soft findings: score only]
    U -- yes --> H[New issue: unsupported_overclaim, hard fail]
    H --> R[Grounding rewrite with the sentence and words named]
    R --> V2[Validator again]
    V2 --> K{Claim still there?}
    K -- no --> OK[Letter kept]
    K -- yes --> X[Recommendation reject; pipeline marks needs_review]
```

## Plan (fixed before code)
| Part | Change |
|---|---|
| O1 | New issue `CoverLetterIssue.UNSUPPORTED_OVERCLAIM = "unsupported_overclaim"`. The validator adds it when at least one flagged ungrounded sentence has an overclaim word that is not in the grounding corpus. Keep `UNGROUNDED_CLAIMS` as it is for all flagged sentences, so the grounding suite numbers do not change. Add the details field `unsupported_overclaims`: a list of `{"sentence": str, "words": list[str]}`. Prefer a small helper next to `_is_hard_ungrounded` that returns the words, over a second copy of the overlap logic. |
| O2 | Add `UNSUPPORTED_OVERCLAIM` to `HARD_FAIL_ISSUES`. `build_grounding_rewrite_critique` names each sentence and its words, and tells the writer to delete the claim or restate only what the CV says. |
| O3 | Add the missing word forms to `_OVERCLAIM_TOKENS`: `deploy`, `deploys`, `deploying`, `deployments`, `launching`, `productionized`, `productionised`. Do not add `launch` or `ship` (common in other senses). A plan or interest sentence ("I want to learn to deploy models") must stay skipped by `_is_skippable_non_claim`. |
| O4 | Frontend: add `"unsupported_overclaim"` to the issue type union in `apps/frontend-ts/src/lib/types/api.ts` (about line 321), and to any label map that shows issue names. The proofread panel (`cover-letter-validation.tsx`) shows the new issue with a plain label, for example "Claim not on your CV". |
| O5 | Writer suite: add `"unsupported_overclaim"` to `CHECKS`, so its rate is in the report. |
| O6 | Measure before and after (see Acceptance Criteria). The rewrite measure uses a script that is not committed (the writer suite does not run the rewrite; do not change that). |
| O7 | `CHANGELOG.md`: one line under Unreleased. |

Out of scope: the soft low-overlap findings (they stay score-only), the analogical-claim check, the writer prompt rules, the demo seed letter (a rebuild is a separate task), and the grounding labels.

## Acceptance Criteria
- [ ] Red tests first, with made-up profiles (Acme Securities, Project Atlas): a sentence with "deploying models into production" and a CV without those words gives `unsupported_overclaim`; the same sentence with a CV that says "deployed the model to production" does not; a job titled "Deployment Engineer" grounds "deployment"; a plan sentence ("I hope to learn how to deploy models") does not; the critique names the sentence and the words; the issue is in `HARD_FAIL_ISSUES`.
- [ ] The demo letter text from `letter.json`, validated with the demo profile, now gives `unsupported_overclaim` and recommendation `reject` (unit test, no LLM).
- [ ] Grounding suite: `python main.py eval grounding` and `python main.py eval grounding --dataset tests/fixtures/eval/grounding_holdout` (from `apps/backend-py`) give the same metrics before and after. Record both.
- [ ] Writer suite, `qwen2.5:7b`, `--samples 1`: record the share of written letters (first drafts, before any rewrite) that have an unsupported overclaim.
- [ ] Rewrite measure: for each first-draft letter with an unsupported overclaim, run `CoverLetterWriter.rewrite` once with `build_grounding_rewrite_critique`, then validate again. Report how many letters the rewrite cleared, how many still have the claim, and how many got a new hard-fail issue. Rule fixed before the run: at least 70% cleared, and new hard-fail issues in no more than 10% of rewritten letters. If the rule fails, report the numbers and stop; do not tune the rule after the run.
- [ ] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest. Frontend checks pass: eslint, `tsc --noEmit`, vitest, prettier.
- [ ] The user generates one letter for a real job after apply and checks the proofread panel.

## Status
`ready`
