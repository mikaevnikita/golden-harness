# Rule pack: evaluations as tests

For components whose results come from a large language model (LLM). The model is not
deterministic, so the code around it is tested with a fake model client and recorded
answers. This pack covers only that deterministic layer: every required test runs offline,
fast and the same way every time. Runs against a real model (quality thresholds, LLM judges)
are not part of the workflow yet.

## Rules
1. **One model client interface** (a port in the application layer). Production uses the
   provider adapter; tests use a fake that returns recorded or hand-written answers. No test
   in the normal suite calls a real model or needs a provider key.
2. **Recorded answers are fixtures** in the repository: real answers captured once per
   prompt version (with model ID and prompt version in the fixture), reviewed, with personal
   data removed. Re-recording is a deliberate step, never part of a normal test run.
3. **The expected behaviour of each LLM feature is written as scenarios** in the spec, as
   properties the code can check (valid schema, required field present, refused action),
   not as an exact string from the model.
4. **The prompt-building code is tested** on its own: given inputs, the rendered prompt
   (messages, tools, parameters) matches a stored snapshot. A diff in the snapshot is
   reviewed like a code change.
5. **The adapter is tested against the provider's format** with recorded HTTP responses
   (success, error, rate limit, malformed body), not against the live API.

## Required tests
- `RT:llm-app/evals/fake-client` — the suite runs with no network and no provider key; the
  model client is a fake (the test run fails if the real adapter is reached).
- `RT:llm-app/evals/recorded-answers` — for each LLM feature, recorded answers of the
  current prompt version pass through the real parsing and domain code and meet the spec's
  properties.
- `RT:llm-app/evals/prompt-snapshot` — the rendered prompt for fixture inputs matches its
  stored snapshot.
- `RT:llm-app/evals/adapter-contract` — the provider adapter maps recorded responses
  (success, error, rate limit, malformed body) to the right result or error.

## Tooling
The test runner of the stack with its snapshot support; an HTTP recording library of the
stack for the adapter. A network block in the test setup (or the stack's equivalent) for
`fake-client`.

## Review checklist
- No test needs a provider key or the network.
- Fixtures name the model ID and prompt version they were recorded with.
- A prompt change comes with an updated snapshot and, where the answers change, new
  recordings.
