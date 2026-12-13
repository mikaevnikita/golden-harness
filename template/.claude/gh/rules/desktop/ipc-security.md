# Rule pack: IPC security

For desktop apps with a privileged process and a UI process (Electron, Tauri, webview shells)
or any local IPC (sockets, named pipes, XPC). Summarises the Electron security checklist
(https://www.electronjs.org/docs/latest/tutorial/security) and Tauri's capability model
(https://v2.tauri.app/security/), not fetched at run time.

## Rules
1. **The renderer is untrusted.** Electron: `contextIsolation: true`, `nodeIntegration: false`,
   `sandbox: true`, no `remote` module. Tauri: commands exposed only through capabilities, the
   narrowest scope.
2. **A small, typed IPC surface**: one preload / command per operation the UI needs, with
   validated arguments; never a generic "run this" or "read this path" channel.
3. **Validate the sender** (`event.senderFrame` origin) and every argument in the main process.
4. **No remote content with privileges**: the app loads only its own bundled pages in
   privileged windows; external links open in the system browser (`shell.openExternal` only
   for allow-listed schemes).
5. **CSP** in every window (see `web/web-security.md`).
6. **Local servers and sockets** bind to localhost or a pipe with OS permissions, require a
   per-session token, and are off unless the specs need them.
7. **File access** from the UI goes through OS dialogs or an allow-listed folder; paths from the
   renderer are canonicalised and checked against it.

## Required tests
- `RT:desktop/ipc-security/hostile-arguments` — every IPC handler refuses malformed and hostile
  arguments (path traversal, wrong types) without side effects.
- `RT:desktop/ipc-security/window-settings` — a test asserts the security settings of every
  window (context isolation, sandbox, no node integration) or Tauri capabilities.
- `RT:desktop/ipc-security/external-links` — a link to an external or `file:` URL does not
  navigate a privileged window.

## Tooling
- Electronegativity (Electron) in `make -f .claude/gh/gh.mk lint`; Tauri capability files reviewed; Semgrep rules.
- Otherwise review only.

## Review checklist
- New IPC channel: typed, validated, minimal.
- Window settings unchanged or tightened.
- No new remote content in a privileged window.
