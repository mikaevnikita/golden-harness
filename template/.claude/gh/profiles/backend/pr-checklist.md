# Profile backend: PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- Migrations are backward compatible (the old version runs on the new schema), destructive steps
  ship alone and last, and the rollback is tested.
- No N+1 queries on the changed paths.
- `api/openapi.yaml` and config examples updated; new environment variables named in *What changed*.
