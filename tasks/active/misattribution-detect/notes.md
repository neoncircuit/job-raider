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

## Attempted Approaches
- None yet.

## Blockers / Questions
- None.
