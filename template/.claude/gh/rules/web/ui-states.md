# Rule pack: UI states

For every UI component (web; mobile and desktop apply it too by listing it in their packs).
The screen list from shape names each screen's states; this pack makes them real.

## Rules
1. **Every screen and every data-driven region has all its states**: loading, empty, error,
   no access (forbidden / signed out), offline (when the app can be offline), and the normal
   state. Partial data (some items failed) is a state when the specs name it.
2. **Loading** shows a skeleton or spinner after a short delay (e.g. 300 ms), never a blank
   screen; it does not shift layout when content arrives.
3. **Empty** explains why it is empty and offers the next action (create, change filters).
4. **Error** says what failed in user terms, offers retry where it can help, keeps the user's
   input, and never shows internals (codes only as a support reference).
5. **No access** says so plainly and offers sign-in or a way back; it never shows a broken
   page or leaks what exists.
6. **Optimistic updates** roll back visibly when the server refuses.
7. **Double submit** is impossible: the action is disabled or idempotent while pending.
8. Text that may be long (names, translations) truncates with a full value available
   (tooltip, detail view), or wraps; it never overflows its container.

## Required tests
- `RT:web/ui-states/all-states-rendered` — a component test per data-driven screen renders
  each listed state (loading, empty, error, no access, offline) from a faked port, and checks
  the text and action of each.
- `RT:web/ui-states/error-keeps-input` — a failed submit keeps what the user typed.
- `RT:web/ui-states/no-double-submit` — a second click while pending sends nothing.

## Tooling
- Visual regression baselines per state (Playwright `toHaveScreenshot`, Storybook +
  Chromatic or Loki) after the owner approved the screen.
- `ui-reviewer` checks every state on screenshots; otherwise review only.

## Review checklist
- Every screen in the screen list has every state the shape named.
- Errors are in user terms; no stack traces or raw codes.
- Long text does not overflow.
