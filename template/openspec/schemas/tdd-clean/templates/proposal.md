## Why

<!-- The problem and who has it. 1–3 short paragraphs. No technology. -->

Ticket: <!-- link to the issue (Jira, Linear, GitHub) if there is one; it goes to the PR. Else delete the line. -->

## What Changes

<!-- Behaviour that changes, as bullets. Mark breaking changes with **BREAKING**. -->

## Capabilities

### New Capabilities
<!-- `<capability>`: one line each. Each becomes specs/<capability>/spec.md. -->

### Modified Capabilities
<!-- Existing capabilities from openspec/specs/ whose requirements change. -->

## Lane

<!-- bug | small | medium | large or the team's own lane (`gh_quality.py lane list`), with one
     line why. (An older change may still say S, Q, M or L; it reads as bug, small, medium, large.) -->

## Setup

<!-- The owner's choices on the start screen of /gh-shape. They become the change's first
     Quality decisions; the plan review shows them. Keys: stages.security, stages.autotests,
     stages.load, tests.mutation (0 = off), build.mode (waves = parallel build),
     review.contract (yes = a separate contract and domain review before build).

| Key | Value | Why |
|---|---|---|
| stages.security | yes | touches login |
| review.contract | no | no public API changes |
-->

## Components

<!-- The components this change touches, by their names in .claude/gh/PROJECT.md → Components,
     one per line with what changes there. A web, mobile or desktop component here starts the
     change with UI E2E tests on (`stages.autotests = yes`). -->

## Impact

<!-- Affected users, APIs, data, other systems. -->

## Not needed

<!-- Non-functional topics and edge-case kinds from the shape checklist that do not apply to
     this change, one line each with the reason. -->
