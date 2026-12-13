---
name: gh-explain
description: Explain to the owner, in plain words, how something in this repository works - a feature, a request's path, a decision, a module, the whole system, or what the current change does. Researches the code, the specs, the ADRs and the design first; every claim points to a file. Read-only, any stage. Takes the question as free text.
argument-hint: "[what you want to understand, in any words]"
disable-model-invocation: true
---

Read-only: change no code, no spec, no stage file. The only thing you may write is an
explanation file in `docs/explain/`. Answer in the chat language (`[owner]` in
`.claude/gh/defaults.ini`), for a person who owns the product and may not read the code.

## 1. The question

- `$ARGUMENTS` is the question. Without it, ask with `AskUserQuestion` "What do you want to
  understand?" — options from the repository: the whole system at a glance; the active change
  (`.claude/change`) and what it does; the path of the main request through the code; how
  something the owner touched recently works. The owner types anything else under Other.
- A question with two readings ("how do payments work" — the business rules or the code
  path?) → ask which, the same way. Otherwise do not ask: go and find out.

## 2. Research before answering

Never answer from memory or from file names. Sources, in this order:
1. the specs (`openspec/specs/`, the active change's delta specs) — what the system must do;
2. `openspec/glossary.md` — the words to use;
3. `design.md` of the change, `openspec/architecture.md`, `openspec/adr/`,
   `openspec/security-model.md` — why it is built this way;
4. the code and the tests — what it really does (a test is the best example of behaviour);
5. `git log` of the files involved — when and why it changed.

A broad question (several modules, the whole system) → one `Explore` agent per area in
parallel (the Agent tool's `model` = `python3 -I .claude/gh/scripts/gh_models.py get explore-model`), each asked for the conclusion with `file:line`, not file dumps. A narrow one → read
it yourself. Where the code and the spec or the design disagree, say so: that is a finding.

## 3. The answer

1. **The answer in 3–5 lines first**, in the owner's words: what it does for the user and the
   business, before how.
2. **How it works**, step by step, as the owner would follow it: "a request comes in → it is
   checked → … → the answer". Each step one line with its `file:line`. A diagram (mermaid
   `flowchart` or `sequenceDiagram`) when there are more than four steps or two paths.
3. **Why it is like this** — the requirement (scenario ID) or the ADR behind each important
   choice; "no recorded reason" when there is none.
4. **Where the limits and risks are** — what happens on errors, at the edges, under load;
   what is not built yet.
5. **See it yourself** — 1–3 commands or requests that show it working (from `.claude/gh/PROJECT.md` →
   *Commands*), or the test that demonstrates it.

Rules:
- Glossary words, not code names; a code name only in backticks next to its plain meaning.
  Every technical term the first time: one short explanation in brackets.
- Mark what you saw and what you infer: "in the code: …" vs "probably …, not checked".
- No advice and no fixes unless asked. A bug or a gap you found goes in one line at the end:
  "Found on the way: …" (the owner decides whether it becomes `/gh-fix`).

Short answer (about 30 lines or less) → in the chat. Longer → write
`docs/explain/<yyyy-mm-dd>-<topic-slug>.md` (the same structure), give the 3–5-line answer and
the path in the chat; in the `plannotator` channel open the file in an annotate session
without a gate so the owner can mark what is unclear, then answer each note.

## 4. Going deeper

End with one `AskUserQuestion` (unless the owner said they are done): 2–4 next questions this
answer opened (a step in more detail, the error path, why a decision was made, a related
part), the most useful first. Repeat until the owner picks Other with "enough" or stops.
