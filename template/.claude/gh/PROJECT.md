# PROJECT.md — <project name>

The project's data; what goes in each section and who writes it: `.claude/gh/project-guide.md`.

## Task
<Where the task lives (read-only), its text copy `.claude/gh/task.md` for a PDF, a 2–3 line summary.>

## Domain notes
<Units of money, given schema, external constraints, anything the generic rules leave open.>

## Components

| Name | Path | Profile | Rule packs |
|---|---|---|---|
| <name, e.g. api> | <path, e.g. `.` or `services/api/`> | <profile, e.g. backend> | <e.g. common/*, backend/http-api, backend/db-concurrency, backend/schema-migrations> |

## Workflow settings

Owner settings and quality defaults: `.claude/gh/defaults.ini` (printed at session start;
changed only through `gh_quality.py set` and `gh_models.py`).

## Rule packs

Enabled packs, read by the agents for the components they touch (not loaded into context):

`@rules/common/observability.md`
`@rules/common/feature-flags.md`
`@rules/common/security-baseline.md`
`@rules/backend/http-api.md`
`@rules/backend/db-concurrency.md`
`@rules/backend/schema-migrations.md`

## Security kits

<!-- one line per approved kit, e.g. - `web-api` — owner, 2026-12-13 -->

## Approved stack

| Item | Choice | Approved |
|---|---|---|
| Language and runtime | <per component, pinned> | <owner, date> |
| Database | <e.g. PostgreSQL in Docker Compose> | <owner, date> |
| OpenSpec | <e.g. @fission-ai/openspec 2.3.x, pinned> | <owner, date> |
| Security tooling | Trail of Bits plugins `insecure-defaults`, `sharp-edges`, `static-analysis`; the `fp-check` method read from `.claude/gh/vendor/` (plugin off: no global hooks) | <owner, date> |
| Workflow skills | Matt Pocock skills vendored in `.claude/gh/vendor/mattpocock/` | <owner, date> |
| Lint and format | | <owner, date> |
| API contract | | <owner, date> |
| Type checking | | <owner, date> |
| Architecture checks | | <owner, date> |
| Mutation testing | | <owner, date> |
| Dependency audit | | <owner, date> |
| everything else | — | decided in `/gh-design` (part 1) |

## Commands

| `make` target | Command |
|---|---|
| `build` | <build every component> |
| `lint` | <lint + format check> |
| `contract` | <lint every contract file in `api/`> |
| `types` | <type check> |
| `arch` | <architecture contracts> |
| `test` | <all tests, coverage per layer> |
| `test-fast` | <unit tests of the affected code> |
| `mutate` / `mutate-incr` | <mutation testing of the domain / of changed domain files> |
| `autotests` | <clean start + black-box autotests> |
| `loadtests` | <load topology + scenarios, or performance budgets> |
| `securitytests` | <local start + prompt-injection security tests> |

Scenario ID marker in tests: <…>
Local start and how to try it, per component: <…>

## Autotests
<Filled when a change first turns autotests on.>

## Load tests
<Filled when a change first turns load tests on.>

## Security tests
<Filled when a change first turns security tests on.>

## Release exclusions

```
.claude/
openspec/changes/
openspec/schemas/
openspec/config.yaml
.agents/skills/openspec*
.agents/skills/.openspec-target
.github/workflows/gh.yml
docs/build/
docs/verify/
docs/release/
docs/explain/
.env*
*.jsonl
.scratch/
```

File size limit: <e.g. 1 MiB>. Larger files are excluded and reported.

## Deliverables
<What must be handed over: repository, README format, AI logs export, etc.>
