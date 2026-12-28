# magpie in WSL: probe signals, version probe, and restarting the app

Companion to `references/wsl-agent-detection.md`. Two things that cost real
time on 2026-11-03 (magpie 0.1.1715, distro `Ubuntu-24.04`, agent `dsh`).

## 1. The `ver:` probe needs the agent's runtime on the login PATH too

`wslProbeScript` also asks some agents for their version
(`ver:<id> $(... "$p" --version)`), running it with the command's own directory
prepended to PATH. For a Node-based CLI (e.g. dsh, installed via npm) this
fails on a login shell that has the binary but not `node`:

```
ver:dsh /usr/bin/env: 'node': No such file or directory
```

Cosmetic for detection (the `dir:`/`bin:` signals already fired), but fix it so
magpie can report the version: symlink the runtime too, e.g.

```bash
ln -sf ~/.hermes/node/bin/node ~/.local/bin/node
```

Then the same probe line returns e.g. `0.1.7-rc.2`.

Reproduce the probe faithfully — the interactive shell's PATH is wider than the
probe's and will mislead you:

```bash
env -i sh -lc 'echo $PATH; command -v <cmd>'   # what the probe sees
sh -lc 'command -v <cmd>'                       # what your terminal sees
```

## 2. "Fully restart" = kill the process, not just close the window

The Windows tray icon and the main window are the **same** process
(`magpie-windows-amd64.exe`). Closing the main window only hides it, so the
probe cache in `%USERPROFILE%\.config\magpie\wsl.json` is not refreshed and
nothing changes after a PATH fix.

```bash
PS="/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
"$PS" -NoProfile -Command "Get-Process | Where-Object {\$_.ProcessName -like '*magpie*'} |
  Select-Object Id,ProcessName,StartTime | Format-Table -AutoSize"
# quit for real:
"$PS" -NoProfile -Command "Get-Process -Name 'magpie-windows-amd64' -ErrorAction SilentlyContinue |
  Stop-Process -Force"
```

`StartTime` is the tell: if it predates your fix, the process was never
restarted. (`magpie-bun.exe` is a separate helper process that may survive.)

Both `wsl.json` and `agents-state.json` are rewritten on each probe; compare
their mtime with the magpie process StartTime to see whether a re-probe
happened after your change.

## 3. Restarting magpie disconnects WSL sessions that use the gateway

Killing magpie drops the local gateway (`127.0.0.1:3425`), so every WSL-side
agent and Hermes session routed through it loses connectivity mid-turn — the
conversation that requested the restart will drop (this happened: the session
that diagnosed the problem lost the link when magpie was stopped).

Before restarting, say so explicitly and give the relaunch steps (relaunch
`magpie-windows-amd64.exe` / the tray app). Do not treat the dropped session
as a failure of the fix.

## 4. Where magpie's own state lives (Windows user profile)

| What | Path |
|---|---|
| WSL probe results per distro | `%USERPROFILE%\.config\magpie\wsl.json` → `has{}` = signals (`bin:dsh`, `dir:.dsh`), `values{}` = picked models |
| Detected agent catalogue | `%USERPROFILE%\.cache\magpie\agents-state.json` → `state.agents[]` (`<id>@wsl:<distro>`, config path, model options) |

A detected dsh row looks like:

```
dsh@wsl:Ubuntu-24.04 | DeepSeek Harness · WSL Ubuntu-24.04
path: \\wsl.localhost\Ubuntu-24.04\home\<user>\.dsh\profiles\web\cordis.patch.yml
fields: model, effort
```

with options = dsh's own models (`deepseek-flash`, `deepseek-v4-pro`,
`deepseek-v4-flash`, marked `direct: DeepSeek`) plus magpie's
(`magpie/auto/<group>`, marked "routing group · via magpie"). Picking one of
the latter is how you switch dsh's provider to a non-DeepSeek upstream.
