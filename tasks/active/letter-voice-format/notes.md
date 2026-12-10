# Scratchpad & Notes

## Observations
- 2026-12-07: the live check for misattribution-rewrite found two other defects in letters: third-person voice and section labels. In the second live letter, the grounding rewrite moved the personal project out of the employer paragraph, so the misattribution repair did not run.
- The critique quoted a first-draft sentence that began with "**Concrete Hook:**". The sentence splitter keeps a label line with the next sentence.
- Baseline counts come from the saved drafts in `~/scratch/misattribution/a2/armA` and `armC` (scratch script `voice_rates.py`; the third-person count looks for the candidate's first name or "the candidate" before the sign-off).

## Attempted Approaches
-

## Blockers / Questions
-

## Results (2026-12-07)
Branch `task/letter-voice-format`. Scratch files: `~/scratch/voice/tool/measure3.py`, output in `~/scratch/voice/out/`.

| Measure (130 drafts) | Arm A (`main`) | Arm B (branch) | Rule for arm B |
|---|---:|---:|---|
| Drafts in the third person (scratch rule) | 29 | 4 | none |
| Final letters in the third person (scratch rule) | 28 | 3 | at most 4: passed |
| Final letters with a label line or `**` | 5 | 0 | 0: passed |
| Drafts with another hard-fail issue | 93 | 93 | at most 76.5%: passed |
| Final letters with any hard-fail issue | 15 | 22 | at most 15: failed |

- Final hard-fail issues, arm A: misattribution 11, unsupported overclaim 3, analogical claim 2, fabricated technology 1.
- Final hard-fail issues, arm B: misattribution 10, unsupported overclaim 6, third-person voice 5, analogical claim 3, fabricated experience 1.
- Arm A has no voice check, so its count cannot include third-person voice.
- The voice check flagged 5 final letters. 1 is a real third-person letter. 4 are false alarms:
  - 3 contact lines after the sign-off ("<name> <email>" and "<name> Email: <email>"); the sign-off pattern did not end the body there;
  - 1 sentence "I am <name> with a background in ..."; "I am <name>" is first person, like "My name is".
- No tuning was done after the run.

## Attempt 2 results (2026-12-07)
Commit fcede29. Output in `~/scratch/voice/out/armB2`. Backend checks: black, ruff, mypy gate (177 known, 0 new), pytest 2823 passed.

| Measure (130 drafts) | Arm A (`main`) | Arm B | Arm B2 (attempt 2) | Rule for arm B2 |
|---|---:|---:|---:|---|
| Drafts in the third person (scratch rule) | 29 | 4 | 6 | none |
| Final letters in the third person (scratch rule) | 28 | 3 | 5 | at most 4: failed |
| Final letters with a label line or `**` | 0 | 0 | 0 | 0: passed |
| Drafts with another hard-fail issue | 93 | 93 | 76 | at most 99: passed |
| Final letters with any hard-fail issue | 15 | 22 | 19 | at most 15: failed |

- Final hard-fail issues, arm B2: misattribution 12, unsupported overclaim 5, inconsistent metric 1, third-person voice 1, fabricated experience 1. Arm A: misattribution 11, unsupported overclaim 3, analogical claim 2, fabricated technology 1.
- The scratch third-person rule counted 5 final letters. The validator flags 1 of them. The scratch rule also matches the first name in an email address ("sofia.reyes@...") and in a closing name line with no sign-off. It is the rule that was fixed before the run, so the result stays "failed".
- Drafts with another hard-fail issue went from 93 to 76 with the same writer prompt. One run of 130 drafts has a large spread, so the difference of 4 final letters to arm A can be noise.
- No tuning was done after the run.

## Attempt 3 results (2026-12-10)
Arm A is `main` (d0755d6). Arm B is this branch (ab9393e code). 3 runs per arm, 130 drafts each, order A, B, A, B, A, B. Scratch files: `~/scratch/voice/a3/` (`measure4.py`, `rescore4.py`, `run_all.sh`), output in `~/scratch/voice/a3/out/`.

```mermaid
flowchart LR
    A[git archive of each arm] --> R[3 runs per arm, 130 drafts each]
    R --> S[Scratch third-person rule and labels]
    R --> V[Final letters scored with the arm B validator]
    S --> J[Rules 1 to 3]
    V --> K[Rule 4]
```

| Measure (per run of 130) | Arm A runs | Arm A mean (min to max) | Arm B runs | Arm B mean (min to max) | Rule | Result |
|---|---|---:|---|---:|---|---|
| Final letters in the third person (scratch rule) | 17, 24, 18 | 19.7 (17 to 24) | 4, 5, 1 | 3.3 (1 to 5) | (1) arm B mean at most 4 | passed |
| Final letters with a label line or `**` | 5, 4, 5 | 4.7 (4 to 5) | 0, 0, 0 | 0 (0 to 0) | (2) 0 in each arm B run | passed |
| Drafts with another hard-fail issue | 86, 88, 95 | 89.7 (86 to 95) | 87, 84, 92 | 87.7 (84 to 92) | (3) arm B mean at most 94.7 | passed |
| Final letters with any hard-fail issue (arm B validator) | 25, 28, 29 | 27.3 (25 to 29) | 13, 25, 23 | 20.3 (13 to 25) | (4) arm B mean at most 27.3 | passed |
| Drafts in the third person (scratch rule) | 17, 24, 17 | 19.3 (17 to 24) | 4, 2, 0 | 2.0 (0 to 4) | none | |

- Final hard-fail issues summed over 3 runs (arm B validator):
  - arm A: misattribution 34, third-person voice 27, unsupported overclaim 16, analogical claim 8, fabricated experience 4, unfilled placeholder 1;
  - arm B: misattribution 39, unsupported overclaim 10, analogical claim 7, third-person voice 6, fabricated experience 4, unfilled placeholder 2.
- Misattribution is the largest issue in both arms, at about the same level. It is not part of this task.
- The first A3 run stalled on 2026-12-09: the host was low on memory, each Ollama request timed out after 120 s, and the script wrote the fallback letter. That output was set aside (`out/A3_bad_timeouts`). A3 and B3 ran again on 2026-12-10 with the same code and script, after a WSL restart.
- No tuning was done after the run.
\n
## User check (2026-12-11)
The app ran with the branch backend (a `git archive` copy of this branch) and the `main` frontend. The user generated one letter and pasted the "Copy results" output. The letter text is not copied here.

- Voice: all sentences about the applicant are in the first person. The letter does not use the applicant's name. Passed.
- Labels: no label line and no `**`. Passed.
- Proofread report: status "Ready to send", score 90 of 100, 279 words, 7 paragraphs. Issues: "Missing Job Title" and one soft ungrounded sentence.
- Seen, but not part of this task:
  - the letter does not name the role (the checklist shows "Role mentioned: No");
  - the company name is in lower case;
  - one sentence puts a project after "at", as if the project is an employer. The misattribution check did not flag it. This is the misattribution issue in the attempt 3 results.
- The `main` frontend does not have the three frontend lines of this branch (the label for the new voice issue). The letter did not get that issue, so the report was not affected.
