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
