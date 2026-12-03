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
