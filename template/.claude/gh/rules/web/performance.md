# Rule pack: web performance budgets

For web UI components. Uses Core Web Vitals as defined by web.dev (thresholds as of 2024: LCP,
INP, CLS; https://web.dev/articles/vitals), not fetched at run time. When `stages.load = yes`
for a web component, this pack is what "load" means (the profile's *Quality keys meaning*).

## Rules
1. **Budgets are numbers in the specs** (perf requirements from shape): at the 75th
   percentile, LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 unless the specs set others; a JS budget
   per route (e.g. ≤ 170 KB compressed for the initial route).
2. **Code splitting by route**; heavy libraries loaded on demand.
3. **Images**: modern formats, explicit width and height (no layout shift), lazy below the
   fold, responsive `srcset`.
4. **Fonts**: `font-display: swap` or `optional`, subset, preloaded when critical.
5. **No layout shift from late content**: space reserved for ads, embeds, banners, skeletons.
6. **Long tasks**: nothing on the main thread over 50 ms in key interactions; heavy work in a
   web worker or on the server.
7. Lists of more than a few hundred rows are virtualised or paginated.
8. A new dependency's size impact is shown when it is proposed (bundlephobia or the bundler's
   report).

## Required tests
- `RT:web/performance/bundle-budget` — the bundler's size check fails the build when a route
  exceeds its budget (size-limit, bundlesize, or the bundler's `performance.maxAssetSize`).
- `RT:web/performance/web-vitals-lab` — Lighthouse CI (or Playwright with the web-vitals
  library) on the key screens meets the LCP, CLS and TBT/INP budgets on the agreed throttling
  profile.

## Tooling
- size-limit or the bundler's budget setting in `make -f .claude/gh/gh.mk lint` or `make -f .claude/gh/gh.mk build`.
- Lighthouse CI (`lhci autorun`) with assertions in `make -f .claude/gh/gh.mk loadtests` when `stages.load = yes`.
- Rules 2–7: review only.

## Review checklist
- Bundle report shows no new large dependency without approval.
- Images have dimensions; no layout shift from late content.
- No synchronous heavy work in event handlers.
