---
name: hermes-upgrade-operations
description: "Use when upgrading or recovering Hermes Agent installations."
version: 1.0.0
author: Codex
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [hermes-agent, upgrades, recovery, python, gateway]
---

# Hermes Agent Upgrade Operations

Use when Hermes Agent is installed but an upgrade fails, the CLI no longer opens, dependency sync is incomplete, or a gateway/UI surface does not start after an update. Load the official `hermes-agent` skill for the current supported commands and documentation; this skill adds recovery and verification discipline.

## Workflow

1. Inspect the target host and installation before mutation: `command -v hermes`, `hermes --version`, `hermes pm status`, `hermes pm doctor`, disk space, launcher contents/interpreter, repository status, and recent update logs. A wrapper's target Python may differ from `python3` on PATH or the runtime reported by Hermes.
2. Identify which upgrade layer failed: source checkout, Python dependency environment, managed tools, Node dependencies, TUI/web build, or service restart. Preserve the Hermes home, config, credentials, sessions, and repo state.
3. Follow Hermes's own update and package-manager commands. Do not replace the checkout or recreate the active venv as an initial fix. A venv recreation can remove the editable `hermes-agent` entry point (`hermes_cli`) and prevent the launcher from importing Hermes. If replacement is unavoidable, establish and verify a recovery path before touching the active environment.
4. Treat a failed dependency install as a runtime compatibility issue only after checking the exact interpreter and API. For `TarFile.extractall() got an unexpected keyword argument 'filter'`, verify whether the active interpreter's `tarfile.TarFile` has `extraction_filter`; Hermes may have an independently installed uv Python. See `references/python-runtime-recovery.md` for the safe diagnostic and recovery considerations.
5. If package downloads fail, inspect the configured package index and the actual HTTP/network error. Use a trusted reachable index only when necessary; distinguish mirror/network failures from source-code failures.
6. Let all update follow-ups finish, including dependency sync, Node package preparation, TUI/web builds, and gateway restart. Inspect update logs and process state if the command hangs. Only stop processes that belong to the current recovery attempt.
7. Verify each requested surface independently. `hermes --version` and `hermes --help` prove CLI startup/import only. An interactive TUI must be launched in a real TTY and its prompt observed. For gateway requests, check the service state and logs. Check `hermes pm status` and `hermes pm doctor` for package-manager state, but do not treat them as proof that every source-update follow-up completed.
8. Report the exact verified scope. Say upgrade is incomplete if a follow-up, TUI startup, or gateway restart remains unresolved.

## Common failure patterns

- **CLI not found:** inspect the user's launcher path and shell PATH before reinstalling; the launcher can exist even when its directory is absent from a non-login shell PATH.
- **Old Python API during package extraction:** inspect the actual launcher venv interpreter, not only system `python3`; consult Hermes runtime-management commands before changing the venv.
- **Version/help works but interactive startup fails:** isolate import/CLI startup from terminal/TUI initialization, model/network calls, and gateway status.
- **Update appears successful but services remain stopped:** check update receipts/logs and complete the interrupted follow-up with the documented command before restarting services.
- **Long asset build:** monitor the precise builder and update logs. A timed-out caller may leave child processes running, so inspect process ancestry and update state before retrying.

## References

- `references/python-runtime-recovery.md` — Python/tarfile compatibility diagnosis, venv safety, package-index fallback, and evidence from a Raspberry Pi recovery.
