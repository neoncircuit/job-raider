# Task: Radar Brand Mark

## Goal
Replace the R-with-chevron brand mark with the radar logo in the dashboard, the browser icon, the public demo and the README, so the repo, the demo and the interview deck share one mark. The theme stays raid red; only the mark changes.

## Context (2026-12-04)
- The user chose the radar logo: a sweep from the centre, three rings, and three blips that grow toward the outer ring. The growing blips stand for raid depth: the deeper the sweep, the bigger the find. The name comes from The Raid: Redemption and raid runs in Old School RuneScape.
- The two SVG files in `assets/` are final. Do not redraw them or change their colours.
  - `logo.svg`: full logo, 256 x 256 viewBox, three rings. For 48 px and larger.
  - `icon-small.svg`: one ring, thicker strokes, for 16 to 47 px (favicon, sidebar).
- Colours in both files: tile `#14181F`, rings `#8A9099`, sweep and blips `#E5535E`, centre `#F4F1EA`. The red is lighter than the theme `--primary` (`#c5303e`) on purpose: it holds a 4.86:1 contrast on the dark tile. The tile has its own background, so one file works on GitHub light and dark and in both dashboard themes.
- Current mark: `apps/frontend-ts/src/components/layout/BrandMark.tsx` (a `bg-primary` square with a white R and chevron). It is used by `BrandLockup.tsx` (sidebar and mobile nav) and `src/app/dashboard/page.tsx` (size 36).
- `globals.css` lines 1296 to 1338: the cinematic mode pulses `.brand-mark` and nudges `.brand-mark-chevron`, with reduced-motion rules.
- Browser icon: `apps/frontend-ts/src/app/icon.svg` (the red R) and `src/app/favicon.ico`. The demo build uses `NEXT_PUBLIC_BASE_PATH`.
- README starts with `# Job Raider`, then the summary, the demo link and `docs/assets/demo.gif`.

```mermaid
flowchart LR
    A[assets: logo.svg, icon-small.svg] --> B[docs/assets: logo files]
    A --> C[BrandMark.tsx: radar SVG inline]
    A --> D[app/icon.svg and favicon.ico]
    B --> E[README header]
    C --> F[Sidebar, mobile nav, dashboard]
    D --> G[Browser tab: app and demo]
    C --> H[globals.css: sweep nudge replaces chevron nudge]
```

## Plan (fixed before code)
| Part | Change |
|---|---|
| B1 | Copy both SVGs to `docs/assets/logo.svg` and `docs/assets/icon-small.svg`, unchanged. |
| B2 | README: a centred logo above the title: `<p align="center"><img src="docs/assets/logo.svg" width="112" alt="Job Raider logo"></p>`, then `# Job Raider` as now. No other README change. |
| B3 | `BrandMark.tsx`: draw the radar inline as React SVG: `icon-small.svg` when `size` is under 48, `logo.svg` at 48 or more. Keep the props, `aria-hidden`, and the `brand-mark` class on the outer element. Remove the `bg-primary text-primary-foreground` square: the tile is part of the SVG. Corner radius from the SVG (`rx` 56 of 256), not `var(--radius)`. Give the outer element the same radius (`21.875%`), so the cinematic pulse shadow follows the tile corners. Put the class `brand-mark-sweep` on the sweep line and wedge group. Update the docstring. |
| B4 | `globals.css`: rename `.brand-mark-chevron` to `.brand-mark-sweep` in the cinematic and reduced-motion rules. Keep `brandChevronNudge` behaviour (opacity 0.85 to 1) and rename it `brandSweepNudge`. The pulse box-shadow stays. |
| B5 | Replace `src/app/icon.svg` with `icon-small.svg`. Regenerate `src/app/favicon.ico` from `icon-small.svg` with 16, 32 and 48 px images. Render the PNGs with a real SVG renderer, then pack the ICO with Pillow (it is in `apps/backend-py/.venv`). See "Icon rendering" in `handoff.md`: ImageMagick is not allowed, and local Chromium does not start yet. Do not add a new npm or Python dependency to the repo for this. |
| B6 | Add `src/app/apple-icon.png`, 180 x 180, rendered from `logo.svg`. |
| B7 | `CHANGELOG.md`: one line under Unreleased. |

Out of scope: the theme colours, the tagline "Automated Pipeline", the unused Next.js starter SVGs in `public/`, the demo seed.

## Acceptance Criteria
- [x] The sidebar, the mobile nav and the dashboard header show the radar; no R mark remains (`grep -rn "Geometric J stem\|Raid chevron" apps/frontend-ts/src` finds nothing). Result (2026-12-11): the grep finds nothing.
- [x] Cinematic mode nudges the sweep; reduced motion turns it off (check both by hand or in a component test). Result: `brand-mark.test.tsx` checks the sweep marker for cinematic motion; `globals.css` turns the sweep off when reduced motion is on.
- [ ] The browser tab shows the radar in the dev server and in the demo build served under its base path (`/job-raider/`). Not checked by hand.
- [ ] Rendered at 16, 32 and 256 px: the sweep and the large blip are visible at 16 px. Save the three PNGs in `~/scratch/brand-radar/` (outside the repo) and name their paths in the report. Not done: no PNGs in `~/scratch/brand-radar/`.
- [ ] README renders the centred logo on GitHub (check the file view after push, light and dark). Not checked by hand; `README.md` has the centred logo line.
- [x] Frontend checks pass: eslint, tsc, prettier, vitest, build; demo build; Playwright demo suite in CI. Update any test or snapshot that asserts the old mark, and say which in the report. Result: CI passed on `main` (ae648ce), with the demo E2E suite and the frontend build.

## Status
`done` (2026-12-11, closed by the user; three hand checks were not done: browser tab, size PNGs, README view on GitHub)
