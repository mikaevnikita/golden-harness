## Context

<!-- Current state, constraints, links to openspec/architecture.md and openspec/security-model.md. -->

## Goals / Non-Goals

## Design by layer
<!-- The layers below are the backend profile's. For other components use the layer table of
their profile (.claude/gh/profiles/<profile>.md -> Architecture) and its design topics (e.g.
design system, screens, prototype link for UI). With several components, one subsection per
component. -->

### Domain
<!-- Entities, value objects, invariants (INV-n), domain errors. Stdlib only. -->

### Application
<!-- Use cases, ports, DTOs, transaction boundaries. -->

### Infrastructure
<!-- Repositories, schema and migrations, configuration. -->

#### Data model
<!-- ER diagram (mermaid erDiagram) and the migration DDL: tables, keys, constraints, indexes. -->

#### Data model rationale
<!-- Why this shape: per table and per non-obvious column, key, constraint or index, the
scenario, invariant (INV-n) or query that needs it.
Alternatives: for every real schema choice, a table

| Choice | Option | Pros | Cons | Verdict |
|---|---|---|---|---|
| how a balance is stored | balance column | O(1) read | must stay in sync with entries; lock on every write | rejected |
| how a balance is stored | ledger of entries, summed on read | audit trail, one source of truth | slower reads; needs an index | chosen |

What would change the choice: one line per choice. Hard-to-reverse choices link their ADR. -->

### Interface
<!-- Endpoints, schemas, error mapping. -->

## Observability
<!-- One line per item: log fields and events with levels, metrics (name, type, labels), spans,
health/readiness endpoints. The reviewer checks the code against these lines. -->

## Rollout and feature flags
<!-- Owner's decision at the plan review. Flag: name, guarded scenario IDs, default, behaviour when off,
who turns it on, rollout steps, removal task. Or: "no flag" and why. -->

## LLM
<!-- Only when an llm-app rule pack is enabled; otherwise delete this section. Per feature that
calls a model:
- Model and provider: exact version ID, the main alternative, rough cost per request at the
  expected load, the provider's data terms (region, retention, training).
- Prompts: where the files live, how they are versioned, who changes them.
- Untrusted inputs: | Source | Trust | What it may cause | (user text, documents, tool results).
- Tools: | Tool | Rights | Can be undone | Needs user confirmation |.
- Limits: timeout, retries, token ceilings, rate per user, daily budget and its alert.
- Fallback: what the user sees on a failure, a timeout or a refusal.
- Logging: metadata only, or masked text with a retention period.
- Testing: the fake model client, recorded answers, the injection fixture. -->

## Contract delta (api/openapi.yaml)

## Threat model delta (openspec/security-model.md)

## Decisions

<!-- One line per decision with a link to its ADR in openspec/adr/. -->

## Risks / Trade-offs

## Migration Plan

