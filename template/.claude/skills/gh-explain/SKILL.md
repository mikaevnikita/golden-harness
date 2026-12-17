---
name: gh-explain
description: Explain to the owner, in plain words (a little context first, then Simplified Technical English in the glossary's words), how something in this repository works - a feature, a request's path, a decision, a module, the whole system, or what the current change does. Researches the code, the specs, the ADRs and the design first; every claim points to a file. Read-only, any stage. Re-pitches when an explanation did not land. Takes the question as free text; for an overview of the project or a component use /gh-tour.
argument-hint: "[the question: what you want to understand, in any words]"
disable-model-invocation: true
---

Read-only: change no code, no spec, no stage file. The only thing you may write is an
explanation file in `docs/explain/`. Answer in the chat language (`[owner]` in
`.claude/gh/defaults.ini`), for a person who owns the product and may not read the code.

`/gh-explain <question>` answers one question in depth. For an overview of the whole project,
a component or an area (a map of the layers, a reading order, the main flows), suggest
`/gh-tour <what to tour>` instead.

## 1. The question

- `$ARGUMENTS` is the question (`/gh-explain how is a refund checked`). Without it, ask with
  `AskUserQuestion` "What do you want to understand?" — options from the repository: the
  whole system at a glance (that is a tour: say so and suggest `/gh-tour`); the active change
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

The style is mattpocock `wait-what` (`.claude/gh/vendor/mattpocock/reference/wait-what/SKILL.md`):
a little context first, then ASD-STE100 Simplified Technical English, in the words of
`openspec/glossary.md`.

1. **Context, 2–3 lines**: where this sits (which part of the system, which change, which user
   action starts it) and what the owner must know to follow the rest.
2. **The answer in 3–5 lines**, in the owner's words: what it does for the user and the
   business, before how.
3. **How it works**, step by step, as the owner would follow it: "a request comes in → it is
   checked → … → the answer". Each step one line with its `file:line`. A diagram (mermaid
   `flowchart` or `sequenceDiagram`) when there are more than four steps or two paths.
4. **Why it is like this** — the requirement (scenario ID) or the ADR behind each important
   choice; "no recorded reason" when there is none.
5. **Where the limits and risks are** — what happens on errors, at the edges, under load;
   what is not built yet.
6. **See it yourself** — 1–3 commands or requests that show it working (from `.claude/gh/PROJECT.md` →
   *Commands*), or the test that demonstrates it.

Language (Simplified Technical English):
- One idea per sentence. Short sentences: at most 20 words in a step, 25 in a description.
  At most 6 sentences in a paragraph.
- Active voice: "the service checks the card", not "the card is checked". Present tense
  when you can. A step the owner does starts with a verb ("Run …", "Open …").
- One word for one thing: the word of `openspec/glossary.md`, every time, no synonyms.
  A code name only in backticks next to its plain meaning. A term that is not in the
  glossary: explain it in brackets the first time, or do not use it.
- No idioms, no marketing words, no "simply" or "just".
- Chat language not English: the same principles (short sentences, one idea per sentence,
  active voice, no jargon that is not in the glossary).

Rules:
- Every claim points to a file (`file:line`, or the spec, ADR or test it comes from).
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
part), the most useful first, and "That did not land: explain it again" last. Repeat until
the owner picks Other with "enough" or stops.

**When it did not land** (the owner picks that option, or says "I don't get it", "wait,
what?", or the like, in any language): re-pitch, as `wait-what` asks. Do not repeat the text
and do not add detail. Find the step where the owner lost the thread (their words, or the
last new term before it). Start again from there: more context first, shorter sentences,
fewer terms, only glossary words, one concrete example (a request and its answer, or a
test). Keep the `file:line` references. Then ask again as above.
