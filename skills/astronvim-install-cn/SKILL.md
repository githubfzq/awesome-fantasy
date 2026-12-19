---
name: astronvim-install-cn
description: Use when installing or troubleshooting AstroNvim on Linux.
version: 1.1.0
license: MIT
author: Hermes Agent
metadata:
  hermes:
    tags: [astronvim, neovim, china, mirrors, installation]
---

## When to Use
Use when installing or troubleshooting AstroNvim on Linux, especially when GitHub assets or plugin dependencies are slow or blocked on a China-region network.

Note on naming: the project is **AstroNvim**; the official docs' isolated-install alias is
`astronvim="NVIM_APPNAME=astronvim nvim"`. "AstroVim" (without the n) was the pre-rename name
of the project and is not a current official identifier — the old github.com/astrovim org and
AstroNvim/astrovim repo no longer exist.

This skill also covers debugging AstroNvim plugin behaviour after installation: neo-tree
lifecycle errors, tree-root selection, keymap overrides, and durable local patches to plugin
checkouts. The neo-tree internals, exact file paths and verification recipe live in
`references/neo-tree-lifecycle.md`; read it before touching neo-tree or nui internals.

# Installing AstroNvim with China mirrors (official flow)

## Steps that work
1. Read the official docs first: `https://docs.astronvim.com/` (Getting Started) and
   `https://docs.astronvim.com/reference/alt_install/` (headless + isolated install).
   Requirements listed by AstroNvim: Neovim >= 0.11 stable, tree-sitter CLI, C compiler,
   clipboard tool, truecolor terminal; optional ripgrep, lazygit, gdu, bottom, Python, Node.
2. Inspect `nvim --version`, `type -a nvim`, the LunarVim launcher, and existing config/data
   directories before changing binaries. If the installed Neovim already meets the minimum,
   keep it; install AstroNvim as a separate `NVIM_APPNAME=astronvim` config. Do not replace
   `~/.config/nvim` or invent an old LunarVim binary path. If an upgrade is required, preserve
   the old executable and explicitly point LunarVim at that preserved path before switching
   the `nvim` command.
3. GitHub acceleration (direct github.com release assets and objects.githubusercontent.com
   time out): use `https://v6.gh-proxy.org/https://github.com/<path>`.
   Before adding a global `insteadOf` rule, inspect `git config --global --get-regexp '^url\\.'`;
   an existing equally specific rewrite can send GitHub HTTPS URLs to SSH and defeat the mirror.
   For that case, create a temporary Git config containing only the mirror rewrite and set
   `GIT_CONFIG_GLOBAL=/path/to/config` for AstroNvim's bootstrap and plugin installation.
   `api.github.com` and `codeload.github.com` may be reachable directly; release assets often
   need the proxy.
4. Clone the official template into `~/.config/astronvim` for an isolated installation,
   then launch it once (or headlessly) to install plugins. Add a `~/.local/bin/astronvim`
   wrapper that exports `NVIM_APPNAME=astronvim` and execs the selected `nvim` binary when a
   stable command is preferred; verify that `~/.local/bin` is on PATH.
4. Dependencies without root access: `apt-get download <pkg>` + `dpkg-deb -x pkg dir`,
   then copy the binary into `~/.local/bin` (works for xclip, fd-find -> fd).
5. tree-sitter CLI: release binary `tree-sitter-linux-x64.gz` may require GLIBC >= 2.39.
   On Ubuntu 22.04 (GLIBC 2.35), use v0.25.10. When installing under an isolated app name,
   place/replace the binary under that app's data directory, e.g.
   `~/.local/share/astronvim/mason/packages/tree-sitter-cli/tree-sitter-linux-x64`; do not
   accidentally modify another Neovim profile's Mason installation.
6. Mason downloads go through `require("mason.settings").current.github.download_url_template`;
   override it in `~/.config/nvim/lua/plugins/mason.lua` with the proxied template, and set
   pip/npm mirrors via `mason.settings` `pip.install_args` / `npm.install_args`.
7. Mason packages install headlessly with:
   `nvim --headless "+lua require('mason-registry').get_package('X'):install(); vim.wait(N, ...)" +q`
   (mason-tool-installer's `run_on_start` only fires on a real VimEnter, so headless
   `+q` never triggers it).
8. Verify with `nvim --headless "+checkhealth astronvim" +q` and
   `nvim --headless "+lua print(vim.inspect(require('lazy.core.config').plugins))" +q`
   (filter `p.err`).
9. For a broken keybinding or picker, check the active app/config root (`NVIM_APPNAME`, `stdpath("config")`, `stdpath("data")`), template early-return guards, plugin registry/load state, effective keymap (`maparg(..., true)`), and dependency lookup (`exepath` plus `executable`). Then invoke the mapping callback, inspect the live picker's resolved source options and input filter, and trigger a search through the picker input/filter API; a registered mapping or successful direct command invocation alone does not prove the interactive path works.
10. Before shell-reproducing a UI action, extract the exact resolved executable, argument vector, and cwd from the plugin's finder/source implementation or runtime closure; run that command in the same cwd, then use `vim.uv.spawn` with the same argv and cwd to distinguish shell success from Neovim subprocess behavior. Do not claim an end-to-end fix until the actual UI path is exercised or clearly state that it remains unverified.

## Neo-tree regression checks
- Read the actual `vim.g.mapleader` and use a real TUI (tmux plus Neovim `--listen`/`--remote-expr`) to test the mapped keys. AstroNvim's template uses Space; sending backslash does not test `<leader>e`.
- When selecting an upstream fix beyond the latest tag, add a user plugin spec with `version = false` and an explicit tested `commit`, and update its lock entry. Verify `require('lazy.manage.git').get_target(plugin).commit`; the AstroNvim snapshot's `^3` selector otherwise downgrades to the old release on update.
- Treat debounce as an exception wrapper, not a root cause. Preserve the nested error and distinguish proven repros from hypotheses. Neo-tree commit `162f9b9` guards stale-tab renders; `2de2d92` guards floating WinClosed events. Nui layout/popup fixes do not fix an unchanged `nui/split/init.lua`.
- Test both starting within a project and passing a directory argument. Directory hijacking may create a current-position tree before the sidebar opens. Closing its last window can exit normally via `close_if_last_window`; do not mistake that test-harness exit for a regression. Exit test instances with `noautocmd qa!` to avoid overwriting saved sessions.

## Neo-tree E95: buffer name already exists
- Symptom: `ERROR debounce filesystem_navigate error: .../renderer.lua:1263: Vim:E95: Buffer with this name already exists` on the SECOND `<leader>e` (reopen), not the first (close).
- Cause: neo-tree names buffers `neo-tree <source> [<id>]`. If the tree window is closed by anything other than neo-tree itself (netrw hijack, session restore, plain `:q`/`:close`/`:wincmd c`), the buffer survives holding its name. The next open builds a new split buffer and `setup_buffer()` calls `nvim_buf_set_name()` with the same name -> E95.
- Upstream history: PR #1429 added a "bufname exists" check but PR #1433 reverted it; upstream `main` still has the bug, so upgrading neo-tree does NOT fix it. Check `git log --grep` before assuming an upgrade helps.
- Reproduce deterministically: create a buffer named `neo-tree filesystem [1]` in a live session, then toggle the tree twice -> E95 at renderer.lua `setup_buffer`.
- Fix used here: `~/.config/astronvim/lua/plugins/neo-tree.lua` deletes orphaned neo-tree buffers (not shown in any window) on `neo_tree_window_before_open` (fires inside `acquire_window` before the buffer is created), plus `neo_tree_window_after_close`, `neo_tree_buffer_leave`, and a `BufWinLeave`/`WinClosed` autocmd. Verify the netrw "current"-position tree survives: it IS displayed, so it is not deleted.
- Never rely on `vim.fn.bufnr("neo-tree filesystem [1000]")` to find the tree buffer: the stored name is the cwd-absolute path, and `[]` makes the argument a character class, so lookups are unreliable. Enumerate `nvim_list_bufs()` instead.
- The real root cause of E95: `assign_buffer()` uses `vim.fn.bufnr(state_bufname(state))`, and `bufnr()` treats the argument as a PATTERN. `[1007]` becomes a character class, so it can return an unrelated buffer or none. neo-tree then creates a second buffer with a name that is already taken -> E95 at `renderer.lua` `setup_buffer()` (`nvim_buf_set_name`). Fix: look the buffer up by exact name (and by its absolute form) and reuse/replace the existing buffer if the name is still taken.
- Decisive A/B: seed a buffer named `neo-tree filesystem [1007]` plus a lookalike `neo-tree filesystem 1`, then call `renderer.acquire_window()` with `state.id = 1007`. Upstream raises E95; the patched version reuses the correct buffer.
- To patch a plugin durably: keep the patch file outside the plugin dir (e.g. `~/.config/astronvim/patches/`), apply it from the plugin spec's `init` hook (NOT `config` - `config` only runs when a lazy plugin is first loaded, so the patch would not be applied at startup), and use `git apply --reject` (not `--3way`, which stages the result and makes lazy see a dirty checkout). Delete any `.rej` file afterwards.
- Detect "already patched" from the process exit status, never the command output: `vim.fn.system()` returns stdout as a STRING, so `vim.fn.system({...}) == 0` is always false and the guard never fires. Read `vim.v.shell_error` after the call instead. A broken guard makes every startup re-apply the patch, fail, and dump the whole git diff into a notification - a "wall of warnings on every open" is far more often this than a plugin bug.
- After editing a patched plugin file by hand, regenerate the stored patch from the working tree (`git -C <plugin> diff > <patch file>`) and confirm it still applies to a clean checkout (`git apply --check`). A stale patch file makes startup re-apply fail forever.
- Report a failed patch with a one-line message. Passing git's raw multi-screen diff context to `vim.notify` buries the session; keep the first line only.
- A/B your own patch before blaming it for a symptom: revert the patched file, reproduce, and compare. A symptom that reproduces identically with the patch reverted was pre-existing - do not keep hardening the patch against it.
- Before adding a `log.warn` to a patched plugin, confirm the condition is a real defect rather than a legitimate upstream race. neo-tree's `close_if_last_window` schedules `q!` AFTER the tree window is created, so the window nui just mounted can be closed before neo-tree reads it - nui's `mount()` still returns a valid winid at that moment. Log at debug level there and keep the surrounding state intact (do not nil out `state.bufnr`) unless the state is genuinely unusable.
- Test harness pitfalls: `nvim --headless -u ~/.config/astronvim/init.lua` without `NVIM_APPNAME=astronvim` creates a SECOND plugin tree under `~/.local/share/nvim/` and tries to clone from GitHub over SSH (which fails: `Permission denied (publickey)`). Always set `NVIM_APPNAME=astronvim`. Stale `--listen` sockets make `nvim --server ... --remote-expr` hang; delete the socket before each run. Opening the same file in parallel instances leaves swap files that block the next instance with a swap-file prompt.
- The second error class ("Invalid window id" from nui/split/init.lua) has a different cause than E95. `clean_invalid_neotree_buffers()` (run on `SessionLoadPost`) deletes buffers whose name matches `neo%-tree [^ ]+ %[%d+]` but that lack the `neo_tree_source` buffer variable. `setup_buffer()` named the buffer first and set that variable much later, so a session restore could delete the LIVE buffer in between; deleting a buffer shown in a window closes that window, leaving nui with a stale winid. Fixes: set `neo_tree_source` BEFORE naming the buffer, skip buffers currently shown in a window during the cleanup, and validate `state.winid` before using it in `focus_node`, `position.restore`, `acquire_window` and `M.close`. Upstream nui has the same gap in `split/init.lua` (it guards layout and popup, but not split).
- Verify the exact error identity from the log before fixing: `E95` at `renderer.lua` setup_buffer vs `Invalid window id` at `nui/split/init.lua` are different bugs with different causes. Check the newest log timestamps, and confirm the failing instance actually loaded the fix (a long-running instance started before the fix keeps the old code).
- nui.nvim needs no update for this: `lua/nui/split/init.lua` is byte-identical between 0.4.0 and upstream main.
- When a user reports several symptoms at once, treat each as a separate bug with a separate verification. Fixing symptom A says nothing about symptom B; verify and report on them one by one. Before saying "fixed", confirm the specific symptom is gone in a real TUI (log delta plus pane capture), not merely that a related error disappeared.
- Distinguish what is proven from what is plausible in the report: label upstream-behaviour conclusions, A/B results, and log evidence separately. An upstream behaviour reached by reading the source is a hypothesis until it is reproduced; say which one it is.

## Neo-tree tree root vs cwd
- The filesystem source runs with `bind_to_cwd = true`, so the tree root is vim's working directory. `follow_current_file` only reveals the current file when it is ALREADY inside that root (`path_to_reveal:sub(1, #state.path) == state.path`); a file outside the root is skipped and the tree shows the cwd instead. Opening a file whose directory differs from the shell's cwd therefore shows the wrong tree - no plugin state is corrupt.
- Vim's cwd is inherited from the shell that launched nvim. Nothing in AstroNvim changes it unless astrocore's rooter runs with `autochdir = true` (off by default). Check `vim.uv.cwd()` and `vim.fn.expand('%:p:h')` before blaming the plugin.
- `reveal_force_cwd=true` only switches the root when the reveal file is OUTSIDE the cwd; when the file is inside the cwd, the cwd stays the root. It is not a general "open at the file's directory" switch.
- `Neotree <action>` parses to `args.action` (values `close`/`focus`/`show`) plus flags; `toggle` is a FLAG (`args.toggle = true`), not an action. `require("neo-tree.command").execute({...})` accepts `action`, `source`, `position`, `toggle`, `dir`, `reveal`, `reveal_file`, `reveal_force_cwd`, `selector`, `git_base`.
- To root the tree at the current file's directory, drive the command API from the keymap: `execute({ toggle = true, source = "filesystem", dir = <file's parent dir>, reveal = true, reveal_file = <file> })`, omitting `dir` when the focused buffer is the tree itself.

## Overriding an AstroNvim default keymap
- AstroNvim's default mappings are set from plugin specs via an astrocore sub-spec, and astrocore applies its `mappings` table AFTER other plugins' `config` hooks run. A `vim.keymap.set` written in a user plugin spec's `config` is silently overwritten.
- Confirm which mapping is actually live with `vim.fn.maparg("<Leader>e", "n")` - do not assume the keymap you just wrote is the one in effect. Verify the override took effect the same way, every time; a mapping that is written but not visible in `maparg` has not landed.
- The override belongs in the astrocore spec's `opts.mappings.n["<Leader>e"]` (a string or a function), not in a sibling plugin's `config`. Treat that as the place to write, then prove it with `maparg` before reporting the override as working.
- astrocore's `mappings` are applied at astrocore's own startup, so an astrocore-spec override is live from the FIRST keypress. A mapping written in neo-tree's `config` only takes effect after neo-tree is first loaded, so the first `<leader>e` still runs AstroNvim's original mapping - check `maparg` BEFORE the first press, not after.
- The "already patched?" marker must be UNIQUE to the patch. Upstream nui already contains `nvim_win_is_valid(self.winid)` in `Split:_close_window`, so using that string as the marker made the check match an UNPATCHED file and the patch was silently skipped after `:Lazy update`. Add a dedicated comment (e.g. `-- neo-tree-fix: guard stale window id`) and grep for that.
- Passing `dir` explicitly also fixes the directory-argument startup case: AstroNvim's netrw hijack opens a "current"-position tree and neo-tree has already moved the cwd to the opened directory, so falling back to `vim.uv.cwd()` when the focused buffer is the tree itself yields the right root. Omitting `dir` in that case left the tree rooted at the launch cwd.

## Pitfalls
- `TSInstall`/`TSInstallSync` are not commands in current nvim-treesitter (main branch);
  use `require('nvim-treesitter.install').install({'lua'})`.
- `+AstroVersion` fails with E481 because the command takes no range; run it without `+`.
- Headless nvim exits while Mason is still installing; must `vim.wait` for completion.
- Snacks grep source may hardcode `rg` rather than use the picker option `cmd`; inspect the installed source implementation before assuming an absolute path configured under `picker.sources.grep.cmd` is honored.
- A successful `vim.fn.executable("rg")`, standalone spawn, or shell search does not prove the interactive picker path works; compare the actual runtime command, argv, cwd, input state, and subprocess result, since UI code may resolve or spawn a different command.
- Keep custom configuration in `~/.config/nvim/lua/plugins/` where possible; editing a plugin checkout under `~/.local/share/nvim/lazy/` is overwritten by plugin updates and is only a temporary diagnostic or emergency patch.
