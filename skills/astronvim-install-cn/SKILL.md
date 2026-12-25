---
name: astronvim-install-cn
description: Use when installing AstroNvim in a China-network environment
version: 1.0.0
license: MIT
author: hermes
metadata:
  hermes:
    tags: [astronvim, neovim, china, mirrors, installation]
---

## When to Use
Use when the user asks to install AstroNvim on Linux from the official AstroNvim docs
(docs.astronvim.com, repo AstroNvim/AstroNvim, template AstroNvim/template), and the machine
has a China-region network where GitHub release assets are slow or blocked.

Related: for "does AstroNvim have a built-in feature / what does this keymap do" questions,
use `astronvim-features-and-keymaps` instead of this skill.

Note on naming: the project is **AstroNvim**; the official docs' isolated-install alias is
`astronvim="NVIM_APPNAME=astronvim nvim"`. "AstroVim" (without the n) was the pre-rename name
of the project and is not a current official identifier — the old github.com/astrovim org and
AstroNvim/astrovim repo no longer exist.

# Installing AstroNvim with China mirrors (official flow)

## Steps that work
1. Read the official docs first: `https://docs.astronvim.com/` (Getting Started) and
   `https://docs.astronvim.com/reference/alt_install/` (headless + isolated install).
   Current requirements listed by AstroNvim: Neovim v0.11 or newer (not nightly), tree-sitter CLI, C compiler,
   clipboard tool, truecolor terminal; optional ripgrep, lazygit, gdu, bottom, Python, Node.
   Check the live docs each time because the minimum supported Neovim version can change.
2. GitHub acceleration (direct GitHub release assets or git clones time out): use
   `https://v6.gh-proxy.org/https://github.com/<path>` for release assets. Scope git URL
   rewriting to the installation process with `GIT_CONFIG_COUNT=1`,
   `GIT_CONFIG_KEY_0=url.https://v6.gh-proxy.org/https://github.com/.insteadOf`, and
   `GIT_CONFIG_VALUE_0=https://github.com/`; do not change global git configuration for
   a one-off install. `api.github.com` and `codeload.github.com` may be reachable directly;
   fetch the template archive from codeload when `git clone` from GitHub is blocked.
3. Prefer the official isolated-install flow when another Neovim setup exists: place the
   template in `~/.config/astronvim` and launch with `NVIM_APPNAME=astronvim nvim` (or an
   `astronvim` wrapper). This keeps existing configs and data separate. Only use
   `~/.config/nvim` when the user intends AstroNvim to replace the default config.
   Remove the template's `.git` directory after cloning, then start the matching app-name
   instance once (or headlessly) to install plugins.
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
8. Verify with the same isolated app name used at launch:
   `NVIM_APPNAME=astronvim nvim --headless "+checkhealth astronvim" +q` and inspect
   `require('lazy.core.config').plugins`, reporting entries with `p.err`.
9. Before upgrading Neovim on a machine with LunarVim or another version-bound launcher,
   inspect `command -v nvim`, its resolved path/version, and the launcher script to see
   whether it invokes `nvim` through PATH. Keep a complete copy of the old Neovim install
   tree (the executable alone may not find its runtime files), install the new release in
   a separate versioned directory under `~/.local/opt`, then put a `~/.local/bin/nvim`
   symlink ahead of the old PATH entry. Add a named old-version command such as
   `nvim-lunar` pointing into the preserved tree and change only the existing LunarVim
   launcher to invoke that command. Verify both versions and launchers in a fresh shell.
10. Initialize and verify the `astronvim` wrapper itself, including `vim.fn.stdpath('config')`,
    so the version switch does not accidentally load or write another editor's config/data.

## Pitfalls
- `TSInstall`/`TSInstallSync` are not commands in current nvim-treesitter (main branch);
  use `require('nvim-treesitter.install').install({'lua'})`.
- `+AstroVersion` fails with E481 because the command takes no range; run it without `+`.
- Headless nvim exits while asynchronous Mason installs are still running; install Mason packages explicitly and wait with `vim.wait` before quitting.
- When replacing the default `nvim` on a machine that has LunarVim, changing PATH alone also changes LunarVim's Neovim; pin its launcher to a separately named command backed by a preserved complete old install tree.
