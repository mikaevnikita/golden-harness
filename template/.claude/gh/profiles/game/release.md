# Profile game: Release

CI builds per platform from a clean checkout and versions them by the tag. Save-format
migrations are tested from every released version. Builds go to a test branch first (Steam
beta branch, TestFlight, internal track), then the playtest, then release. Patch
notes. Rollback is the previous build on the store branch, and saves stay readable by it
(forward compatibility, or a refusal with a clear message).
