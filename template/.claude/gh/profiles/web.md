# Profile: web

A browser application: SPA, SSR or SSG, alone or as the UI of a fullstack repository.

## When
- The component renders UI in a browser (React, Vue, Svelte, Angular, Solid, plain TS…), with
  or without its own server rendering.
- In a fullstack repository it talks to a `backend` component only through
  `api/openapi.yaml`, with a client **generated** from it (no hand-written request types).
- A server-rendered framework's server code (Next.js route handlers, Nuxt server routes) is
  part of this component. If it owns data and business rules, split it into a `backend`
  component.

## Architecture
Dependencies point inwards: `ui → state → domain`; `platform` implements ports declared inside.

| Layer | Contains | May import |
|---|---|---|
| `domain` | pure business rules shared by screens: value objects, validation, formatting rules, calculations | stdlib only |
| `state` | use cases of the UI: queries and mutations, client state stores, the ports (API client interface, storage, clock, flags) | `domain` |
| `ui` | components, screens, routing, styling; reads state, sends user intents | `state`, `domain`, the design system, approved UI libs |
| `platform` | the generated API client, storage, analytics, error reporting, flag provider; implements the ports | inner layers, approved libs |

Rules:
- **No `fetch` (or axios, or the generated client) in components.** Components call state
  hooks or stores; only `platform` talks to the network.
- Server state (data from the API) lives in the query library's cache, client state (UI-only:
  open dialogs, form drafts) in components or one store; never both for the same data.
- The design system's tokens are the only source of colours, spacing and type; no literal
  colours or pixel values in components.
- The architecture tool (dependency-cruiser, eslint-plugin-boundaries) enforces the table.

## Stack slices
Round 1 is language: TypeScript (strict) by default; plain JavaScript only with a reason. Then,
in this order (skip and say why; show what the framework settles):
1. framework (React, Vue, Svelte, Angular, Solid…) and meta-framework (Next.js, Nuxt,
   SvelteKit, Remix/React Router, Astro, none);
2. rendering: SSR / SPA / SSG / hybrid per route, and where it runs (Node, edge, static
   hosting);
3. state: server state (TanStack Query, SWR, RTK Query, Apollo) vs client state (component
   state, Zustand, Pinia, Redux Toolkit, signals);
4. routing (the framework's router, TanStack Router, React Router);
5. styling and the design system: CSS Modules / Tailwind / CSS-in-JS / vanilla-extract;
   component library or own (Radix, shadcn/ui, MUI, Vuetify); design tokens (Style
   Dictionary, Tokens Studio, Figma variables);
6. forms and validation mirroring the contract (React Hook Form, TanStack Form, VeeValidate;
   Zod / Valibot schemas);
7. API client generated from `api/openapi.yaml` (openapi-typescript + openapi-fetch, orval,
   Kiota, openapi-generator);
8. i18n (i18next / react-intl / vue-i18n / Paraglide; ICU messages; locale formatting with
   `Intl`);
9. test runner (Vitest, Jest);
10. component tests (Testing Library; Storybook interaction tests; Vitest browser mode);
11. E2E (Playwright; Cypress);
12. visual regression (Playwright `toHaveScreenshot`, Storybook + Chromatic / Loki / Lost
    Pixel);
13. accessibility checks (axe-core: `@axe-core/playwright`, vitest-axe; eslint-plugin-jsx-a11y);
14. lint, format, types (ESLint, Prettier or Biome, `tsc --strict`), architecture checks
    (dependency-cruiser, eslint-plugin-boundaries), dependency audit (`npm audit`, osv-scanner);
15. bundler and dev server (Vite, Turbopack/webpack via the framework, Rspack, esbuild);
16. error/crash reporting and analytics (Sentry, OpenTelemetry web, PostHog, Plausible; none);
17. feature flags (none / configuration / OpenFeature web SDK with a provider);
18. hosting and deploy (static CDN, Vercel/Netlify/Cloudflare, a container behind the backend).

## Shape additions
For every change that touches a web component, shape also produces, still WHAT not HOW:
- **user flows**: the steps a user takes for each requirement (one mermaid flowchart or a
  numbered list per flow);
- **the screen list**: every screen or dialog the change adds or changes;
- **the states of every screen**: normal, empty, loading, error, no access, offline (when the
  app can be offline); which apply is asked as behaviour ("what does the user see when there
  are no orders yet?");
- **low-fi wireframes**: one plain HTML file per screen (boxes, labels, real text, no styling
  beyond layout) in `openspec/changes/<change>/notes/wireframes/<screen>.html`, with every
  state reachable (tabs or `?state=` links). They are shown at the plan review: in `plannotator` they open
  for annotation; in `terminal` the card lists their paths and how to open them
  (`open notes/wireframes/<screen>.html`).
- Non-functional second pass: supported browsers and devices, breakpoints, languages and RTL,
  accessibility level (WCAG 2.2 AA by default), performance budgets (Core Web Vitals, JS per
  route), offline needs, analytics events.

## Design topics
Design part 1, topic 4 (profile topics), after stack, domain model and interfaces:
- **Design system and tokens** — colours, type scale, spacing, radii, motion as tokens; the
  component library and what is built. With a Figma MCP server available, read the file's
  variables and components instead of guessing, and link the frames. Without one, the tokens
  file is the reference.
- **Screens and navigation** — the route map, layouts, which data each screen needs (the
  query per screen and the API operations it calls), loading strategy (SSR, streaming,
  client).
- **Clickable prototype** — static HTML (or a running localhost app) of the key screens with
  every state from the screen list, built with the chosen tokens, in
  `openspec/changes/<change>/notes/prototype/`. It is shown at the **plan review**. In `plannotator` it is
  annotated (Plannotator can annotate a running localhost app). In `terminal` the card gives
  the start command and URL. The approved prototype is the reference for visual baselines and
  for `ui-reviewer`.
- **Contract use** — the operations of `api/openapi.yaml` the UI calls. A missing or awkward
  operation is a contract change of the `backend` component, made in this same design.
- **Client-side state and caching** — what is cached, invalidated after which mutation,
  optimistic or not.

The plan review adds: the screen list with states, the prototype link, the token summary.

## Test levels

| Level | Tested by | Threshold |
|---|---|---|
| unit | Vitest/Jest on `domain` and `state` (fake ports) | `tests.coverage_domain`, `tests.mutation` on `domain` |
| component | Testing Library (or Storybook interaction tests): behaviour, queries by role and label, never CSS selectors or test ids for things a user can name; the API faked at the port or with MSW | per test plan; scenario IDs apply |
| visual regression | screenshots per screen, state and breakpoint, compared to approved baselines | per test plan; baselines only after approval (below) |
| E2E | Playwright against the running app (and backend, or a contract mock server) | when `stages.autotests = yes`; scenario IDs apply |
| accessibility | axe on every screen and state (component or E2E) | no A/AA violations (`.claude/gh/rules/web/a11y.md`) |
| performance | bundle budgets, Lighthouse CI on key screens | when `stages.load = yes` |
| property (optional) | invariants of domain code checked on generated inputs, with the stack's property library (e.g. fast-check); a new library needs the owner's approval | per test plan, when a spec states an invariant |

Scenario IDs and `gate-trace` apply to component and E2E tests: the ID goes in the test name
(`it("… [cap/req/scn]")`) or a tag. Paths: component tests in the `tests` group of
`paths.ini`, E2E in the `autotests` group.

**Evidence per step.** An E2E test of a scenario wraps each WHEN and THEN in `test.step()` and
takes a screenshot after it; one shared fixture writes `$EVIDENCE_DIR/<scenario-id>/` (default
a folder the product already ignores, e.g. `test-results/evidence`): `01-when-<what>.png`,
`02-then-<what>.png`, … and `evidence.json` with the steps, the console and network errors it
saw, the axe result and the verdict (format: `.claude/gh/scripts/evidence_index.py`). Traces
are kept on failure (`trace: 'retain-on-failure'`). The same fixture fails the test on a
console error, an uncaught exception, a failed request or an unexpected 4xx/5xx
(`.claude/gh/rules/web/runtime-health.md`). In verify `check-autotests` points `EVIDENCE_DIR`
at the round folder and `ui-reviewer` reads the evidence there.

**Visual baselines are the exception to "every new test fails first".** A baseline is a
recorded picture, not an assertion written in advance. It is recorded only after the owner
approved the screen, either the prototype of the plan review or the screen shown at an interim demo. From then on
it guards against regressions. A baseline update is reviewed like a test change. Baseline
files (`__screenshots__/`, `*-snapshots/`, `__snapshots__/`, `*.snap`, `*.png` under the test
paths) are written by the test tool through `make`, and the path guard does not count them as
new tests.

## Quality keys meaning
- `tests.scope`: `domain` = unit tests of `domain` and `state`; `all` = also of every
  component (component tests count as unit tests here).
- `tests.integration`: the `platform` adapters against the real dependency: the generated
  client against the backend running in Docker (or a contract mock server such as Prism),
  storage, the flag provider.
- `tests.coverage_domain` / `tests.mutation`: on `domain` (and `state` if design says so);
  Stryker for mutation.
- `tests.coverage_other`: the rest, components included.
- `stages.security`: the security step with `.claude/gh/rules/web/web-security.md` as the checklist.
- `stages.autotests`: **black-box E2E through the UI** (Playwright) against the running app,
  written by `autotest-writer` from the specs, with axe checks on the screens it visits.
  **On by default** for a change that touches this component (lanes bug and small: off; the owner
  turns it off at the start or the plan review or with `project.ui_autotests = off`). The tests are Playwright code
  written before the code they check; a model browsing the app is not the test, and
  Playwright's healer agent (it rewrites failing tests by itself) is not used: a failing test
  is fixed in the code, or by `autotest-writer` after a test-defect finding.
- `stages.load`: **performance budgets**: bundle size per route, Core Web Vitals in Lighthouse
  CI on the key screens (`loadtest-writer` writes the budget checks;
  `.claude/gh/rules/web/performance.md`).
- `process.tdd_cycle`: as in WORKFLOW.md.

## Observability
Client-side error reporting (unhandled errors, failed API calls with the request id from the
response header), Web Vitals from real users when approved, analytics events the specs name
(no personal data). Health: the hosting's uptime check on the entry page; the crash-free
session rate when reporting is on.

## Security
`.claude/gh/rules/common/security-baseline.md` plus `.claude/gh/rules/web/web-security.md`. Trust boundary: the
browser is the user's machine, so nothing in it is secret. Threats to name: XSS, CSRF, token
theft, open redirects, clickjacking, supply-chain scripts.

## Try it / Demo
- Demo lines: what a person does on a screen and sees (`Demo: open /orders with no orders →
  the empty state with "Create order"`).
- "Try it" at acceptance: the start command (`npm run dev`, or `docker compose up` for fullstack), the
  URL, and the steps of 1–3 key scenarios. Plus the E2E evidence of the last verify round:
  the link to its `evidence/index.md` and at most 3 key screenshots inline
  (`evidence_index.py key`). Without E2E: **screenshots or a short video** of the key
  scenarios, saved in `docs/release/<change>/`.

## Release
Build artefacts per environment with the environment's public config only. Deploy to preview
first (preview URLs per PR where hosting allows), then production. Cache-busting file names;
the HTML not cached long. Rollback is redeploying the previous build. A flag turns the
behaviour off without a deploy.

## PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- Changed screens checked at the supported widths and browsers; a11y checks pass.
- The API client regenerated from `api/openapi.yaml` when the contract changed.
- Bundle size within budget.

## Waves

Hints for build mode waves, for `skeleton-builder` (or adoption) and `planner`: examples of what to look for in this repository, not a list to follow.

- Foundation task: the route table, the app shell and providers, the design-system tokens,
  i18n catalogues, the generated API client, shared types.
- Merge configuration: the lock file and the generated client get `gh-regen=<target>`;
  translation catalogues in a line-per-key format may get `merge=union`; snapshot and
  screenshot baselines are never text-merged.
- `wave-setup` installs what a worktree needs beyond the linked `node_modules`.

## Default rule packs
`common/observability`, `common/feature-flags`, `common/security-baseline`, `web/a11y`,
`web/web-security`, `web/performance`, `web/ui-states`, `web/visual-consistency`,
`web/runtime-health`, `web/forms` (when there are forms).
