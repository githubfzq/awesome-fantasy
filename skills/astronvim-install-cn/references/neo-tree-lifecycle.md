# neo-tree internals for AstroNvim debugging

Depth for the `astronvim-install-cn` skill: the exact files, functions and config entry
points behind neo-tree lifecycle errors, tree-root selection and keymap overrides.

## File map
- Plugin checkout: `~/.local/share/astronvim/lazy/neo-tree.nvim`
- nui checkout: `~/.local/share/astronvim/lazy/nui.nvim`
- Log: `~/.local/share/astronvim/neo-tree.nvim.log` (`[ERROR]` / `[WARN]` lines, timestamps)
- User spec + patch loader: `~/.config/astronvim/lua/plugins/neo-tree.lua`
- Stored patches: `~/.config/astronvim/patches/`
- AstroNvim's neo-tree spec (defines `<Leader>e`): `~/.local/share/astronvim/lazy/AstroNvim/lua/astronvim/plugins/neo-tree.lua`
- astrocore rooter: `~/.local/share/astronvim/lazy/astrocore/lua/astrocore/rooter.lua`
- astrocore mappings: `~/.local/share/astronvim/lazy/astrocore/lua/astrocore/init.lua` (`set_mappings`, fed from `M.config.mappings`)

## Buffer identity
- Tree buffers are named `<cwd>/neo-tree <source> [<id>]` - the stored name is cwd-absolute.
- `vim.fn.bufnr(name)` treats its argument as a PATTERN: `[1007]` is a character class, so
  the lookup can return an unrelated buffer or none. Find buffers by exact name via
  `nvim_list_bufs()` + `nvim_buf_get_name()`.
- `assign_buffer()` / `setup_buffer()` in `lua/neo-tree/ui/renderer.lua` own the naming;
  `nvim_buf_set_name()` onto a taken name raises `Vim:E95`.

## Two independent error classes
| Symptom | Site | Mechanism |
|---|---|---|
| `Vim:E95: Buffer with this name already exists` | `renderer.lua` `setup_buffer()` | a stale tree buffer still holds the name; a second buffer is created and renamed onto it |
| `Invalid window id` | `nui/split/init.lua` `nvim_set_current_win(self.winid)` | the window was closed (session cleanup deleting a live buffer, or `close_if_last_window`) before nui used its winid |

`clean_invalid_neotree_buffers()` runs on `SessionLoadPost` and deletes buffers whose name
matches `neo%-tree [^ ]+ %[%d+]` but which lack the `neo_tree_source` buffer variable.
`setup_buffer()` used to name the buffer before setting that variable, so a session restore
could delete the LIVE buffer in between; deleting a displayed buffer closes its window.

## Window lifetime
- nui's `Split:mount()` returns with a valid `self.winid`.
- neo-tree's `close_if_last_window` schedules `vim.cmd("q!")` on `WinClosed`, so the window
  may be closed AFTER mount returns. A guard that warns at that point fires on every open
  and drops `state.bufnr`. Log at debug level there.

## Tree-root selection
- filesystem source: `bind_to_cwd = true` (default) -> root = vim cwd.
- `follow_current_file` reveals the file only if it is under the root
  (`path_to_reveal:sub(1, #state.path) == state.path`).
- `reveal_force_cwd=true` switches the root only when the file is OUTSIDE the cwd.
- `require("neo-tree.command").execute({...})` fields: `action` (`close`/`focus`/`show`),
  `source`, `position`, `toggle` (flag), `dir`, `reveal`, `reveal_file`,
  `reveal_force_cwd`, `selector`, `git_base`.

## AstroNvim keymap entry point
- AstroNvim's neo-tree spec registers an astrocore sub-spec whose `opts` sets
  `opts.mappings.n["<Leader>e"] = { "<Cmd>Neotree toggle<CR>" }`.
- astrocore applies `M.config.mappings` after other plugins' `config` hooks, so a
  `vim.keymap.set` in a user plugin spec's `config` is overwritten.
- Always confirm the live mapping with `vim.fn.maparg("<Leader>e", "n")`.

## Verification recipe (real TUI, not headless)
1. `tmux new-session -d -s <name> -c <cwd> 'astronvim --listen <sock> <file>'`; wait ~10s.
2. Send the REAL leader key (Space in the AstroNvim template) then `e`.
3. Read the log delta (capture the byte offset before the press) and `tmux capture-pane`.
4. Delete the socket and any swap files between runs; a stale socket makes
   `nvim --server ... --remote-expr` hang.
5. A/B a suspected own-patch regression by reverting the patched file and reproducing.
