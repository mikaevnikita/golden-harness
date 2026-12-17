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

The **source of truth is the `@rules/...` lines in `.claude/gh/PROJECT.md` → *Rule packs***, one
per pack, each written as a code span: `` `@rules/common/observability.md` ``. Claude Code does
not import a code span, so the packs do not load into every session and subagent; the agents
that plan, write or check code read the listed packs of the components they touch (see *How
packs reach the agents*). `.claude/gh/scripts/trace_check.py required`, `gh_quality.py`,
`security_check.py` and the session start read the lines. A bare `@rules/<pack>.md` line (an
install before 3.4) is still read the same way; `/gh-setup update` rewrites it as a code span,
and `gh_install.py doctor` warns while one is left. The *Components* table in
`.claude/gh/PROJECT.md` also lists each component's packs. That column is documentation for
people and must list the same packs; the tools do not read it.

To enable a pack, add its line, e.g. `` `@rules/domain/fintech/payments.md` ``. To disable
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

## How packs reach the agents

The packs are read on demand, not imported. Every agent that plans, writes or checks code
(`planner`, `domain-scaffolder`, `test-writer`, `implementer`, `merger`, `reviewer`,
`security-auditor`, `ui-reviewer`, the e2e test writers, `check-acceptance`,
`skeleton-builder`) and the `/gh-design` and `/gh-build` orchestrators carry one line: read the
rule packs listed in `.claude/gh/PROJECT.md` → *Rule packs* for the components you touch. The
component's packs are those of its profile plus the domain packs (*Components* table).

Why not Claude Code's path-scoped rules (`.claude/rules/*.md` with `paths:` front matter):

- They load only "when Claude uses the Read, Write, or Edit tool on a matching file" (Claude
  Code documentation, "Manage Claude's memory", *Path-specific rules*,
  https://code.claude.com/docs/en/memory). A planner that writes `test-plan.md`, a reviewer
  that reads `git diff` through Bash, or an auditor that has not opened a matching file yet
  would work without the packs that bind them.
- Packs belong to components, not to file globs: `common/` packs bind every file, and a
  pack's required tests bind the test plan, which matches no code glob.
- They would need a wrapper or a copy per component in `.claude/rules/`, a second list to keep
  in step with *Rule packs*.

An explicit read is deterministic and costs context only in the agents that use the packs.
