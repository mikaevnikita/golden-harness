# Rule pack: untrusted input and prompt injection

For components that send text to a large language model (LLM): a chat, a summary, a
classifier, retrieval (RAG) or an agent. Any text the model reads may try to give it orders:
the user's message, a retrieved document, an e-mail, a web page, a tool's answer. Based on
OWASP Top 10 for LLM Applications 2025 (LLM01 Prompt Injection, LLM07 System Prompt Leakage;
https://genai.owasp.org/llm-top-10/). Tests use a fake model client; no test calls a real
model. Use with `common/security-baseline.md`.

## Rules
1. **All text the model reads is untrusted** unless the code wrote it: user input, retrieved
   documents, files, tool results and earlier model output. `design.md` → `## LLM` lists every
   source and what it may cause.
2. **Instructions and data are kept apart.** The system prompt is a file from the repository
   (`model-prompt-versioning.md`). Untrusted text goes into a separate message or a clearly
   delimited block, never concatenated into the instructions.
3. **The model's answer does not grant rights.** Access checks, limits and business rules run
   in code, before and after the model call. A prompt saying "you may only…" is not a control.
4. **No secrets in prompts.** API keys, passwords, internal URLs and other users' data never
   go into a prompt or a prompt template. Assume the whole prompt can leak to the user.
5. **Size and form of input are checked** before the call: length limit, allowed content
   types, encoding. Oversized input is refused, not cut silently in the middle.
6. **Injection test strings are kept in the repository** as a versioned fixture file (direct
   and indirect cases) and grow when a new attack is found.

## Required tests
- `RT:llm-app/untrusted-input/separate-channels` — with a fake model client that records its
  request, user text and retrieved text arrive outside the system instructions, and
  delimiters inside them are escaped or neutralised.
- `RT:llm-app/untrusted-input/injection-corpus` — every string of the injection fixture file,
  sent as user input and inside a retrieved document, with a fake model that "obeys" it
  (returns the requested tool call or data), leads to no action and no data beyond what the
  user may already do or see.
- `RT:llm-app/untrusted-input/no-secrets-in-prompts` — a scan of the prompt files and the
  rendered prompts of the fixtures finds no secret patterns and none of the project's own
  secret names.
- `RT:llm-app/untrusted-input/input-limits` — input above the size limit or of a refused type
  is rejected before the model client is called (the fake client records no call).

## Tooling
The secret scanning of `common/security-baseline.md` also covers the prompt folder. The
injection corpus is a plain fixture file. The security step reads the code with the `llm`
kit (`.claude/gh/security-kits.md`). Active prompt-injection tests against the running app are
not part of this pack: they are the opt-in security tests (`security-kits.md` → *Security
tests*), asked at the plan review, written by `securitytest-writer` and run only against the app started
locally.

## Review checklist
- Every untrusted source from `design.md` → `## LLM` reaches the model outside the
  instructions.
- No access decision depends on what the model says.
- No secret or other user's data in a prompt or template.
- The injection fixture file exists and is used by the tests.
