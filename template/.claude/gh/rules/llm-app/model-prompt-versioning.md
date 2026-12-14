# Rule pack: model and prompt versioning

For components whose behaviour depends on a model and a prompt. A changed prompt, model or
parameter is a change of behaviour and is handled like code. Based on OWASP Top 10 for LLM
Applications 2025 (LLM03 Supply Chain; https://genai.owasp.org/llm-top-10/).

## Rules
1. **The model is pinned** to an exact version ID in configuration, never a moving alias such
   as "latest". Changing it is a change of its own, with its own tests and an ADR.
2. **Prompts are files in the repository**, one per prompt, with a version (in the file name
   or a header). Prompts are not built from scattered string literals in code.
3. **Parameters are pinned with the prompt**: temperature, maximum tokens, tool list, output
   schema. They are part of the prompt version.
4. **The version travels with the call**: every log line or span of a model call names the
   model ID and the prompt version (`data-privacy.md`), and stored answers keep them.
5. **A prompt change runs the recorded tests** (`evals.md`) and is reviewed like code.
6. **Models and libraries come from approved sources**: provider SDKs and any downloaded
   model weights are pinned and listed in *Approved stack*.

## Required tests
- `RT:llm-app/model-prompt-versioning/pinned-model` — the configuration names exact model
  IDs; a check fails on an alias (e.g. `latest`) or an empty value.
- `RT:llm-app/model-prompt-versioning/prompt-files` — every prompt the code loads exists as a
  file with a version, and every prompt file is used (no orphans).
- `RT:llm-app/model-prompt-versioning/version-recorded` — with a fake model client, the
  request, the log line or span, and the stored answer carry the model ID and prompt version.

## Tooling
Review only, plus the required tests. The dependency pinning of the stack covers the SDKs.

## Review checklist
- No moving model alias anywhere in configuration.
- New or changed prompts are files with a new version.
- A model change has its own ADR.
