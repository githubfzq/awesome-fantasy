# How magpie detects agents inside a WSL distro (and why one goes missing)

Source of truth: `https://github.com/yetone/magpie` → `internal/agent/wsl.go`
(Go; `wslKinds` = the list of agents magpie looks for, `wslProbeScript` = the
probe it runs, `parseProbe` = how the output is read).

Verified 2026-11-03 on magpie 0.1.1715, distro `Ubuntu-24.04`, agent `dsh`.

## The detection rule

For each entry of `wslKinds` the agent is "found" in a distro when **either**
signal is present (see `wslKind.found`):

- `dir:<dir>` — the agent's folder exists under the distro's `$HOME`
  (e.g. dsh → `~/.dsh`), **or**
- `bin:<cmd>` — the command is on the distro's PATH
  (e.g. dsh → `dsh`).

Both signals come from one probe, run by magpie as:

```
wsl.exe -d <distro> -e sh -lc '<wslProbeScript>'
```

The probe prints, per agent: `dir:<dir>` and `bin:<cmd> <path>`, plus the
distro's `$HOME`, mounted Windows drives, networking mode, and (for some
agents) `ver:<id> <version>`.

## Why "magpie doesn't see my agent in WSL" happens

The probe runs a **non-interactive login shell**, so it sees the PATH that
`sh -lc` produces — NOT the PATH of an interactive terminal. If the agent's
binary lives in a directory that only an interactive shell adds (npm's
`~/.npm/bin`, a version manager's shim dir, …), `command -v` finds nothing.

magpie compensates with a hardcoded fallback list of installer dirs
(`wslbin()` in the probe script):

```
~/.bun/bin  ~/.local/bin  ~/.npm-global/bin  ~/.volta/bin  ~/.local/share/pnpm
```

plus nvm's node versions and `~/.local/share/mise/shims`, `~/.asdf/shims`.

If the agent is installed somewhere else (e.g. npm's current prefix
`~/.npm/bin`), **no signal fires** and magpie omits the agent entirely —
it is not shown as "not connected", it is simply absent from the list.

## Reproducing the probe locally (do this before blaming magpie)

```bash
WSL=/mnt/c/Windows/System32/wsl.exe
"$WSL" -d <distro> -e sh -lc '
  [ -d "$HOME/.dsh" ] && echo "dir:.dsh" || echo "NO dir:.dsh"
  p=$(command -v dsh 2>/dev/null) && echo "bin:dsh $p" || echo "NO bin:dsh"
'
```

If both say NO, magpie cannot see the agent — that is the whole story.
Compare with the agent's real location: `readlink -f $(command -v dsh)` in an
interactive shell, and `npm config get prefix` / `npm bin -g` for npm agents.

## Fixes that work (in order of robustness)

1. **Make the command visible on the login PATH** — symlink into one of
   magpie's fallback dirs:
   `ln -sf ~/.npm/bin/<cmd> ~/.local/bin/<cmd>`
   (verified: `bin:dsh /home/reese/.local/bin/dsh` then appears).
2. **Or create the agent's home dir** so the `dir:` signal fires
   (e.g. run the agent once so it creates `~/.dsh`). The dir signal survives
   PATH changes, so it is the more robust of the two.
3. Adding the dir to `~/.profile` also works, but only if the agent's
   installer is not a symlink into a dir the login shell doesn't source —
   prefer 1 or 2.

## Caching: when will magpie pick it up?

- magpie probes a **running** distro once and caches the result in memory and
  in `%USERPROFILE%\.config\magpie\wsl.json` (keys like `bin:dsh`,
  `dir:.dsh`, plus per-agent values).
- A **stopped** distro is never started to be probed; it shows the last seen
  state (greyed out / "Not running").
- After changing the PATH/dir, **fully restart the magpie app** (or restart the
  distro) so it re-probes; editing files alone is not enough.
- Settings → General → "Detect agents in WSL" must be **On**; off, magpie never
  asks WSL and shows no WSL agents at all.

## Files to read when an agent is missing

- `%USERPROFILE%\.config\magpie\wsl.json` → `has{}` shows exactly which
  signals magpie recorded for each distro (e.g. `bin:claude`, `dir:.omo`).
- `%USERPROFILE%\.cache\magpie\agents-state.json` → `state.agents[]` lists
  each detected agent (`<id>@wsl:<distro>`) with its config path.
