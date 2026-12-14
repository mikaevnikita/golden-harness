# Vendored OWASP Secure Agent Playbook

Copies of two plugins of https://github.com/OWASP/secure-agent-playbook (version 0.2.11,
commit 65d4efd2cd0b081d52101e9708792b944e4ddebb). Project text CC-BY-4.0 (`LICENSE.md`, author
Chris Maenner and contributors); bundled data under its own licences (`THIRD_PARTY_NOTICES.md`:
ASVS 5.0, MASVS, MASTG, FIASSE, AISVS, LLM Top 10 — CC BY-SA 4.0; secure-code-prompts — MIT;
CWE — MITRE terms of use). Arcanum Prompt Injection Taxonomy (Jason Haddix) — CC BY 4.0,
credited in the files that use it.

Plugins: `plugins/code-security-skills/`, `plugins/ai-security-skills/`, unmodified, except
that three `references` symlinks (`skills/{securability-engineering,securability-engineering-review,security-guidance}/references`
→ the repository's root `data/`, not vendored) were left out. Repo-root `data/`, `scripts/`,
CI and examples were not vendored.

**Not enabled as plugins.** The workflow reads these files as a method through the security
kits (`.claude/gh/security-kits.md`); frontmatter tool grants and agent definitions here have
no effect. Vetted before vendoring (2026-12-13): every file read; no hooks, MCP servers,
scripts or hidden instructions. Active-testing sections (live requests, brute force, ZAP/Burp
active scans, garak, prompt-injection runs), the OpenCRE web lookup and the `ssrf-protect`
install hint are not followed (rules in the kit catalogue). Known upstream defect:
`plays/code-review-security.md` and the PRD skill cite ASVS 4 chapter numbers against ASVS 5
files — use the chapter titles, not the numbers.

To update: `vendor_update.py owasp <upstream> <commit>` in the golden-harness repository (see
its CONTRIBUTING.md), then read the new files in full.
