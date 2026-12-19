---
name: windows-interop-from-wsl
description: Use when running Windows exes or PowerShell from WSL.
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, windows]
metadata:
  hermes:
    tags: [wsl, windows, powershell, interop]
    related_skills: []
---

# Running Windows binaries from WSL

## When to Use

The user references a Windows-host tool, a `/mnt/c/` path, or a program that
only exists on the host (inspecting a Windows process, a host-side proxy,
upgrading a host CLI). Also when work must outlive the current turn on the
Windows side.

Invoke by absolute path — `powershell.exe`/`cmd.exe` are often NOT on the WSL
PATH: `/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe`,
`/mnt/c/Windows/System32/curl.exe`, `tasklist.exe`, `taskkill.exe`,
`netstat.exe`.

## Diagnosing "browser opens no pages" (Chromium family)

Test layers in order; the first one that separates working from broken names the fault.

1. **System network** — `curl.exe -w "code=%{http_code} dns=%{time_namelookup} connect=%{time_connect}"` direct and via the host proxy. If direct returns 200, the OS/network is fine and the fault is inside the browser.
2. **Browser with a clean profile** — launch with `--user-data-dir=<fresh dir>` and screenshot. A clean profile loading the page rules out machine-wide network/DNS/AV filters.
3. **Same profile data, different process** — `--headless=new --user-data-dir=<copy of real profile> --virtual-time-budget=20000 --dump-dom <url>`. Loads fine ⇒ the profile's settings/extensions are not the cause; **the running process tree is wedged**.
4. **Prove the wedged renderer** — find the NetworkService child (`CommandLine -match 'NetworkService'`) and run `netstat -ano -p tcp | Select-String <pid>`. A hung browser shows **zero external sockets** while every tab sits loading. A healthy one shows dozens of ESTABLISHED/SYN_SENT entries.

A wedged tree does **not** close on `WM_CLOSE` (`CloseMainWindow` returns True but the process lives on). Recover with:

```powershell
Copy-Item "$ud\Default\Sessions" "$bk\Sessions" -Recurse   # back up tabs first
Copy-Item "$ud\Default\Preferences" "$bk\"
taskkill.exe /PID <browserPid> /T /F                     # /T is required
Start-Process msedge.exe -ArgumentList '--profile-directory=Default','--restore-last-session'
```

Verify by socket count growing (`sockets_after > sockets_before`), not just by a window appearing.

Useful supporting signals: `Preferences` → `profile.exit_type` = `Crashed` means the last shutdown was abnormal; a GPU process burning hundreds of CPU-seconds while idle is another wedged-tree tell; `Get-WinEvent` on `Application` finds `Faulting module name:` lines that name the real culprit DLL.

## Screenshotting a specific window

`CopyFromScreen` over the whole virtual desktop hides which window is which. Enumerate with `EnumWindows` + `GetWindowTextW` + `GetWindowThreadProcessId`, filter by process name, `ShowWindow(hwnd, 3)` (maximize) + `SetForegroundWindow`, then `GetWindowRect` and capture just that rect. `PrintWindow` returns blank for Chromium — use screen capture after focusing. Window titles come back as mojibake through the pipe; either write them to a UTF-8 file and read that, or match on ASCII substrings like `about:blank`.

## Pitfalls

- **Piping a launcher's stdout hangs the caller.** `powershell.exe -File x.ps1 | head -3` blocks until the *grandchild* process exits, because `Start-Process` children inherit the pipe handle. Launch detached (child stdout to a file), then poll the file.
- **`$_`, `$env:X` and other `$` inside double-quoted `-Command "..."` get eaten by bash.** Pass the script as a `.ps1` file (write it with `write_file` to a `/mnt/c/...` path) instead of `-Command`.
- **PS 5.1 has no `System.Net.Http`** unless loaded — use `curl.exe` for connectivity/speed probes.
- **Console output may be a legacy code page** → mojibake; set `[Console]::OutputEncoding` or ignore.
- **Never pipe large `strings`/log dumps** into your context; they blow up the turn. Grep for a narrow pattern instead.

## Detached background job that survives

```powershell
$p = Start-Process -FilePath "C:\path\tool.exe" -ArgumentList 'subcmd' -WindowStyle Hidden -PassThru `
  -RedirectStandardOutput "C:\path\out.log" -RedirectStandardError "C:\path\err.log"
$p.Id | Out-File -Encoding ascii "C:\path\pid.txt"
```
Env vars set with `$env:HTTP_PROXY = ...` in the same script are inherited by the child — that is how to give a hidden Windows process a proxy.

## Speed test direct vs. local proxy

```powershell
curl.exe -s -o NUL -w "code=%{http_code} speed=%{speed_download}\n" --max-time 35 <url>
curl.exe -s -o NUL -w "code=%{http_code} speed=%{speed_download}\n" --max-time 35 -x http://127.0.0.1:<proxy-port> <url>
```
Compare both results before assuming the proxy is faster; direct routes can be
faster for local endpoints, while a working proxy can be much faster for
blocked or distant endpoints.

## Finding what a process is talking to

`netstat.exe -ano -p tcp | grep <PID>` → reveals the real update/API host when the URL is buried in the binary.

## npm global command not found on Windows host

`npm install -g x` installs shims to `%APPDATA%\npm` (`C:\Users\<user>\AppData\Roaming\npm`). If `where.exe <cmd>` fails there, that dir is missing from the **user** PATH (check `[Environment]::GetEnvironmentVariable('Path','User')`). Fix via a .ps1 file (never `-Command` with `$`), then broadcast `WM_SETTINGCHANGE` (0x001A, lParam 'Environment', HWND_BROADCAST) or already-open Explorer/terminals keep the stale PATH. The real bin name comes from the package's package.json `bin` field — often shorter than the npm package name. Note: `powershell.exe -Command` through bash mangles `$PID`/`$env:` — expect those errors and verify via .ps1 file instead.

## Known targets

- Antigravity CLI (`agy`) upgrade: see `references/antigravity-agy-cli.md`.
- Third-party IME or shell-extension DLLs can crash Chromium browsers with
  `BEX64` / `0xc0000409`; when Edge crashes without a network explanation,
  inspect the Application event log for the faulting module before blaming
  networking.
