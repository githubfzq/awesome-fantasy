---
name: app-data-migration-audit
description: "Compare a tool's data dir across machines for gaps."
version: 1.0.0
author: Hermes
license: MIT
metadata:
  hermes:
    tags: [devops, migration, data-audit, ssh, config]
    related_skills:
      - hermes-upgrade-operations
---

# Cross-Machine App-Data Migration Audit

## When to Use

A tool (magpie, hermes, a CLI, an IDE) had its config/settings moved from one machine or OS (e.g. a Windows host reached over WSL) to a current one, when the user wants to know what data did NOT come across — usage stats, saved money figures, account/credit records, history. Trigger words: "didn't migrate", "what data is missing", "restore the config", "was X backed up".

Goal: produce a concrete diff of "portable things still missing" vs "per-machine state that must not be merged," not a blind file copy.

## Workflow

1. **List both top-level dirs** and diff the file/entry names first. `~`-expand to absolute paths before comparing. This immediately gives the A/B/C buckets below.

2. **Pull the whole remote dir to a local tmp checkout via tar over SSH** — never diff state file-by-file through repeated `ssh "stat ..."` calls. One-shot transfer also avoids fragile quoting:
   ```bash
   mkdir -p /tmp/mig_audit && ssh <host> 'cd <remote_base> && tar czf - <tool_dir>' > /tmp/mig_audit/<tool>.tar.gz
   cd /tmp/mig_audit && tar xzf <tool>.tar.gz
   ```
   Then everything (diff, size compare, content inspect, gzip/json reads) happens on local files via execute_code with normal tools. Clean up the tmp checkout when done (leave no data lying in /tmp).

3. **Bucket every entry into A / B / C:**
   - **A — on server, absent on local:** candidates to report. Read each one's content before recommending; many are per-machine env (see bucket C).
   - **B — on both, size/content differs:** investigate, but do NOT assume "bigger server = should replace local." A file can be bigger on the server for the wrong reason (more per-machine log rows, extra accounts you no longer use).
   - **C — per-machine live state: log/history/affinity dirs generated independently on each machine. These must NOT be merged** — copying server's over local (or concatenating) interleaves two machines' traffic into one history. See pitfall below.

4. **For each candidate, classify it as *portable config/account/stats* (should migrate) vs *env-specific* (WSL paths, platform binaries, local daemon fingerprints — leave).** Env-specific examples seen: `wsl.json`, `dsh-routes.json` (WSL home paths), `start-menu-shortcut`, `image-mcp` (platform).

5. **Verify the machine-independence assumption before overwriting any shared file** — check whether the two machines' copies are genuinely the same logical stream before choosing server-known-good over local-newer.

6. **Present a table: file → content → size → should-migrate?**, explicitly call out the "history is fine, not lost" conclusion the user is usually worried about (usage stats), and give safe merge options (backup local first, stop the app first, then copy the portable few).

## Pitfalls

- **Your most valuable finding is often what NOT to copy.** Per-machine request/history/affinity logs (e.g. magpie `routing/*.jsonl.gz`, `affinity.json` keyed by session id, hermes `usage.jsonl`) are generated independently on each machine. Merging or overwriting interleaves two machines' traffic and corrupts the stats UI. When the user fears "my historical call volume / savings figure was lost," the truthful answer is usually "it's not lost — it's per-machine and this machine rebuilt its own; the other machine's log belongs to that machine." Identify per-machine logs by a per-machine key in the records (e.g. `callerKeyName`, agent corpus differing between boxes on the same date).
- **Remote default shell may be fish, not bash.** Wrap every remote command in `bash -lc '...'` or heredocs get mangled and `while read` loops fail at parse time. `ssh <host> 'bash -lc "cd <dir> && ..."'`.
- **If you need to parse jsonl/gz content by field, do it inside execute_code against the local tar extraction, not in a shell loop over ssh** — field-regex in bash one-liners gets its quote escaping eaten by the outer ssh/shell layer.
- **Top-level file sizes alone mislead.** `affinity.json` 31KB local vs 795KB server looks alarming but may just reflect session-count difference; check whether keys are per-machine before flagging as lost data.
- **Don't overwrite shared files with the server's version just because it's bigger** — it may hold newer local entries you'd wipe, or carry noisier/dirty rows. Back up local, and when in doubt leave to the app's own sync.
- **Server-only backups/auto-backups dirs are snapshots**, safe to copy over for completeness but never authoritative; they're optional, not required for the app to run.
- **Merging two machines' stats CAN be legitimate when the user retires a box and wants combined history.** Validate first: for magpie, routing records have a snowflake `id` and all-0 `seq` — same-day id overlap = 0 across boxes proves disjoint streams, safe to concatenate by millisecond `time`. Verified-zero-overlap files: `routing/*.jsonl(.gz)` (concat by time), `usage-archive/*.jsonl.gz` + `usage.jsonl` (dedupe by whole line, sort by `t`/`time`), `affinity.json` (keys embed per-machine session id, pure union), `balance-history`/`quota-history`/`quota-misses`/`group-history` (dedupe by `at` timestamp, sort). Do NOT merge `elsewhere.json`/`wsl.json` (machine fingerprints). Worked example kept at ~/Documents/magpie-server-merge/merge_magpie_stats.py (dry-run/--apply, idempotent, refuses to run while magpie is up; state JSONs are memory-overwritten so merge only when app is stopped; append-only routing/.gz archives are safe to merge while running via atomic replace).
