# Rule pack: reliability, limits and cost

For components that call a large language model (LLM) over the network. Model calls are slow,
fail often, cost money per token and can loop. Based on OWASP Top 10 for LLM Applications 2025
(LLM10 Unbounded Consumption; https://genai.owasp.org/llm-top-10/). Use with
`common/external-integrations.md`. Tests use a fake model client that can be slow, fail or
return token counts.

## Rules
1. **Every model call has a timeout**, set in configuration, shorter than the timeout of the
   request that waits for it.
2. **Retries are bounded** with backoff and jitter, only for errors that may pass (timeouts,
   rate limits, server errors), never for a refused or invalid request.
3. **A fallback is decided in design**: a second model, a cached or simpler answer, or a clear
   message to the user. A failed model never leaves the user waiting without an end.
4. **Token limits per request**: a ceiling on input and output tokens; a request over the
   input ceiling is refused before the call.
5. **Limits per user and in total**: a rate limit per user or tenant and a daily cost budget
   with an alert; at the budget the feature stops or degrades as design says.
6. **Idempotency**: a request that triggers a paid or side-effect call carries a key; a retry
   by the client does not call the model or the tool again for the same key.
7. **Streaming ends cleanly**: a cancelled or broken stream stops the model call and is not
   stored as a full answer.

## Required tests
- `RT:llm-app/reliability-limits/timeout` — a fake model slower than the timeout ends the
  call at the timeout and returns the fallback.
- `RT:llm-app/reliability-limits/bounded-retries` — a fake model failing with a retryable
  error is called at most the configured number of times; a non-retryable error is not
  retried.
- `RT:llm-app/reliability-limits/fallback` — when the main model is unavailable, the fallback
  answers, or the user gets the message design describes.
- `RT:llm-app/reliability-limits/token-ceiling` — input over the token ceiling is refused
  before the fake client is called; the output limit is passed in the request.
- `RT:llm-app/reliability-limits/rate-and-budget` — a user over the rate limit gets a refusal;
  with the day's cost at the budget (fake token counts), calls stop or degrade and the alert
  is raised.
- `RT:llm-app/reliability-limits/idempotent-request` — the same request key twice makes one
  model call and returns the same result.

## Tooling
Review only, plus the required tests. Timeouts, retry counts, ceilings and budgets live in
configuration, not in code.

## Review checklist
- Every model call has a timeout and bounded retries.
- Token ceilings, rate limits and the budget come from configuration and are enforced.
- The fallback in code is the one in `design.md` → `## LLM`.
- Retries and repeats are idempotent.
