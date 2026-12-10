# Notes: brand-radar

## Observations
- 2026-12-04: three directions drawn (radar, funnel, JR monogram). The user chose the radar. The growing blips were added for the raid inspiration (deeper means bigger encounters).
- First drafts used teal and amber from the interview deck. The dashboard already had a raid-red theme and an R mark, so the logo was recoloured to the theme (red sweep, grey rings) and the deck's accent was changed to the same red. One look across the deck, the demo and the repo.
- Size check: the three-ring logo blurs below about 48 px, so `icon-small.svg` (one ring, thicker strokes) is used for the favicon and the sidebar.

## Attempted Approaches
- None yet.

## Blockers / Questions
- None.

## Closure (2026-12-11)
Commit d20cee3 on `main` replaced the R mark with the radar logo (dashboard mark, browser icons, README header). The user closed the task.

```mermaid
flowchart LR
    C[d20cee3 on main] --> G[Grep: no R mark]
    C --> T[Component test and reduced-motion CSS]
    C --> CI[CI green on ae648ce]
    C --> H[Hand checks not done]
```

- Checked: the grep for the old mark finds nothing; the component test covers the cinematic sweep marker; CI passed on `main` (ae648ce).
- Not checked: the browser tab in the dev server and in the demo build, the 16, 32 and 256 px renders, and the README view on GitHub in light and dark.
