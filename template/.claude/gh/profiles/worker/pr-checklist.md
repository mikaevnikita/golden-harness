# Profile worker: PR checklist

Added to the *Checklist* of the PR description (`.claude/gh/pr-template.md`), each only when it
applies and is true:
- Old and new messages can coexist during the deployment.
- Retries are idempotent on the changed handlers.
- Backfill or reprocessing, if any, named in *What changed* with how to stop it.
