---
name: gh-tour
description: A guided tour of the whole project, one component or one area (payments, web, the API) for a chosen reader - a new developer, a reviewer, or the owner without code depth. Researches each component in parallel, then writes one file in docs/explain/ - a layer map as a Mermaid diagram, a reading order from the domain outward, the main business flows step by step with file:line, terms, where to change what, pitfalls. Records the commit; run again on the same scope, it refreshes only what changed since. Read-only, any stage. Takes what to tour as free text; for one question about how something works use /gh-explain.
argument-hint: "[what to tour: a component, an area, or nothing for the whole project]"
disable-model-invocation: true
---

Read-only: change no code, no spec, no stage file, and do not switch the stage. The only files
you write are in `docs/explain/` (the tour and its research notes; the path guard allows it in
every stage, and the folder never goes to the product). No index, no hook, no background
process. The tour is written in the documents language (`[owner] documents` in
`.claude/gh/defaults.ini`), the card in the chat language (`[owner] chat`).

`/gh-tour` gives the overview; `/gh-explain <question>` answers one question in depth. When the
owner asks one focused question here ("how is a refund checked?"), say so and suggest
`/gh-explain` with that question instead.

The method (a tour in dependency order, layers, business flows traced through the code, a
level for the reader) is adapted from Understand Anything (KnowifyLab/Understand-Anything,
MIT): the idea, not its plugin, graph or dashboard.

## 1. Scope and reader: one `AskUserQuestion`

First look, quietly: `.claude/gh/PROJECT.md` → *Components* (name, path, profile; before the
first `/gh-shape` there are none — take the top-level source folders as components),
`openspec/architecture.md`, and the previous tours (`ls docs/explain/*-tour-*.md`).

`$ARGUMENTS` names the scope: a component name or path (`web`, `services/api`), or an area
(`payments`) — find where it lives (`git ls-files`, folder names, `openspec/specs/`,
`openspec/glossary.md`) before asking. Then one `AskUserQuestion` call:

- **Reader** (always): new developer (where things are, how to run and change them, many
  `file:line`); reviewer (contracts, invariants, risky spots, where the tests are); the owner
  without code depth (what each part does for the user and the business, few code names, the
  style of `/gh-explain` §3). Recommend the one the argument or the conversation suggests,
  else the owner.
- **Scope** (only when `$ARGUMENTS` is empty or has two readings): the whole project
  (recommended when empty), each component by name, or the area's readings
  ("payments: the payments component, or every place that touches a payment?").

The slug is `project` for the whole project, else the scope in kebab-case (`payments`, `web`).

## 2. Fresh or refresh

A tour of the same slug exists (`docs/explain/<date>-tour-<slug>.md`) → read its header only
(the `Commit:`, `Reader:` and *Components* lines). When `git cat-file -e <sha>^{commit}`
fails (the commit is gone), do a fresh tour. Otherwise, per component of the scope:
`git diff --stat <sha> -- <its paths>` and `git ls-files --others --exclude-standard -- <its
paths>`. A component with no change keeps its notes (`docs/explain/tour-<slug>/<component>.md`)
and is not researched again. `openspec/specs/`, `openspec/architecture.md`, `openspec/adr/` or
the glossary changed → the flows and terms that cite them are checked again too. Nothing
changed and the same reader → say the tour is current, give its path, and stop.

## 3. Research: one agent per component, in parallel

One `general-purpose` agent per component (or, for one large component or an area, per layer
or sub-area; at most 6), started in one message, the Agent tool's `model` =
`python3 -I .claude/gh/scripts/gh_models.py get explore-model`. Not the built-in `Explore`:
it cannot write its notes file. Each brief is narrow and names only paths:

- the component (name, paths), its profile (`.claude/gh/profiles/<profile>.md` →
  *Architecture*: the layer table), the reader, the documents language;
- the sources to use when present, before the code: `openspec/specs/` (scenarios name the
  business flows), `openspec/architecture.md`, `openspec/adr/`, `openspec/glossary.md` (the
  words to use); then the code and tests, and `git log` of the key files;
- the rules: read-only except its notes file `docs/explain/tour-<slug>/<component>.md`; read
  large files in parts (search first); every claim with `file:line`; mark "in the code" vs
  "probably, not checked"; where code and spec or ADR disagree, write it under *Found*;
- the notes, about 150 lines at most, these sections: **Entry points** (how a request, job,
  screen or command enters, `file:line`); **Layers** (the profile's layer → folders → what it
  holds; deviations from the profile); **Dependencies** (module → module, and to the outside:
  database, other components through their contracts, libraries that matter); **Flows** (the
  3–5 main business flows: the trigger, the scenario ID when a spec has one, then each step
  `file:line` — what it does); **Terms** (glossary words seen and the code names for them);
  **Where to change** (3–6 likely changes → the file to start in); **Pitfalls** (surprises,
  invariants, shared state, known gaps); **Found** (disagreements, dead code, missing tests);
- the hand-back: at most 15 lines — the notes path, counts (entry points, flows, findings),
  the two or three things the tour must say, what it could not check.

## 4. The tour file

Write `docs/explain/<yyyy-mm-dd>-tour-<slug>.md` from the notes (read each notes file in
parts; do not research again yourself). On a refresh, start from the previous tour, replace
only the parts of the changed components, then delete the previous tour file. The structure:

1. **Header**: `Commit: <git rev-parse HEAD>` (with `+ uncommitted changes` when `git status
   --porcelain` is not empty), date, `Reader:`, `Scope:`, and *Components*: one line each,
   name and paths (the refresh reads these lines).
2. **In short**: 3–5 lines — what this part of the system does, for whom, and its shape.
3. **Map**: a Mermaid `flowchart` of components and their layers, arrows in the direction of
   the dependencies, contracts between components on the arrows; a deviation from the
   profile's layering as a dashed arrow with a note.
4. **Reading order**: 5–9 stops from the domain outward (domain → use cases → adapters →
   entry points and UI), each 2–3 lines and the file to open.
5. **Flows**: each main flow as numbered steps, one line and `file:line` each, the scenario ID
   in the title when a spec has one; a `sequenceDiagram` for a flow with more than one
   component.
6. **Terms**: glossary word → what it means here → its name in the code.
7. **Where to change X**: "to change … start in `file`; also touch …; the tests are in …".
8. **Pitfalls** and **Found on the way** (each in one line; the owner decides whether a
   finding becomes `/gh-fix`).
9. **Go deeper**: 3–5 ready questions as `/gh-explain <question>` lines.
10. On a refresh, **Changed since `<old sha>`**: one line per refreshed component.

The language follows the reader: for the owner the rules of `/gh-explain` §3 (context first,
short sentences, active voice, the glossary's words, a code name only in backticks beside its
plain meaning); for a developer or reviewer plain technical English (or the documents
language) with more `file:line` and fewer explanations of basics.

## 5. The card

In the chat, about 10 lines in the owner-brief style: the path of the tour, the scope, the
reader, the commit, how many components were researched and how many reused, the three things
to know first, and the first `/gh-explain` question to ask. In the `plannotator` channel, also
open the file in an annotate session without a gate so the owner can mark what is unclear;
answer each note in the file. Nothing else is asked.
