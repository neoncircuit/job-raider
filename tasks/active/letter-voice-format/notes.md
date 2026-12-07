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
