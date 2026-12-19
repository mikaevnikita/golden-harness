# Owner stop protocol

Every `/gh-*` command that ends at an owner stop runs it this way. A change has at most three
stops:

- **Plan review** (`/gh-design`; the short version in the `bug` lane, `/gh-fix`): one
  document, `openspec/changes/<change>/review.md`, over what is built, how and in what order.
- **Contract and domain review** (optional, chosen in the setup at the start of `/gh-shape`):
  after the plan review, the API contract (`api/…`) and the domain model, summed up in
  `<change>/contract-review.md`.
- **Acceptance** (`/gh-release`): the code.

The `chore` lane (`/gh-chore`, work no user sees) has one stop, acceptance, with a short card:
what changed, the checks, the diff and the PR text.
The `large` lane adds an **interim demo** in build (not an approval: the owner says "continue"
or redirects). Shape ends with one "here is what I understood, right?" question, not an
approval; verify findings are fixed in automatic rounds, and the owner is asked only when a fix
would change something approved or 2 rounds did not fix it.
The channel is `owner.channel` in `.claude/gh/defaults.ini` (`python3 .claude/gh/scripts/gh_quality.py get
owner.channel`). Only an explicit approval passes a stop. The same holds for the path guard:
`gh_guard.py unlock` runs only when the owner asked for it in their own words, quoted in
`--reason` (`.claude/gh/workflow/state.md`, *The owner's unlock of the guard*); a refusal is reported
on a card, never unlocked to save a question. An open unlock is a line on every card until it
closes (`python3 -I .claude/gh/scripts/gh_guard.py status --short`).

## 0. Asking the owner — always `AskUserQuestion`

Every question to the owner in this chat goes through the `AskUserQuestion` tool, in both
channels: the bootstrap questions, the change's scope and name, every interview question,
business edge cases, non-functional values, and the decisions of a stop in the `terminal`
channel. The one exception is the open "what do we build?" question below. A question to the
owner is not written as a numbered list in the
message: answers typed back (`ok, 2: B`) are easy to misread and are not recorded. This is
about questions to the owner only; a list in a document or a report is fine.

- **At most 4 questions per call, all independent.** A call holds only questions whose
  premises are already decided: none of them reads differently or loses its sense depending on
  the answer to another question of the same call or one not yet asked ("more than is left"
  waits for "may it be refunded in parts?"). More independent questions, or the follow-ups an
  answer opens → the next call right after the answers (round 2, 3, …). This is the
  frontier rule of `grilling`, which the shape interview follows; its numbered ❓/➡️ round
  format is replaced by these calls. What the files already answer is not asked: say it in
  two or three short lines before the call, with where you saw it.
- **Each question stands alone**: one full sentence ending with "?", plus the context needed to
  answer it cold (one or two sentences) in the same text. `header` ≤ 12 characters
  (`Zero bal.`, `Self pay`).
- **2–4 options**, mutually exclusive, in the chat language. Your recommendation is the
  **first** option, its label ending with ` (Recommended)`; exactly one per question. Each
  option's `description` says what follows from it (the status code, what is written, the
  cost). Never add an "Other" option: the tool adds it, and the owner types there.
- **What to build is an open question.** When neither the command's words nor the task file
  say what to build, ask it as one plain sentence in the chat ("Describe in your own words what
  you want to build or change.") and end the turn. No card and no made-up options: the owner's
  own words are the input. This is the one question asked without the tool.
- An answer that changes earlier answers → say so in one line and ask only what is now open.
- **Never ask a decided question again.** Before each call, check `notes/interview.md`,
  `notes/rulings.md`, the change's documents and the answers already given in this change. A
  question they answer is not asked: use the answer. A new question that would change an
  earlier answer is asked once, and its text quotes that answer and where it is recorded.
- **Tools in one question.** Several tools needed for one step (a toolchain, its linker, an
  installer builder) are asked as one question with the full list, never one question per tool.
- **Tests that touch the real OS.** A question about tests that use the real keychain,
  clipboard, windows, sound or permissions, or about the CI environment for them (a virtual
  display, a keyring service), also says what those tests do on the owner's machine when run
  there: they write to the real keychain, replace the clipboard, open windows, play sound or
  raise permission prompts.
- **Enough questions.** Every interview round offers, in every lane, the option "Enough
  questions — decide the rest yourself". Picked → no more rounds: the agent decides what is
  left and lists it in `acceptance.md` → `## Assumed for you` (shown in the plan review under
  *Decided for you*).
- Approval in the `terminal` channel: after the card, one `AskUserQuestion` call with the
  stop's decisions (each as above) and a last question "Approve the <stop>?" with
  `Approve (Recommended)` / `Changes needed`. In the `plannotator` channel the documents carry
  the decisions as `:::question` blocks (section 2); questions in chat still use the tool.

## 1. Card first

**The builder check runs before the plan review, once.** `plan-checker` reads the finished
documents right before `review.md` is assembled (unless the lane turns it off). What the
documents settle, the agent fixes and records as a ruling; what needs the owner goes to the
top of `review.md`, under *Decisions waiting for you*. Never a separate round of questions.

Send a card (output style `owner-brief`) in the chat language: line 1 = what is ready and
what you need; at most 5 one-line bullets; the decisions; the files to open. About 15 lines.
Reports, logs and evidence stay in files.

**Decisions** are listed on the card in one line each (what, your recommendation, the ADR) and
asked as described in section 0 (`terminal`) or as `:::question` blocks in the document
(`plannotator`).

**Acceptance also has "Try it"**: 2–5 copy-pasteable commands from a clean checkout that show the
change working (start the service, one request per new behaviour with the expected answer,
stop), taken from `.claude/gh/PROJECT.md` → *Commands* and checked by you before the card.
The first command reproduces the spec's example exactly (with the parameters that make it
deterministic: seed, rates, inputs), so the numbers match the scenario; other settings
follow on a second line. Other profiles
show what their *Try it / Demo* says: for UI components the start command and URL (or the
build) plus the link to the E2E evidence `index.md` (`.claude/gh/scripts/evidence_index.py`)
with at most 3 key screenshots inline, or screenshots or a short video of each new flow when
there is no E2E evidence; for a game a build to play; for a
smart contract the commands on a local fork or testnet.

## 2. Channel `plannotator`

- Documents (the plan review: `review.md`; the contract and domain review:
  `contract-review.md` and the `api/` files): the `plannotator` tool with
  `{"action": "annotate", "target": [<files>], "gate": true}`. CLI fallback:
  `plannotator annotate <files> --gate --json`. Put each pending decision into the main document
  as a `:::question` block (choices in natural order, `Recommended: <label>` on its own line).
  Approving the document without answering a question accepts its recommendation.
- Code (acceptance): the `plannotator` tool with `{"action": "review", "gate": true}`, run so the diff
  shown is exactly the PR: the change's branch against its base (`<base>...HEAD`, the one
  squashed commit of `/gh-release`). CLI fallback: `plannotator review --gate`.
- The call returns at once: end your turn and wait for the decision. Approved → continue.
  Annotated → address every annotation, then open the session again. A closed or dismissed
  session is not an approval.

## 3. Channel `terminal`

- Documents: the card plus the file paths; the owner opens them in their editor.
- Decisions and the approval: `AskUserQuestion`, as in section 0.
- Code (acceptance): the card with `git diff --stat <base>...` for the PR, 3–7 "look here"
  points with `file:line`, "Try it", the check results, the review findings, "verify found N,
  fixed in K rounds", what the agent decided, and the risks.
- Approval is the answer `Approve` (overridden decisions included). `Changes needed` or any
  typed note is feedback. At the plan review: **one agent** updates the sources, gate-plan runs
  again (and `plan-checker` when on), `review.md` is assembled again, the chat gets a short
  "what I changed", and build starts; the owner is asked again only when the fix brings
  something new (a new library, a contract change). At acceptance: address it and show the
  card again.

## 4. After approval

- Record it in the artefact: `Status: accepted by owner, <YYYY-MM-DD>, <stop>` (plan review:
  `## Status` of `plan.md`, in the `bug` lane of `test-plan.md`; contract review: `## Status`
  of `plan.md`; acceptance: `docs/release/<change>/pr.md`, the only one in the `chore` lane). Acceptance also names the approved
  commit (`release_clean.py approve`: `..., acceptance, commit <sha>`); the push goes only
  while HEAD still carries that code (`release_clean.py approved`), else a new acceptance.
  Status lines of changes started on an older version keep working.
- Switch the stage through `python3 -I .claude/gh/scripts/gh_phase.py set <stage>` (or the
  shell, `printf '<stage>\n' > .claude/phase`, for a forward move) and name the next command in
  one line.
- Commit only if the owner asks or the command says so.
