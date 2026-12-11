# Task: Demo Scraped-Today Dates Follow the Visitor

## Goal

Set `scraped_today` in the demo handlers from `scraped_at` compared with the visitor's local date.

## Acceptance Criteria

- Vitest tests use a fixed clock.
- The same local date gives `scraped_today: true`.
- A later local date gives `scraped_today: false`.
- The Jobs page shows an empty-state line when the Scraped today switch has no matches.
- ESLint, TypeScript, Vitest, Prettier, `check:no-demo`, and the demo build pass.
- A CHANGELOG line is added under Unreleased.

```mermaid
flowchart LR
  S[Seed jobs] --> H[Demo handlers]
  H --> D[Compare scraped_at with visitor date]
  D --> J[Jobs page badges and switch]
  J --> E[Honest empty state]
```

## Status
`done` (2026-12-11, closed by the user; commit 253761a is on `origin/main`, and the agent report in notes.md lists the checks that passed)
