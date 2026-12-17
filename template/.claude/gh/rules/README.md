# Rule packs

A rule pack is a short Markdown file with rules for one concern. Packs are opt-in: a project
enables the packs that apply to its components. Rules in an enabled pack are as binding as
`WORKFLOW.md`.

## Layout

```
.claude/gh/rules/
├── common/          every component: observability, feature-flags, security-baseline,
│                    external-integrations
├── backend/         http-api, db-concurrency, queues-workers, schema-migrations
├── web/             a11y (WCAG 2.2 AA), web-security, performance, ui-states, forms,
│                    visual-consistency, runtime-health
├── mobile/          platform-guidelines, offline-sync, secure-storage, store-policies,
│                    security (OWASP MASVS), runtime-health
├── desktop/         os-conventions, packaging-signing, ipc-security, runtime-health
├── game/            game-loop, saves, performance-budget
├── smart-contract/  contract-security, upgrades-deploy
├── llm-app/         untrusted-input, output-handling, tool-permissions, data-privacy,
│                    reliability-limits, model-prompt-versioning, evals
└── domain/
    ├── fintech/     money-ledger, payments, fx-precision, business-time, kyc-aml, pci,
    │                strong-auth
    └── crypto/      chain-amounts, finality-reorgs, tx-lifecycle, key-management, addresses
```

A profile (`.claude/gh/profiles/<profile>.md` → *Default rule packs*) lists the packs a
component of that kind usually needs. Packs from another folder can be enabled too: a mobile
app with forms enables `web/forms.md` and `web/ui-states.md`, and every UI component, web or
not, enables `web/visual-consistency.md`; a worker that moves money
enables `domain/fintech/money-ledger.md`.

The `llm-app/` packs are for a component that calls a large language model (a chat, a
summary, a classifier, retrieval, an agent). They sit on top of the component's profile
(usually `backend` or `worker`), not instead of it. `/gh-shape` proposes them when the task
makes a component call a model; enable only the ones that apply (`tool-permissions` only when
the model can call tools). Their required tests run with a fake model client and recorded
answers: no test calls a real model. Runs against a real model (quality thresholds, LLM
judges, red-teaming) are not part of the workflow yet.

## Format

Every pack has a title, one paragraph saying when it applies, and four sections in this order:

1. `## Rules` — numbered rules (sub-headings allowed).
2. `## Required tests` — one bullet per test, each starting with a stable ID:
   `` `RT:<pack-path>/<slug>` `` where `<pack-path>` is the path under `.claude/gh/rules/` without `.md`
   (e.g. `` `RT:domain/fintech/money-ledger/reconciliation` ``). Slugs are kebab-case and never
   change once a project uses them; a removed test keeps its ID retired. The ID belongs to the
   workflow: it lives in the pack and in the change's `test-plan.md`, never in test code, test
   names or test file names (those go to the PR and describe behaviour).
3. `## Tooling` — the linter rule or tool that enforces each rule, or "review only".
4. `## Review checklist` — what `reviewer` (and `ui-reviewer` for UI packs) checks.

External standards (WCAG, OWASP, PCI DSS, platform guidelines) are summarised in the pack with
their version and a link. Agents never fetch them at run time.

## Enabling packs

The **source of truth is the `@rules/...` import lines in `.claude/gh/PROJECT.md` → *Rule packs***. They
are what loads into every session, and `.claude/gh/scripts/trace_check.py required` reads them. The
*Components* table in `.claude/gh/PROJECT.md` also lists each component's packs. That column is
documentation for people and must list the same packs; the tools do not read it.

To enable a pack, add its import line, e.g. `@rules/domain/fintech/payments.md`. To disable
one, delete the line. Enabling or disabling a pack is the owner's decision. It is proposed in
design part 1 (stack and topics) and recorded in `.claude/gh/PROJECT.md`.

What enabling a pack does:
- Its rules bind every agent (`WORKFLOW.md` intro).
- `make -f .claude/gh/gh.mk gate-plan` (before the plan review) requires every `RT:` ID of every enabled pack to appear in the
  change's `test-plan.md` → `## Required tests`, naming the test that proves it
  (`` `RT:common/observability/request-id` → `tests/api/test_logging.py::test_log_lines_carry_the_request_id` ``,
  or a scenario ID whose tests prove it), or on its own line `RT:<id> — n/a: <reason>`
  (`.claude/gh/scripts/trace_check.py required`). A missing ID, or one that names no test,
  fails the gate. `make -f .claude/gh/gh.mk gate-trace` (verify) then checks that every named test
  exists, and fails on an `RT:` ID written into a test file. The plan never goes to the PR, so
  the mapping leaves no trace in the product.
- Enabling any `.claude/gh/rules/domain/fintech/` or `.claude/gh/rules/domain/crypto/` pack makes
  `stages.security = yes` mandatory. `make -f .claude/gh/gh.mk gate-quality` fails when it is `no`
  (`.claude/gh/scripts/gh_quality.py check`).
- Enabling an `llm-app/` pack does not force a stage. Design recommends
  `stages.security = yes` and the `llm` security kit (`.claude/gh/security-kits.md`), and
  `design.md` gets a `## LLM` section (models, prompts, untrusted inputs, tools, limits,
  fallback, what is logged).

## Precedence

**domain pack > profile pack > common pack.** `llm-app/` packs rank with domain packs. When two
packs disagree, the more specific one wins: `domain/` and `llm-app/` over `backend/`, `web/`,
`mobile/`, `desktop/`, `game/` or `smart-contract/`, and those over `common/`. Every conflict
the project actually meets is recorded in an ADR (`openspec/adr/`) that states both rules in
its own words and the one we follow (ADRs go to the team: no pack paths or `RT:` IDs in
them). Two packs at the same level settle a conflict in an ADR, or in the packs themselves
when the conflict is standing. An example of a standing one: `domain/crypto/chain-amounts.md`
overrides the `BIGINT` rule of `domain/fintech/money-ledger.md` for on-chain amounts, and both
packs say so.

## Loading only for matching files (fullstack repositories)

`@` imports in `.claude/gh/PROJECT.md` load at session start for every task. In a repository with several
components (e.g. a backend and a web app), the web packs then sit in context while backend
code is edited. Claude Code can scope rules to paths instead:

- Files in `.claude/rules/` (searched recursively) with YAML front matter like the example
  below load only when Claude reads or edits a file that matches one of the globs. Rules
  without `paths:` load at launch like `CLAUDE.md`.

  ```
  ---
  paths:
    - "web/**/*.{ts,tsx}"
  ---
  ```
- `paths` is the only front-matter field Claude Code reads. Invalid YAML makes the rule load
  unconditionally. Patterns are relative to the project root. Symlinks into `.claude/rules/`
  work.
- `@` imports are never path-scoped: an imported file always loads with its parent.

Source: Claude Code documentation, "Manage Claude's memory", sections *Path-specific rules*
and *Rule frontmatter reference* (https://code.claude.com/docs/en/memory). Quote: "These
conditional rules only apply when Claude is working with files matching the specified
patterns". It loads "when Claude uses the Read, Write, or Edit tool on a matching file". To
check what loaded in a session, use `/context` or the `InstructionsLoaded` hook.

How this template uses it: the import lines in `.claude/gh/PROJECT.md` stay the source of truth for
gates. In a fullstack repository the owner may additionally put a path-scoped wrapper in
`.claude/rules/<component>.md`. The wrapper has the component's `paths:` globs (the same as in
`.claude/gh/paths.ini`) and copies or symlinks its packs, and the pack's import line then
leaves `.claude/gh/PROJECT.md`. In that case keep the line in `.claude/gh/PROJECT.md` → *Rule packs* as a code
span, `` `@rules/<pack>.md` (path-scoped) ``. Claude Code does not evaluate imports inside
code spans, and `trace_check.py required` reads both forms, so the required tests still
apply. This is optional. Plain imports are simpler and always correct; they cost
context, not correctness.
