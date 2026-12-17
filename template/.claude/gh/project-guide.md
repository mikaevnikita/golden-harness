# How PROJECT.md is filled

Read on demand: when you write or change a section of `.claude/gh/PROJECT.md` (`/gh-setup`,
the first `/gh-shape` through `.claude/gh/bootstrap.md`, `/gh-design` and `skeleton-builder`
through `.claude/gh/skeleton.md` and `.claude/gh/adopt.md`). PROJECT.md holds only the data;
this file says what goes in each section, who writes it and which script reads it. Section
names in PROJECT.md stay as they are: the scripts find them by name.

## Task
Where the task or spec lives (mark it read-only in `.claude/readonly-files.txt`), its text
copy `.claude/gh/task.md` when the original is a PDF, and a 2–3 line summary.

## Components
One row per deployable or buildable part. The profile names the file
`.claude/gh/profiles/<profile>.md` (`backend`, `web`, `mobile`, `desktop`, `game`,
`smart-contract`, `worker`); read it for every component a change touches. Written by the first
`/gh-shape` (`.claude/gh/bootstrap.md`: detected from the repository or asked). The *Rule packs*
column is documentation: the list in *Rule packs* is what is enabled. A
fullstack project lists each part (e.g. `api` backend + `web` web): they share `api/openapi.yaml`
and the web client is generated from it. `.claude/gh/paths.ini` stays one file whose globs cover
every component.

## Workflow settings
The owner's languages, channel and models per step, and the project's quality defaults (tests, thresholds,
stages, TDD cycle), live in `.claude/gh/defaults.ini`: languages, channel and the models preset are asked by
`/gh-setup` right after the install, the quality defaults are the values approved at the plan review of the first change.
Change them only through `.claude/gh/scripts/gh_quality.py set` (models and context windows:
`.claude/gh/scripts/gh_models.py preset | set | window`, which also updates `.claude/agents/*.md` and the main session's window in `.claude/settings.local.json`); the session start
prints them. Each
change records its own values in `test-plan.md` → *Quality decisions*.

In specs written in Russian the OpenSpec structure stays English: the headings
(`## ADDED Requirements`, `### Requirement:`, `#### Scenario:`) and the keywords SHALL / MUST
and **WHEN** / **THEN** / **AND**; the text around them is Russian ("Система SHALL …").
Strict validation fails a requirement without SHALL or MUST. Requirement and scenario names
are short English phrases too, since the scenario IDs are made from them
(`### Requirement: Execute bulk payment` + `#### Scenario: Example from the task` →
`bulk-payments/execute-bulk-payment/example-from-the-task`); the text under them is in the
documents language. The living specs (`openspec/specs/`), ADRs and `openspec/architecture.md`
go to colleagues in the PR.

## Rule packs

Enable the packs from `.claude/gh/rules/` that apply: the packs of each component's profile
(its *Default rule packs*) and the domain packs the task needs (`.claude/gh/rules/README.md`
lists them all; precedence domain > profile > common). One line per pack, written as a code
span so Claude Code does not import it into every context: `` `@rules/<path>.md` `` (for
example `` `@rules/common/external-integrations.md` ``, `` `@rules/backend/queues-workers.md` ``,
`` `@rules/domain/fintech/money-ledger.md` ``, `` `@rules/web/a11y.md` ``,
`` `@rules/llm-app/untrusted-input.md` ``). The template's defaults are for one backend
component. These lines are the source of truth for `make -f .claude/gh/gh.mk gate-plan`
(required tests), `gate-quality` (a `domain/fintech` or `domain/crypto` pack makes
`stages.security = yes`), `gate-security`, the session start and the model floor; the agents
that plan, write or check code read the listed packs of the components they touch. An older
install's bare `@rules/<path>.md` lines are still read, and `/gh-setup update` rewrites them
as code spans.

## Security kits
Third-party security methods the security step applies on top of the baseline (catalogue, sources
and when each fits: `.claude/gh/security-kits.md`). `/gh-shape` proposes kits from the
requirements and components; the owner approves each (rule 5). One line per approved kit,
`` - `<id>` — <owner, date> ``; `make -f .claude/gh/gh.mk gate-security` requires every one to be named in the
report's coverage. The baseline kit is always on and is not listed.

## Approved stack
Each row is filled with the owner's approval (rule 5): the item, the pinned choice and
`<owner, date>`. Examples per row:

- Language and runtime, per component: Python 3.13 / Go 1.23 / Node 22 / Ruby 3.4 / .NET 9 /
  PHP 8.4 / Rust 1.8x pinned in Docker; Xcode 16 / Android SDK 35; Unity 6; Solidity 0.8.x.
- Database: PostgreSQL in Docker Compose; none for a client-only component.
- OpenSpec: @fission-ai/openspec 2.3.x, pinned; Node >= 22.20.
- Lint and format: ruff / golangci-lint / eslint + prettier / RuboCop / .NET analyzers +
  `dotnet format` / PHP-CS-Fixer / clippy + rustfmt, with security rules.
- API contract: Redocly CLI / Spectral to lint `api/openapi.yaml`; contract tests: e.g.
  Schemathesis, or response validation against the schema in the interface tests.
- Type checking: mypy --strict / the compiler (C# with nullable on, Rust, Go) / tsc --strict /
  Sorbet or Steep / PHPStan or Psalm.
- Architecture checks: import-linter / go-arch-lint / dependency-cruiser / ArchUnit /
  NetArchTest or ArchUnitNET / packwerk / Deptrac: layer contracts from each component's profile.
- Mutation testing: mutmut / gremlins / Stryker / PIT / Stryker.NET / Infection / cargo-mutants /
  mutant (check its licence for commercial use), domain only.
- Dependency audit: pip-audit / govulncheck / npm audit / bundler-audit /
  `dotnet list package --vulnerable` / composer audit / cargo audit.

## Commands
Filled when the skeleton is built (new project) or when the workflow is adopted (existing
project): each target of `.claude/gh/commands.mk` gets the approved command, which may call the
repository's own build (its Makefile, npm scripts, gradle, ...); the repository's own build
files are not changed by the workflow. `.claude/gh/gh.mk` builds the gates (`make -f .claude/gh/gh.mk gate-fast | gate-task | gate-plan | gate-trace |
gate-verify | gate-release`) from these targets and exports the change's quality decisions
(or the project defaults) to them as `GH_*`
variables: `commands.mk` never hardcodes a threshold, and only `commands.mk` reads them (as
command-line options to the tools). The product's own build files and configs name no `GH_*`
variable and no workflow path (`make -f .claude/gh/gh.mk gate-traces`).

What each target runs:

| `make` target | Command |
|---|---|
| `make` target | Command |
| `build` | <build every component (service image, web bundle, app build, contracts)> |
| `lint` | <lint + format check> |
| `contract` | <validate and lint every contract file in `api/` (e.g. `redocly lint` or `spectral lint` for OpenAPI and AsyncAPI, `check-jsonschema` for message schemas, `buf lint` for `.proto`); run by `gate-contract` in gate-plan and gate-task once `api/` holds a contract file> |
| `types` | <type check> |
| `arch` | <architecture contracts> |
| `test` | <all tests, coverage per layer: domain >= `$GH_COVERAGE_DOMAIN` % line + branch, the rest >= `$GH_COVERAGE_OTHER` % (0 = off); unit tests of every module when `$GH_TEST_SCOPE` = all; integration tests when `$GH_INTEGRATION` = yes> |
| `test-fast` | <unit tests of the affected code> |
| `mutate` / `mutate-incr` | <mutation testing of the domain / of changed domain files, >= `$GH_MUTATION` %; not called when it is 0> |
| `autotests` | <system from a clean state + black-box autotests (API, or E2E through the UI per the profile)> |
| `loadtests` | <load topology + scenarios + invariant check, or the profile's performance budgets> |
| `securitytests` | <the app started locally in Docker + the prompt-injection security tests in `securitytests/`; only in a change whose owner said yes at the plan review> |

Scenario ID marker in tests: e.g. `@pytest.mark.scenario("cap/req/scn")`, a
`// scenario: cap/req/scn` comment in Go, `it("… [cap/req/scn]")` in TypeScript. Local start
and how to try it, per component: used for the "Try it" block at acceptance; the profile's
*Try it / Demo* says what it looks like (a request, a URL, a build, a testnet call).

Writable paths of the stack (code, build files, tests, autotests, load tests) are in
`.claude/gh/paths.ini`, filled when the skeleton is built; the path guard and `gate-trace` read them.

## Autotests, Load tests, Security tests
Filled when a change first turns them on.
- Autotests: runner and HTTP client, clean start in Docker, BASE_URL, AUTOTEST_DB_URL (read-only).
- Load tests: load tool, topology (instances, load balancer, limits), commands. Targets come
  from the perf requirements in the specs.
- Security tests (LLM features only, the owner's yes): runner, clean local start in Docker,
  BASE_URL, the local or stub model endpoint. Never an external or production host.

## Release exclusions
`.claude/gh/scripts/release_clean.py check` (inside `gate-release`) fails when the change's
branch tracks one of these paths (globs, one per line, add project-specific ones below the
defaults; the installer's work files are always added), a likely secret, a file over the size
limit or a workflow word in a changed file. The PR carries code, tests, the living specs
(`openspec/specs/`, merged by `openspec archive` in place after acceptance), ADRs,
`openspec/architecture.md`, `openspec/security-model.md` and the glossary. The change's working
documents (`openspec/changes/`, archived under `openspec/changes/archive/`), our schema,
OpenSpec's config and the skills `openspec init` writes (`.agents/skills/openspec*`, linked from
`.claude/skills/`) stay on this computer (`.git/info/exclude`); a path the team already had
unchanged is allowed (the check compares with the base).
The globs are one per line in the fenced block; the line `File size limit: <n> MiB` sets the
size limit (1 MiB when absent).
