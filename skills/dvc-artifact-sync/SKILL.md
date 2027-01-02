---
name: dvc-artifact-sync
description: Configure a private DVC remote and pull artifacts.
version: 1.0.0
metadata:
  hermes:
    tags: [dvc, remote, ssh, artifacts, cross-machine]
    related_skills: [internal-gitlab-repo-ops]
---

# DVC artifact sync across machines

## When to Use

- A freshly cloned repo tracks large outputs with `.dvc` files and the data lives in a DVC store on another machine (SSH host, e.g. `a100-reese:/data/dvc/`).
- The repo's tracked `.dvc/config` points at paths/remotes that only exist on the original machine.
- You need to pull only the specific artifact directory needed for the task.

## Procedure

1. Install DVC with SSH support if `dvc` is not on PATH:
   `uv tool install "dvc[ssh]"` (installs to `~/.local/bin/dvc`).
2. Confirm the SSH target works non-interactively before wiring DVC:
   `ssh -o BatchMode=yes <host-alias> 'hostname; ls -ld <remote-store-path>'`.
   Note the real `HostName` from `~/.ssh/config`; DVC's SSH client does not reliably resolve ssh-config aliases, so use `ssh://<user>@<hostname><abs-path>`.
3. Inspect the tracked config (`dvc config --list`) — expect a `cache.dir` and remote URLs from another machine. Never edit the tracked `.dvc/config`; write a `.dvc/config.local` instead (already gitignored by `.dvc/.gitignore`):
   ```
   [cache]
       dir = /data/workspace/<user>/.dvc-cache
   ['remote "<name>"']
       url = ssh://<user>@<ip>/data/dvc
   ```
   Point `cache.dir` at a large writable local volume, not the stale path from the tracked config.
4. Pull only what the task needs: `yes | dvc pull -r <remote> <path/to/dir>.dvc` (the `yes` auto-answers host-key prompts). Pulling without a target pulls every output in `dvc.lock` and can be huge.
5. Verify the checkout materialized (`ls <output-dir>`) and that `.dvc/config.local` stays out of `git status`.

## Pitfalls

- Multi-GB pulls over SSH exceed the foreground timeout and get promoted to a tracked background process; monitor via cache directory growth (`du -sh <cache.dir>`) and the completion notification rather than re-running.
- `dvc` outputs live in `<cache.dir>/files/md5/...` while staging; the target directory appears only when the checkout finishes — absence before completion is not failure.
- Keep the private remote in `config.local` so `git status` stays clean and the remote URL is not pushed to the shared repo.
