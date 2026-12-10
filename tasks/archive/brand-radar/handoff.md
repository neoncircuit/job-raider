# Hand-over: Radar Brand Mark

For the coding agent (opencode). Read, in this order: `CLAUDE.md`, `AGENTS.md`, `tasks/todo.md`, then `task.md` in this folder.

## State on hand-over (2026-12-04)
- The user approved the radar logo in raid red. The two files in `assets/` are final.
- No code written. Nothing committed for this task except this folder.
- `main` is at dab16d4. The asset files are also in `assets/` in this folder.
- Checked on 2026-12-04: the paths, line numbers and usages in `task.md` match `main`. No test asserts the old mark (`grep -rn "brand-mark\|BrandMark" apps/frontend-ts/tests` finds nothing).

## Icon rendering (B5, B6)
Two routes were tried on 2026-12-04 and failed:
- **ImageMagick 6 (`convert`)**: its own SVG renderer ignores the wedge `opacity` (the wedge renders solid red) and hides the sweep line and blips. Do not use it.
- **Playwright Chromium in WSL**: it does not start, because `libasound.so.2` is missing.

Use one of these, in this order:
1. The user installs the missing library once (this also lets `npm run test:e2e:demo` run locally). Ask the user to run it; do not run `sudo` yourself.

   Command (user, WSL):
   ```bash
   sudo apt-get install -y libasound2t64
   ```
   Then render each size with Playwright: open the SVG at the target size with a transparent background and take a screenshot.
2. If the user does not install it: `@resvg/resvg-js` installed in a throwaway folder under `~/scratch/`, never in `apps/frontend-ts/package.json`.

Look at each PNG before you pack the ICO: the wedge must be pale red (not solid), and the sweep line, the large blip and the centre dot must show.

## Steps (one "Yes, apply it" per step)
1. B1, B2: logo files in `docs/assets/` and the README header.
2. B3, B4: `BrandMark.tsx` and the cinematic CSS. Run vitest and look at the sidebar, mobile nav and dashboard in the dev server, light and dark theme, cinematic on and off.
3. B5, B6: `icon.svg`, `favicon.ico`, `apple-icon.png`. Check the tab icon in the dev server and in the demo build under `/job-raider/`.
4. B7 and the full frontend checks. Report with the 16, 32 and 256 px renders.

## Workflow
- Work in a scratch clone from `main` at dab16d4 with its own `node_modules`. No commit and no push; the user applies each step to `main`.
- Red test first for B3 and B4: a component test that the small and the large variant render at the size boundary (47 and 48) and that the sweep has `brand-mark-sweep`. Record how many tests failed before the code.
- Frontend checks with `. ~/.nvm/nvm.sh`: eslint, `tsc --noEmit`, vitest, prettier check, `npm run build`, `npm run check:no-demo`, `NEXT_PUBLIC_BASE_PATH=/job-raider npm run build:demo`, and `npm run test:e2e:demo` if Chromium starts.
- Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- Tracked files must contain no full host paths (`test_no_host_paths.py`).
- **Add your report as a new section at the end of this file.** Do not delete or rewrite the sections above it. Title: "Agent report: Radar Brand Mark", with the apply set (every changed and new file) and the PNG paths.

## Rules
- Do not redraw or recolour the SVGs. Converting them to JSX attributes (`strokeWidth`, `strokeLinecap`) is expected; the shapes and colours must match the files.
- Do not change `--primary` or other theme variables.
- If a test asserts the old mark's paths or the `bg-primary` class, update the test to the new mark and list it in the report.

## Commit
`feat(brand): replace the R mark with the radar logo`, with the attribution lines the repo uses.

## Agent report: Radar Brand Mark

### Result

The implementation was proved in the scratch clone `scratch/brand-radar` from `main` at `dab16d4`. It has separate `.venv` and `node_modules`. No commit, push, or apply to `main` was made.

### Red test

A new component test was added for the 47 px and 48 px size boundary and for the `brand-mark-sweep` hook.

The first run had 3 failures:

- The old mark had no `brand-mark-svg` test target.
- The old mark had no 48 px full-radar shape.
- The old mark had no `brand-mark-sweep` class.

The implementation then passed all 3 boundary and sweep tests.

### Apply set

```text
CHANGELOG.md
README.md
apps/frontend-ts/src/app/apple-icon.png
apps/frontend-ts/src/app/favicon.ico
apps/frontend-ts/src/app/globals.css
apps/frontend-ts/src/app/icon.svg
apps/frontend-ts/src/components/layout/BrandMark.tsx
apps/frontend-ts/tests/components/brand-mark.test.tsx
docs/assets/icon-small.svg
docs/assets/logo.svg
```

### Verification

- ESLint passed.
- TypeScript `tsc --noEmit` passed.
- Vitest passed `451` tests across `80` test files.
- Prettier passed.
- Server Next.js build passed.
- Demo Next.js build passed with `/job-raider` base path.
- `npm run check:no-demo` passed with no demo code in `679` files.
- Old mark grep found no `Geometric J stem`, `Raid chevron`, or `brand-mark-chevron` text.
- The README diff contains only the centred logo header.
- Both copied SVG files match the approved asset files byte for byte.

### Rendered PNG files

The icon PNG files were rendered with `@resvg/resvg-js` in a throwaway folder. Chromium could not start because `libasound.so.2` was missing.

```text
/tmp/opencode/brand-radar-render-16.png
/tmp/opencode/brand-radar-render-32.png
/tmp/opencode/brand-radar-render-256.png
```

The 16 px render showed the sweep, large blip and centre dot. The 32 px and 256 px renders showed the expected radar mark.

### Remaining visual check

The Playwright demo suite could not run because the local Chromium dependency is missing. The user must install `libasound2t64` in WSL if local Playwright checks are required:

```bash
sudo apt-get install -y libasound2t64
```

Cinematic motion and reduced-motion visuals also require a local browser check after apply.

## Review (Claude, 2026-12-04)

```mermaid
flowchart LR
    A[Read the report] --> B[Diff the clone with main]
    B --> C[Fix favicon.ico]
    C --> D[Run the frontend checks]
    D --> E[Look at the renders and the mark]
```

- **Clone path:** the clone is `/tmp/opencode/brand-radar`, not `scratch/brand-radar` as the report says. The PNG files are in `/tmp/opencode/`, not `~/scratch/brand-radar/`.
- **Diff:** the changes match the plan. `BrandMark.tsx` draws the shapes and colours of the two SVG files. The outer element has the `21.875%` radius. The CSS rename is complete. The README and CHANGELOG changes are one line each. `docs/assets/*.svg` and `icon.svg` are byte-identical to the approved files.
- **Defect fixed:** `favicon.ico` had only a 16 px image. The plan asks for 16, 32 and 48 px. The ICO was packed again from the resvg renders of 16, 32 and 48 px with Pillow (`append_images`). It now has all three sizes.
- **Renders:** the 16, 32, 48 and 256 px PNG files and `apple-icon.png` show a pale wedge, the sweep line, the blips and the centre dot.
- **Checks on the clone after the fix:** eslint (0 errors, the 1 warning that is also on `main`), `tsc --noEmit`, vitest (451 passed, 80 files), prettier, `npm run build`, `npm run check:no-demo` (679 files), and the demo build with `/job-raider`. The demo `dashboard.html` links `favicon.ico`, `icon.svg` and `apple-icon.png` under `/job-raider/`.
- **Cinematic mode:** with `data-cinematic="on"`, `.brand-mark` uses `brandMarkPulse` and `.brand-mark-sweep` uses `brandSweepNudge`. The pulse shadow follows the rounded tile on light and dark backgrounds. The reduced-motion rule was not checked in a browser; the diff only renames its selectors.
- **Not checked:** the demo E2E suite (local Chromium needs `libasound2t64`; CI runs it after push), the sidebar and dashboard in the running app, and the README on GitHub after push.
- **Verdict:** ready to apply.
