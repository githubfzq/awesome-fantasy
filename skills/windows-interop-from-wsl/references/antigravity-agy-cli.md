# Updating the Antigravity CLI (`agy`) on the Windows host

- Binary: `%LOCALAPPDATA%\agy\bin\agy.exe` (usually on the user PATH as `agy`).
- Check: `agy.exe --version`. Subcommands include `update`, `changelog`, `acp`, `install`, `models`, `plugin`, `mcp`.
- `agy update` downloads to `bin\.new`, verifies, renames the running binary to `agy.exe.<ns>.old`, prints `✓ Update successful!`.
- If the update host is slow or blocked, set `HTTP_PROXY` / `HTTPS_PROXY` to a working local proxy in the launching PowerShell script and compare the speed.
- Kill any running `agy.exe` / `agy acp` first (`tasklist.exe | grep -i agy`) or the swap fails.
- A foreground WSL call that pipes the updater's own stdout dies with the caller and leaves a truncated `.new`; delete the stale `.new` and relaunch detached.
- Verify: `agy.exe --version`, then send one ACP `initialize` JSON-RPC line to `agy.exe acp` and read `agentInfo.version` if an ACP bridge is in use.
- Leftover `agy.exe.*.old` (~230 MB) is the rollback copy; delete once the new version is confirmed working.
