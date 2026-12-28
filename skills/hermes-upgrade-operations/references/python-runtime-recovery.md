# Python runtime recovery notes for Hermes

## Diagnose `TarFile.extractall(..., filter=...)` errors

Hermes's current package manager can use Python's `tarfile` extraction filter API. When it reports:

```text
TarFile.extractall() got an unexpected keyword argument 'filter'
```

inspect the interpreter actually running the Hermes launcher, rather than relying on `python3 --version`:

```bash
command -v hermes
head -n 8 "$(command -v hermes)"
<launcher-venv>/bin/python --version
<launcher-venv>/bin/python -c 'import tarfile; print(tarfile.__file__, hasattr(tarfile.TarFile, "extraction_filter"))'
uv python list --only-installed
```

A machine can have a sufficiently recent uv-managed runtime while the existing Hermes launcher venv still points at an older system Python.

## Preserve the launcher environment

Do not run `uv venv --allow-existing` against the active Hermes venv as a casual interpreter switch. It can replace the venv and remove the installed editable `hermes-agent` entry point, making the normal launcher fail with `ModuleNotFoundError: hermes_cli`.

Before any venv replacement, capture the active path, Python version, package state, and a recovery method. Prefer the supported Hermes package-manager/runtime commands from the installed Hermes version. If the active environment has already been replaced, the checkout may need to be reinstalled into the venv (for example, editable install of the local project) before the `hermes pm` commands can run; check the current project's packaging instructions and package-index configuration first.

## Package index errors

A mirror may return HTTP 403 or time out while PyPI itself is reachable. Confirm the configured uv index and the exact error. If policy and network access permit, an invocation-scoped index override avoids editing persistent configuration:

```bash
UV_DEFAULT_INDEX=https://pypi.org/simple uv pip install ...
```

Use the same override for a Hermes package-manager invocation only if needed. Do not expose credentials in command output or persist an index override without a reason.

## Raspberry Pi recovery evidence (2026-11)

On one Raspberry Pi installation, the `~/.local/bin/hermes` wrapper targeted `~/.hermes/hermes-agent/venv/bin/hermes`; its venv used system Python 3.11.2 and failed with the extraction-filter error. `uv python list --only-installed` showed Python 3.12.9 already installed. Hermes `pm repair` completed successfully after the launcher environment was moved to a compatible runtime and Python dependencies were synced. This is evidence for checking both runtimes, not a universal minimum-version rule.

The session also showed why verification must be layered: the dependency sync receipt succeeded and `hermes --version` / `hermes --help` ran, but `hermes update` remained blocked in the web asset build and `hermes --tui` did not reach an observed prompt. The correct report was partial CLI recovery, not a completed upgrade or verified TUI launch.
