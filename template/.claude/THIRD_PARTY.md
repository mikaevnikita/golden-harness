# Third-party text in the workflow

Parts of the workflow's agent and skill prompts are adapted (rewritten, shortened, merged with
our rules) from the projects below. Where an agent adapts a method, it names the source; `guide/borrowed.md` in the golden-harness repository lists every place.
These three are under the MIT License; their notices follow. Six more MIT projects gave rule
or method ideas only (fakegreen, red-green-mode, addyosmani/agent-skills, ui-ux-pro-max-skill,
Understand Anything, BMAD-METHOD): re-implemented or written in our own words without copying, so no notice
is needed. The vendored copies are
listed after the notices.

| Source | What we adapted | Where |
|---|---|---|
| obra/superpowers v7.0.2 — https://github.com/obra/superpowers | TDD rationalization table and red flags; claim → evidence before completion; receiving code review; builder check; rulings journal; report statuses | `agents/test-writer.md`, `agents/implementer.md`, `agents/plan-checker.md`, `skills/gh-shape`, `skills/gh-build`, `output-styles/owner-brief.md` |
| Probity (TDD Guard) — https://github.com/nizos/probity | "Green: minimum to pass" | `agents/implementer.md`, `agents/reviewer.md` |
| mattpocock/skills | `grilling`, `grill-with-docs`, `tdd`, `domain-modeling`, `codebase-design`, `diagnosing-bugs`, and, as references, `code-review`, `to-tickets`, `wait-what` (vendored unchanged in `.claude/gh/vendor/mattpocock/`, licence there); the interview style of `/gh-shape`; the task slicing of `to-tickets`; the explanation style of `wait-what` | `skills/gh-shape`, `skills/gh-design`, `skills/gh-fix`, `skills/gh-explain`, `agents/test-writer.md`, `agents/reviewer.md`, `agents/planner.md` |
| fakegreen — https://github.com/fitzyracing1/fakegreen (MIT) | rule ideas only, re-implemented, no text or code copied: the rule names `assertion-weakened`, `test-env-special-case`, `error-swallowed`, `typecheck-weakened`, `ci-failure-ignored` and the high / low severity split | `gh/scripts/tamper_check.py` |
| red-green-mode — https://github.com/hidevinliu/red-green-mode (MIT) | rule ideas only, re-implemented: comparing assertion strength, sealing tests at the end of RED, reading failing test ids from the RED log | `gh/scripts/tamper_check.py` |
| addyosmani/agent-skills — https://github.com/addyosmani/agent-skills (MIT) | rule ideas only, in our own words: checking a dependency upgrade against its changelog and lock-file diff, one upgrade at a time, and keeping defects of the base apart from the change's findings (`code-review-and-quality`); a required "out of scope" list in what the owner approves (`interview-me`); the reviewer's structure check (`code-review-and-quality`); idempotency keys from the operation, body hash, in-flight duplicates and key retention (`api-and-interface-design`); expand/contract migrations, batched backfills, online indexes, a tested rollback (`deprecation-and-migration`); at least 3 runs, a gain only beyond the noise, a list of dropped attempts, cache keys with the viewer, stampede, pool size per instance count (`performance-optimization`); deletion by a computed path, trust by author, rotate a leaked secret first (`security-and-hardening`); a scanner that exits 0 on findings and gate canaries — a gate's real command run against a known violation and a clean control (`constraint-driven-development`) | `agents/reviewer.md`, `agents/ui-reviewer.md`, `agents/planner.md`, `agents/check-perf.md`, `gh/scripts/review_check.py`, `gh/scripts/trace_check.py`, `skills/gh-shape`, `skills/gh-fix`, `gh/skeleton.md`, `gh/adopt.md`, `gh/scripts/gate_canary.py`, `gh/rules/backend/http-api.md`, `gh/rules/backend/schema-migrations.md`, `gh/rules/backend/db-concurrency.md`, `gh/rules/backend/queues-workers.md`, `gh/rules/common/external-integrations.md`, `gh/rules/common/security-baseline.md`, `gh/rules/domain/fintech/payments.md`, `openspec/schemas/tdd-clean/templates/acceptance.md` |
| ui-ux-pro-max-skill — https://github.com/nextlevelbuilder/ui-ux-pro-max-skill (MIT), commit `2fb3173ce9dced5df78755fd71c1bbee421c6701` | rule ideas only, in our own words, checked against WCAG 2.2: one icon set, vector icons and no emoji, one style and stroke, icon tokens, official brand logos, 3:1 icons and borders, dividers and state parity in every theme, measured scrims, states without layout shift | `gh/rules/web/visual-consistency.md`, `agents/ui-reviewer.md` |
| BMAD-METHOD — https://github.com/bmad-code-org/BMAD-METHOD (MIT) | method idea only, re-implemented, no text or code copied: an advisory spec lint that flags vague words and contradictory scenarios before approval (`spec_lint`); existing code described without the goal before the goal is applied (deep-recon research firewall) | `gh/scripts/spec_lint.py`, `gh/spec-lint/`, `skills/gh-shape` |
| Understand Anything — https://github.com/KnowifyLab/Understand-Anything, commit `87c1ae9` (MIT, © Yuxiang Lin and Infinite Universe, Inc.) | method only, adapted, not vendored, no text or code copied: a project tour in dependency order, the layer map, business flows traced through the code, a level per reader, refreshing only what changed since the recorded commit; its plugin, graph, hooks and dashboard are not used | `skills/gh-tour` |

## Vendored copies

`.claude/gh/vendor/` holds unmodified copies of the projects below. Each folder keeps the
upstream licence and a `NOTICE.md` with the pinned commit and what was left out; keep both
when you redistribute. `MANIFEST.sha256` there lists the sha256 of every vendored file.

| Source | Licence | What is vendored | How the workflow uses it |
|---|---|---|---|
| Trail of Bits skills — https://github.com/trailofbits/skills, commits `149d7b21f4067765b82e67029730b42d228ef4b4` (insecure-defaults, sharp-edges, static-analysis, fp-check) and `c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5` (building-secure-contracts, entry-point-analyzer). Copyright Trail of Bits and the authors named in each plugin's `plugin.json` | CC-BY-SA-4.0, full text in `gh/vendor/trailofbits/LICENSE` | six plugins, unchanged except that their upstream `tests/` folders are left out; only `trailofbits/.claude-plugin/marketplace.json` is ours | `insecure-defaults`, `sharp-edges`, `static-analysis` are plugins enabled only while security is on (`gh/scripts/gh_quality.py plugins`); the fp-check method and the smart-contract plugins are read as files (`gh/security-kits.md`, `skills/gh-build` section 3, `gh/scripts/security_check.py`) |
| OWASP Secure Agent Playbook — https://github.com/OWASP/secure-agent-playbook, version 0.2.11, commit `65d4efd2cd0b081d52101e9708792b944e4ddebb`. Author Chris Maenner and contributors | project text CC-BY-4.0 (`gh/vendor/owasp/LICENSE.md`); bundled data under its own licences, listed in `gh/vendor/owasp/THIRD_PARTY_NOTICES.md` (OWASP standards CC BY-SA 4.0, SecCodePrompts MIT, CWE under MITRE's terms of use, Arcanum Prompt Injection Taxonomy CC BY 4.0) | plugins `code-security-skills` and `ai-security-skills`, unchanged except three `references` symlinks left out | not enabled as plugins; read as files by the security kits (`gh/security-kits.md`) |
| Karpathy guidelines — https://github.com/forrestchang/andrej-karpathy-skills (now shown as `multica-ai/andrej-karpathy-skills`), commit `2c606141936f1eeef17fa3043a72095b4765b9c2` | MIT, as declared in the upstream `README.md` and `plugin.json`; the upstream has no LICENSE file at this commit, so no copyright line is known | `SKILL.md` and `README.md`, unchanged | not enabled; its four principles are adapted as rules 1–4 of `gh/WORKFLOW.md` section 1 |
| mattpocock/skills — see the table above | MIT, `gh/vendor/mattpocock/LICENSE` | listed in `gh/vendor/mattpocock/NOTICE.md` | see the table above |

Some rule packs (`gh/rules/common/security-baseline.md`, `gh/rules/mobile/security.md`, `gh/rules/mobile/secure-storage.md`,
`gh/rules/web/web-security.md`, `gh/rules/smart-contract/contract-security.md`) summarise
OWASP standards (ASVS, MASVS, the Cheat Sheet Series, the Smart Contract Top 10) in our own
words; each pack names and links its source.

## Dependencies, not vendored

| Source | Licence | How the workflow uses it |
|---|---|---|
| OpenSpec (`@fission-ai/openspec` on npm) — https://github.com/Fission-AI/OpenSpec. Copyright (c) 2025 Fission AI Inc | MIT (the upstream `LICENSE` and the npm `license` field) | not vendored: bootstrap installs a pinned version after the owner's yes (`gh/bootstrap.md` step 3); the workflow runs its CLI and ships its own schema `tdd-clean` |

## obra/superpowers

MIT License

Copyright (c) 2025 Jesse Vincent

Permission is hereby granted, free of charge, to any person obtaining a copy of this software
and associated documentation files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Probity (TDD Guard)

MIT License

Copyright (c) 2025–2026 Nizar Selander

Permission is hereby granted, free of charge, to any person obtaining a copy of this software
and associated documentation files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
