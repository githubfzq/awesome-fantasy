---
name: neovim-plugin-troubleshooting
description: Use when debugging Neovim plugin runtime failures.
version: 1.0.0
license: MIT
author: Hermes Agent
metadata:
  hermes:
    tags: [neovim, astronvim, plugins, debugging, lua]
---

# Neovim Plugin Troubleshooting

## When to use

Use for Neovim/AstroNvim plugin runtime failures: window or buffer errors, keymaps that open the wrong UI, parser or tool execution problems, startup issues, and plugin interactions that appear only in a project or terminal session.

## Workflow

1. **Capture the complete evidence.** Read the plugin's own log and Neovim's state log. Preserve the full error, timestamp, file and line references. A short `debounce` prefix is only a wrapper; continue to the inner error.
2. **Inspect the installed code and effective settings.** Read the exact installed plugin version and the code around the failing line. Query the running configuration from Neovim itself (for example, `require("neo-tree").config.filesystem.hijack_netrw_behavior`) rather than assuming a user spec was applied. Confirm Lazy's merged plugin spec when an override appears ineffective.
3. **Reproduce the user's sequence.** Include how Neovim was launched, its working directory, the file opened, and the key sequence. Prefer a real TUI in tmux for split/window lifecycle bugs; headless mode often cannot reproduce UI autocmd races. Record a baseline log, run the sequence once, and compare only newly appended entries.
4. **Trace state across the failing boundary.** For UI issues, inspect tab/window IDs, buffer IDs/names/filetypes, plugin state IDs, and cwd before and after each action. For tool execution, inspect `vim.env.PATH` and `vim.fn.exepath()` from the actual Neovim process. Find the first state divergence before changing settings.
5. **Fix through the user's config.** Add a narrowly scoped Lazy plugin spec under `lua/plugins/` and use the exact nested option structure expected by the plugin. Avoid editing plugin-manager checkout files. Check the merged spec and effective runtime config after restarting Neovim.
6. **Verify the same workflow.** Repeat the original launch, navigation, and key actions in a fresh process. Confirm the feature works and that the plugin log gained no new matching errors. Do not infer success from a config file merely existing.

## UI reproduction and user data

- Before launching disposable TUI reproductions, identify session autosave and any session files that may be overwritten. Preserve and restore pre-existing session state around the reproduction.
- Do not modify project files or clear plugin/session data just to create a clean repro. Use a disposable tmux session and close it after verification.
- Prefer small option changes that align plugin states. Avoid workarounds that only suppress the logger while leaving invalid state transitions intact.

## Configuration pattern

A user plugin spec should target the plugin identity and keep settings nested exactly as the plugin expects. Example shape:

```lua
return {
  "owner/plugin.nvim",
  opts = {
    subsystem = {
      option = "value",
    },
  },
}
```

After restart, query the effective option in Neovim; a correctly formatted file may still be ignored or merged with a higher-priority default.

## References

- See `references/neo-tree-directory-toggle.md` for the AstroNvim directory-launch / Neo-tree `<Leader>e` window-state conflict, its repro, and verified configuration fix.
