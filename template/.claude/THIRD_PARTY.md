# Third-party text in the workflow

Parts of the workflow's agent and skill prompts are adapted (rewritten, shortened, merged with
our rules) from the projects below. Each adapted place carries a comment naming its source.
All are under the MIT License; the notices of the three whose text we adapted follow (the
rule ideas of fakegreen and red-green-mode were re-implemented without copying).

| Source | What we adapted | Where |
|---|---|---|
| obra/superpowers v7.0.2 — https://github.com/obra/superpowers | TDD rationalization table and red flags; claim → evidence before completion; receiving code review; builder check; rulings journal; report statuses | `agents/test-writer.md`, `agents/implementer.md`, `agents/plan-checker.md`, `skills/gh-shape`, `skills/gh-build`, `output-styles/owner-brief.md` |
| Probity (TDD Guard) — https://github.com/nizos/probity | "Green: minimum to pass" | `agents/implementer.md`, `agents/reviewer.md` |
| mattpocock/skills | `grilling`, `grill-with-docs`, `tdd`, `domain-modeling`, `codebase-design`, `diagnosing-bugs`, and `code-review` as a reference (vendored unchanged in `.claude/gh/vendor/mattpocock/`, licence there); the interview style of `/gh-shape` | `skills/gh-shape`, `skills/gh-design`, `skills/gh-fix`, `agents/test-writer.md`, `agents/reviewer.md` |
| fakegreen — https://github.com/fitzyracing1/fakegreen (MIT) | rule ideas only, re-implemented, no text or code copied: the rule names `assertion-weakened`, `test-env-special-case`, `error-swallowed`, `typecheck-weakened`, `ci-failure-ignored` and the high / low severity split | `gh/scripts/tamper_check.py` |
| red-green-mode — https://github.com/hidevinliu/red-green-mode (MIT) | rule ideas only, re-implemented: comparing assertion strength, sealing tests at the end of RED, reading failing test ids from the RED log | `gh/scripts/tamper_check.py` |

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
