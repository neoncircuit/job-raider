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
- None before 2026-12-11.

## Blockers / Questions
- None.
