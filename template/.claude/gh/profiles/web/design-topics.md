# Profile web: Design topics

Design part 1, topic 4 (profile topics), after stack, domain model and interfaces:
- **Design system and tokens** — colours, type scale, spacing, radii, motion as tokens; the
  component library and what is built. With a Figma MCP server available, read the file's
  variables and components instead of guessing, and link the frames. Without one, the tokens
  file is the reference.
- **Screens and navigation** — the route map, layouts, which data each screen needs (the
  query per screen and the API operations it calls), loading strategy (SSR, streaming,
  client).
- **Clickable prototype** — static HTML (or a running localhost app) of the key screens with
  every state from the screen list, built with the chosen tokens, in
  `openspec/changes/<change>/notes/prototype/`. It is shown at the **plan review**. In `plannotator` it is
  annotated (Plannotator can annotate a running localhost app). In `terminal` the card gives
  the start command and URL. The approved prototype is the reference for visual baselines and
  for `ui-reviewer`.
- **Contract use** — the operations of `api/openapi.yaml` the UI calls. A missing or awkward
  operation is a contract change of the `backend` component, made in this same design.
- **Client-side state and caching** — what is cached, invalidated after which mutation,
  optimistic or not.

The plan review adds: the screen list with states, the prototype link, the token summary.
