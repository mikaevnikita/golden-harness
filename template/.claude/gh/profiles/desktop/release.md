# Profile desktop: Release

CI builds, signs and notarizes the package on each OS runner. The update feed is signed. The
release goes to a beta channel first, then stable. Rollback publishes the previous version as
a newer build number, because auto-update never downgrades. Release notes are shown in the
updater.
