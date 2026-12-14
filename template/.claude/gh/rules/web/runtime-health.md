# Rule pack: runtime health

For web UI components. A screen can look right and still throw errors or lose requests. This
pack makes a clean console and a clean network part of every UI test of a scenario: the E2E
scenarios when the change has them, else the component tests.

## Rules
1. **A console error fails the test.** Any `console.error` and any uncaught exception or
   unhandled promise rejection while the scenario runs fails it (Playwright: listen to
   `page.on('console')` for type `error` and to `page.on('pageerror')`; component tests: a
   `console.error` spy that fails the test).
2. **A failed request fails the test.** Any `requestfailed` event, and any answer with a
   status of 400 or more that the scenario does not expect, fails it (Playwright:
   `page.on('requestfailed')` and `page.on('response')`; component tests: the mock server
   refuses unhandled requests, e.g. MSW `onUnhandledRequest: 'error'`).
3. **Expected errors are listed in the test, each with its reason.** A scenario that expects
   an error (the 401 of a signed-out user, the 500 the error state shows) lists it: what to
   match (the message, or method, URL and status) and one line why. The list lives in that
   test, never in a global ignore list. Third-party noise (an analytics script blocked in
   tests) is listed once in the shared test helper, also with its reason.
4. **An expected error that does not happen fails the test**, so stale entries do not hide new
   errors.
5. **The collected errors go to the scenario's evidence** (`console` and `network` of
   `evidence.json`), expected ones with their reason, so the report shows them.
6. Warnings are not failures, but a framework warning about a real bug (a missing `key`, a
   hydration mismatch, a state update after unmount) is fixed, not listed.

## Required tests
- `RT:web/runtime-health/console-clean` — every UI scenario test fails on a console error or
  an uncaught exception that it does not list as expected.
- `RT:web/runtime-health/network-clean` — every UI scenario test fails on a failed request or
  an unexpected 4xx/5xx answer.
- `RT:web/runtime-health/expected-errors-listed` — a scenario that provokes an error (signed
  out, server error) lists it with its reason, and fails when the error does not happen.

## Tooling
- Playwright listeners in a shared fixture of the E2E tests (one place, used by every test);
  a `console.error` spy and a strict mock server in the component test setup.
- `.claude/gh/scripts/evidence_index.py check` reports unexpected console and network errors
  from the evidence folders.

## Review checklist
- The shared fixture is used by every UI scenario test; no test turns it off.
- Every expected error has a reason that matches the scenario; no broad pattern (`.*`, any
  4xx).
- No framework warning about a real bug is listed as expected.
