# gh-design: choosing the stack

Read by `/gh-design` part 1, topic 1, only while the skeleton is not built (the first change,
`Skeleton: not built yet` or `not adopted yet` at session start), or when the change needs a
new technology.

Write the options to `openspec/changes/<name>/notes/stack-options.md` as you go: for each
slice a table (option, pros, cons, fit for this task — the NFRs, the domain, the existing
code; maintenance — releases, licence, how common) and your recommendation with why. Show its path before the
first question.
- **Existing code:** find what is there (manifests, lock files, configs, CI) and show one
  table "slice → what is used → where seen". Ask only about the slices that are missing (no
  migrations tool, no metrics) or that break a rule, the same way as below. Keep what works:
  replacing a tool in an existing project is a change of its own.
- **Round 1 — language and runtime.** One `AskUserQuestion` question; before it, two or
  three lines on what in the requirements drives the choice (load, money, team, the
  existing code). 2–4 languages, the pinned version in the label, each description the main
  plus and the main minus **for this task**; your recommendation first.
- **Then one question per slice, up to 4 per call**, options only from the chosen
  language's ecosystem, 2–4 real alternatives each, description "+ … / − …" in one line,
  your recommendation first. The slices, in this order (skip what the service does not
  need and say why; a slice the framework already settles is shown, not asked): **the
  slices of the component's profile** (`.claude/gh/profiles/<profile>/stack-slices.md`; `backend`: HTTP framework, concurrency, database, data access, migrations, …,
  feature flags; `web`: framework, rendering, state, styling, component library, …). A
  change with several components runs language and slices per component; a shared
  contract tool is asked once.
- **Trial build.** A platform- or OS-specific library (a binding to an OS API: screen or
  sound capture, keychain, notifications, tray, a native SDK wrapper) is offered as an option
  only after it built. In a temporary folder outside the repository (`mktemp -d`), make the
  smallest program that uses the call the change needs, at the pinned toolchain, and build
  it for every target OS or SDK the change names (cross-target where the toolchain is
  installed). Nothing of it stays. An option that failed is dropped, with the error in one
  line in `notes/stack-options.md`. A target with no toolchain here is named in the option's
  description as not tried ("built for macOS; Windows not tried, no toolchain here"), so the
  owner approves knowing it. The same holds for a library proposed later, in part 2 or in
  build.
- Each answer is the owner's "yes" for that technology (WORKFLOW.md rule 5). After the last
  round: ADR `openspec/adr/0001-stack.md` (per slice: the choice, the alternatives
  considered, why; link `notes/stack-options.md`); the rows of *Approved stack* in
  `.claude/gh/PROJECT.md` (owner, date) are written right after the last answer: the answers
  are the owner's approval, and the skeleton is built from them before the plan review. Tools only some
  stages need (mutation, autotests, load) are proposed in part 2, when the stages are
  decided.
- **Then start the skeleton at once, in the background** (only while it is not built): the
  `skeleton-builder` subagent with `run_in_background`, brief `ahead` (`SKILL.md` → *Skeleton*);
  the stage stays `design`, and the guard lets only that subagent write the skeleton's
  paths meanwhile. Go on with topics 2–7 while it builds; do not read its logs.
