# Rule pack: model output handling

For components that use what a large language model (LLM) returns: show it, store it, parse
it, pass it on. Model output is untrusted input, even when the prompt was ours. Based on OWASP
Top 10 for LLM Applications 2025 (LLM05 Improper Output Handling, LLM02 Sensitive Information
Disclosure, LLM09 Misinformation; https://genai.owasp.org/llm-top-10/). Tests use a fake model
client with recorded or hand-written answers.

## Rules
1. **Structured output has a schema.** When code reads fields from the answer, the answer is
   requested in a structured form (JSON, tool call) and validated against a schema in the
   repository before use.
2. **Invalid output is rejected, not repaired by guessing.** A schema failure is one bounded
   retry at most (`reliability-limits.md`), then a clear error or the fallback. No regex
   "fixing" of half-valid JSON into business data.
3. **Output is never executed.** Model text never goes into `eval`, a shell, dynamic imports,
   SQL strings or templates as code. Values go through parameters, allow-lists and the
   normal escaping of the place they land in (HTML, Markdown links, file paths).
4. **Output is checked like user input** before it changes state: types, ranges, IDs that
   must belong to the current user, enum values.
5. **No data leaks through the answer.** Data the user may not see never enters the prompt
   (`data-privacy.md`); where that cannot be avoided, the answer is filtered before it leaves.
6. **Free text shown to people is marked as generated** where the product needs it, and
   factual answers that need a source show it or say they have none.

## Required tests
- `RT:llm-app/output-handling/schema-valid` — recorded valid answers parse into the domain
  type; recorded answers with a missing field, a wrong type and extra text around the JSON
  are rejected by the schema.
- `RT:llm-app/output-handling/reject-not-repair` — a fake model that always returns invalid
  output causes at most the allowed retries, then the error or fallback; nothing is stored.
- `RT:llm-app/output-handling/no-execution` — fake answers containing HTML/script, SQL,
  shell metacharacters and path traversal are stored and shown inert (escaped or refused),
  never run.
- `RT:llm-app/output-handling/ids-checked` — a fake answer naming another user's record ID
  is refused by the same access check as a user request.

## Tooling
A schema library of the stack (JSON Schema, Pydantic, Zod or similar). Semgrep rules for
`eval` and dynamic execution, as in `common/security-baseline.md`. The rest is review only.

## Review checklist
- Every place that reads model output validates it against a schema first.
- No path from model output to `eval`, shell, SQL text or an unescaped template.
- IDs and amounts from the model pass the same checks as user input.
- Invalid output ends in an error or the fallback, not a guess.
