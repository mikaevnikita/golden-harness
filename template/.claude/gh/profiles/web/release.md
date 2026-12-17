# Profile web: Release

Build artefacts per environment with the environment's public config only. Deploy to preview
first (preview URLs per PR where hosting allows), then production. Cache-busting file names;
the HTML not cached long. Rollback is redeploying the previous build. A flag turns the
behaviour off without a deploy.
