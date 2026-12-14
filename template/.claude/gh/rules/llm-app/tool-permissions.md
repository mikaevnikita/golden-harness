# Rule pack: tools and agent permissions

For components where a large language model (LLM) can call tools or functions: search, read
or write data, send messages, run code, call other services (agents, function calling, MCP).
The model chooses the call; the code decides whether it runs. Based on OWASP Top 10 for LLM
Applications 2025 (LLM06 Excessive Agency; https://genai.owasp.org/llm-top-10/) and the OWASP
Agentic Security top 10. Tests use a fake model client that returns chosen tool calls.

## Rules
1. **An explicit allow-list of tools** per feature. A call to a tool not on the list is
   refused and logged.
2. **Arguments are validated by a schema** before the tool runs, like a request from outside:
   types, ranges, ownership of the IDs.
3. **A tool acts with the rights of the user** who started the request, not with a service
   account. The agent can never do what that user could not do through the normal API.
4. **Least privilege.** Each tool gets only the access it needs (read-only where possible,
   one table or one endpoint, no general "run SQL" or "run shell").
5. **Side effects need a human "yes".** An action that sends, pays, deletes, publishes or
   cannot be undone is shown to the user and runs only after their explicit confirmation in
   the product, not in the model's text. `design.md` → `## LLM` lists each tool with its
   rights, whether it can be undone and whether it needs confirmation.
6. **Bounded loops.** An agent loop has a step limit, a time limit and a token budget
   (`reliability-limits.md`); hitting one stops the run with a clear result.
7. **Tool calls with side effects are idempotent**: a retried or repeated call with the same
   key does the work once.
8. **No code or network access from model output** without a sandbox approved in design.

## Required tests
- `RT:llm-app/tool-permissions/allowlist` — a fake model calling a tool outside the list gets
  a refusal; the tool is not run.
- `RT:llm-app/tool-permissions/args-validated` — wrong, oversized and hostile arguments are
  refused before the tool runs.
- `RT:llm-app/tool-permissions/acts-as-user` — a fake model asking for a record of another
  user, or an admin action for a normal user, is refused by the access check.
- `RT:llm-app/tool-permissions/confirm-side-effects` — a tool call with a side effect is not
  run until the user confirms; a refusal or no answer leaves no change.
- `RT:llm-app/tool-permissions/step-limit` — a fake model that keeps calling tools stops at
  the step limit with a clear result.
- `RT:llm-app/tool-permissions/idempotent-call` — the same tool call with the same key twice
  makes one change.

## Tooling
Review only, plus the required tests. The security step reads agents and MCP code with the
`llm` kit (`.claude/gh/security-kits.md`).

## Review checklist
- The tool list in code matches `design.md` → `## LLM`.
- Every tool checks the calling user's rights itself.
- Every side effect waits for the user's confirmation outside the model.
- The loop has step, time and token limits.
