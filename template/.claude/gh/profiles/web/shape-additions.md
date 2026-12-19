# Profile web: Shape additions

For every change that touches a web component, shape also produces, still WHAT not HOW:
- **user flows**: the steps a user takes for each requirement (one mermaid flowchart or a
  numbered list per flow);
- **the screen list**: every screen or dialog the change adds or changes;
- **the states of every screen**: normal, empty, loading, error, no access, offline (when the
  app can be offline); which apply is asked as behaviour ("what does the user see when there
  are no orders yet?"); each state shows its real text, and every stop or refusal reason
  has its own state with the words the user reads;
- **low-fi wireframes**: one plain HTML file per screen (boxes, labels, real text, no styling
  beyond layout) in `openspec/changes/<change>/notes/wireframes/<screen>.html`, with every
  state reachable (tabs or `?state=` links). They are shown at the plan review: in `plannotator` they open
  for annotation; in `terminal` the card lists their paths and how to open them
  (`open notes/wireframes/<screen>.html`).
- Non-functional second pass: supported browsers and devices, breakpoints, languages and RTL,
  accessibility level (WCAG 2.2 AA by default), performance budgets (Core Web Vitals, JS per
  route), offline needs, analytics events.
