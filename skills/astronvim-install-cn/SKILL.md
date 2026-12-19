---
name: astronvim-install-cn
description: Use when installing or troubleshooting AstroNvim on Linux.
version: 1.0.0
license: MIT
author: hermes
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

# Installing AstroNvim with China mirrors (official flow)

## Steps that work
1. Read the official docs first: `https://docs.astronvim.com/` (Getting Started) and
   `https://docs.astronvim.com/reference/alt_install/` (headless + isolated install).
   Requirements listed by AstroNvim: Neovim >= 0.11 stable, tree-sitter CLI, C compiler,
   clipboard tool, truecolor terminal; optional ripgrep, lazygit, gdu, bottom, Python, Node.
2. GitHub acceleration (direct github.com release assets and objects.githubusercontent.com
   time out): use `https://v6.gh-proxy.org/https://github.com/<path>`.
   For git clones, set globally:
   `git config --global url."https://v6.gh-proxy.org/https://github.com/".insteadOf "https://github.com/"`
   This makes lazy.nvim's `git clone` of lazy.nvim and plugin clones work unmodified.
   `api.github.com` and `codeload.github.com` are reachable directly; only release
   assets need the proxy.
3. Official install = clone template into `~/.config/nvim`, `rm -rf ~/.config/nvim/.git`,
   then start nvim once (or `nvim --headless +q`) to install plugins.
4. Dependencies without root access: `apt-get download <pkg>` + `dpkg-deb -x pkg dir`,
   then copy the binary into `~/.local/bin` (works for xclip, fd-find -> fd).
5. tree-sitter CLI: release binary `tree-sitter-linux-x64.gz` needs GLIBC >= 2.39.
   On Ubuntu 22.04 (GLIBC 2.35) use v0.25.10, not the latest release.
   Mason's `tree-sitter-cli` package ships the same too-new binary — overwrite
   `~/.local/share/nvim/mason/packages/tree-sitter-cli/tree-sitter-linux-x64` with the
   working 0.25.10 binary.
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

## Pitfalls
- `TSInstall`/`TSInstallSync` are not commands in current nvim-treesitter (main branch);
  use `require('nvim-treesitter.install').install({'lua'})`.
- `+AstroVersion` fails with E481 because the command takes no range; run it without `+`.
- Headless nvim exits while Mason is still installing; must `vim.wait` for completion.
- Snacks grep source may hardcode `rg` rather than use the picker option `cmd`; inspect the installed source implementation before assuming an absolute path configured under `picker.sources.grep.cmd` is honored.
- A successful `vim.fn.executable("rg")`, standalone spawn, or shell search does not prove the interactive picker path works; compare the actual runtime command, argv, cwd, input state, and subprocess result, since UI code may resolve or spawn a different command.
- Keep custom configuration in `~/.config/nvim/lua/plugins/` where possible; editing a plugin checkout under `~/.local/share/nvim/lazy/` is overwritten by plugin updates and is only a temporary diagnostic or emergency patch.
