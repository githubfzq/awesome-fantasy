# Neo-tree directory launch and toggle conflicts

## Symptom

Starting AstroNvim with a directory argument, opening a file from Neo-tree, then pressing `<Leader>e` can log errors such as:

- `debounce filesystem_navigate ... Invalid window id`
- `Vim:E95: Buffer with this name already exists`

## Root cause

Inspect the effective setting with:

```vim
:lua print(require("neo-tree").config.filesystem.hijack_netrw_behavior)
```

With `open_current`, launching Neovim on a directory can place Neo-tree in the current editor window. Opening a file from that tree reuses the window, leaving a filesystem state keyed to the old current-window position. AstroNvim's `<Leader>e` then toggles the normal left sidebar state. The stale current-position state and the new sidebar state can race during navigation and try to reuse the same tree buffer/window inconsistently.

## Fix

Override the Neo-tree spec with the option nested under `filesystem`:

```lua
return {
  "nvim-neo-tree/neo-tree.nvim",
  opts = {
    filesystem = {
      hijack_netrw_behavior = "open_default",
    },
  },
}
```

The nesting matters: placing `hijack_netrw_behavior` directly under `opts` does not override `config.filesystem.hijack_netrw_behavior`.

## Verification

1. Confirm the effective value is `open_default` in a fresh AstroNvim process.
2. In a real terminal UI, launch AstroNvim with a project directory argument.
3. Open a README from the file tree, press `<Leader>e` to close the tree, then press it again to reopen.
4. Compare the Neo-tree log before and after; the sequence should complete without new debounce, invalid-window, or duplicate-buffer errors.

Use a real TUI for this check because headless Neovim does not faithfully exercise split-window lifecycle behavior. If the config enables session autosave, preserve and restore the existing session files around disposable reproductions.
