# Notes: Senior Titles Stay Out of Fresh Graduate Results

```mermaid
flowchart LR
    B[Brief 2026-12-13] --> A[Attempt by Cursor or opencode]
    A --> R[Review and rescore check]
    R --> L[Live digest check]
```

## Findings (2026-12-13, brief)
- Source: the n8n digest of 2026-12-12 (fresh graduate mode on in the workflow Settings). First job "Staff/Principal Full-Stack AI Engineer", score 91. "Senior/Staff Staff AI Engineer, SMAI Enablement", score 78.
- The MyCareersFuture API gives both jobs `positionLevels` "Junior Executive" and `minimumYearsExperience` 5. A plain "Full Stack Developer" job in the same digest has "Professional" and 3.
- "Junior Executive" maps to Entry Level (scoring-calibration C2). `is_senior_role()` reads the title only for no level or Mid Level (C1b), so a stated Entry Level wins over "Staff" and "Principal".
- The years cap reads only years written in the posting text (project-scoring change F), so the form field value 5 does not cap these jobs.
- Earlier decisions to keep: "Lead Generation Analyst" at Entry Level is not capped; Mid Level jobs stay in fresh graduate results (2026-11-16).
- Known edge, not in scope: "Staff Accountant" is an entry title in some countries; with this change, an Entry Level "Staff Accountant" is capped. The rescore title list shows if this occurs in the saved jobs.

## Blockers / Questions
- None.
