# Rule pack: data and privacy with model providers

For components that send data to a model provider (a hosted API or a self-hosted model) and
keep prompts or answers anywhere: logs, traces, caches, training sets. Based on OWASP Top 10
for LLM Applications 2025 (LLM02 Sensitive Information Disclosure;
https://genai.owasp.org/llm-top-10/). Use with `common/observability.md` and
`common/external-integrations.md`.

## Rules
1. **Only needed data goes to the provider.** `design.md` → `## LLM` lists the data classes
   sent (e.g. names, e-mails, documents) and why. Personal data not needed for the answer is
   removed or masked before the call.
2. **The provider is an approved dependency** with its data terms known: region, retention,
   whether it trains on our data. The choice and the terms are recorded in design.
3. **Context belongs to one user.** Retrieved documents, history and caches are filtered by
   the user's access before they reach the prompt. One user's data never enters another
   user's prompt or cached answer.
4. **What is logged is decided in design.** By default logs and traces keep metadata only:
   model, prompt version, token counts, cost, latency, outcome. Full prompt and answer text is
   stored only when design says so, masked, with a retention period.
5. **Users can be forgotten.** Stored prompts, answers and embeddings of a user are deleted
   with the user's other data.

## Required tests
- `RT:llm-app/data-privacy/minimised-request` — with a fake model client that records its
  request, fixture data with personal fields sends only the fields design allows; the rest is
  removed or masked.
- `RT:llm-app/data-privacy/context-per-user` — documents and history of user B never appear
  in the recorded request made for user A, also with a shared cache.
- `RT:llm-app/data-privacy/no-text-in-logs` — a call with a fixture containing a marker
  string leaves the marker in no log line or span (unless design allows text, then only
  masked).
- `RT:llm-app/data-privacy/span-metadata` — each model call writes one log line or span with
  model, prompt version, token counts and outcome.

## Tooling
The log and trace tests of `common/observability.md`. Review only for the provider terms.

## Review checklist
- The data sent matches the list in `design.md` → `## LLM`.
- Access filtering happens before retrieval results reach the prompt.
- No prompt or answer text in logs unless design allows it, and then masked.
- Deleting a user deletes their stored prompts, answers and embeddings.
