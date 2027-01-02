# Native macOS apps with sparse AX (WeChat, QQ, tray apps)

Read alongside `MACOS.md`. Some native macOS apps expose almost no AX:
`get_window_state` comes back `degraded: true` (0–22 elements),
message/list content is not AX text, and the app HIDES its main window
instead of closing it.

## Hidden main window

- `launch_app` reports `window_ready: true` yet WindowServer keeps
  `is_on_screen: false` (tray-only state). `bring_to_front` activates
  the process but does NOT reopen a hidden window.
- When the user explicitly asked to open the app, send the reopen event
  with `open -a <App>` — the narrow "user asked for frontmost"
  carve-out (same event a Dock click sends). Verify with `list_windows`
  → `is_on_screen: true`.
- Until the window is on screen, pixel actions fail
  `off_space_or_ax_unresolved` and screenshot contexts never register —
  fix visibility first, don't retry the action.

## Window pulled into the macOS 27 WindowManager strip

- A window shrunk into the left-edge strip reports a tiny frame (e.g.
  118×152) in `list_windows` while the AX tree still reports the full
  bounds. Pixel actions then fail with
  `lies outside window ...'s 118×152 pt frame`.
- Restore by AX-pressing the window's zoom button — the rightmost of
  the three traffic-light `AXButton ''` elements (bounds order:
  close, minimize, zoom). AX works on the shrunken window in place; the
  window comes back (often zoomed to full screen).
- The left-edge thumbnail strip belongs to `WindowManager` (not Dock):
  clicking it switches stages, not apps.

## Scrolling: the keystroke route is NOT scrolling

- `scroll` without `x,y` synthesizes arrow/PageUp keys. In a chat app
  the arrows move the conversation selection — they switch chats
  instead of scrolling the message list. Never use it on a chat window.
- Use the targeted wheel form: `scroll({pid, window_id, x, y, direction,
  amount})` with `x,y` in window-local pixels of the `get_window_state`
  screenshot (centre of the message list).
- The wheel form only works in the SAME MCP session as the
  `get_window_state` that captured the window: one-shot
  `cua-driver call` invocations fail `screenshot_context_missing`
  (`reason: other_session` when the Hermes `computer_use` plugin's
  session owns the window). Run `scripts/mcp_scroll.py` (one stdio
  `cua-driver mcp` connection: read → wheel → screenshot).
- The initial read MUST include a screenshot, or the first scroll fails
  `No screenshot frame for window`.
- Read content from screenshots, not AX: save `get_window_state`
  screenshots to files and read them with vision. ~8–12 wheel notches
  per capture gives overlapping pages for reconstructing history.
- Recovering from an accidental conversation switch: press the opposite
  arrow once, then verify the chat title via the `AXStaticText` of the
  chat name before continuing.

## Coordinate spaces (Hermes `computer_use` plugin + desktop scope)

- `computer_use` `coordinate=[x,y]` clicks/keys take **native desktop
  points** (window-bounds space, e.g. 1512×982), NOT the plugin's
  screenshot pixels (e.g. 1456×1071 with padding) — the capture
  response carries the hint (`estimated scale ~1.18x`). Derive click
  points from element bounds, not from eyeballed screenshot pixels.
- `scope:"desktop"` clicks (`cua-driver call click '{"scope":"desktop","x":..,"y":..}'`)
  take **true desktop pixels** (3024×1964 on Retina = logical × 2).
  `get_desktop_state` screenshots are downscaled (e.g. 1366×887):
  multiply screenshot coords by ~2.21 before clicking, and re-capture to
  verify. A click landing on a `WindowManager` overlay is refused —
  retry the same call with `delivery_mode:"foreground"`.
- `get_desktop_state` returns `screenshot_png_b64` inline: never print
  the raw JSON — pass `screenshot_out_file` and read the file.
