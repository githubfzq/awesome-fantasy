---
name: herdr
description: Control Herdr panes, tabs, workspaces and agents.
version: 0.9.5
author: herdrdev (ogulcancelik), Hermes Agent
license: Apache-2.0
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [herdr, terminal, multiplexer, agents, tmux]
    related_skills: [claude-code, codex, opencode]
---

# Herdr

Herdr is a Rust terminal multiplexer (tmux-like, mouse-first, agent-aware) that
owns the terminals your coding agents run in. A background server keeps panes
alive across detaches, SSH drops and lid closes; the sidebar reports each
detected agent as `working`, `blocked`, `done`, `idle` or `unknown`.

This skill teaches an agent running *inside* a Herdr pane to inspect and drive
Herdr through the `herdr` CLI. It does not teach the human-facing onboarding
(that lives at https://herdr.dev/agent-guide.md) and it is not a tmux
compatibility layer — never give tmux commands or `.tmux.conf` advice.

## When to Use

- The user explicitly mentions Herdr, or asks to inspect/control panes, tabs,
  workspaces, worktrees, terminals, notifications, or another agent via Herdr.
- Spawning a sibling agent in another pane and waiting on it.

Do not use merely because a task could benefit from a background terminal,
delegation, or parallel work — Hermes `delegate_task` covers that case.

## Prerequisites

- The `herdr` binary in `PATH` (installed via `curl -fsSL https://herdr.dev/install.sh | sh`,
  `brew install herdr`, `mise use -g herdr`, or `conda install herdr -c conda-forge`).
- The agent must be running inside a Herdr-managed pane. Verify with:

```bash
test "${HERDR_ENV:-}" = 1
```

If the check fails, say you are not running inside Herdr and stop. Do not
inspect or control the focused Herdr session from outside Herdr.

Herdr injects the caller's context into managed panes:

```bash
printf '%s\n' "$HERDR_WORKSPACE_ID" "$HERDR_TAB_ID" "$HERDR_PANE_ID"
```

## Learn the current CLI

The installed binary is the authority for syntax. Start with:

```bash
herdr --help
```

Then print the relevant group by running the group without a subcommand:

```bash
herdr agent
herdr pane
herdr workspace
herdr tab
herdr worktree
herdr terminal
herdr notification
herdr integration
herdr session
```

Do not run bare `herdr` for discovery — it launches or attaches the TUI. Do not
probe a mutating nested command by omitting arguments (`herdr workspace create`
is valid with defaults and will execute).

Most control commands return JSON. Read identifiers and state from those
responses instead of predicting them.

## Understand layout, panes, and agents

- Workspace / tab / pane topology organizes terminal locations.
- Pane commands control raw terminals, shells, tests, servers, input, output.
- Agent commands control the recognized coding agent occupying a pane.

A pane exists whether or not it contains an agent. `agent start` requires an
existing available shell pane and never creates, splits, or moves layout.

Agent commands accept a unique live agent name or the pane ID hosting it — not
terminal IDs or bare agent-kind labels. Names match `[a-z][a-z0-9_-]{0,31}`,
are unique among live agents, follow the pane occupant, and are cleared when
that agent exits or is replaced.

State meanings: `idle` = ready for input and seen in the focused UI; `done` =
same underlying idle state after unseen background work; `blocked` = an
approval or question UI was recognized; `unknown` = agent present but state
unclassifiable (it does not prove completion). CLI reads do not mark `done` as
seen; focusing the tab/pane does.

## Use IDs and caller context

Public IDs are opaque stable handles: workspace `w1`, tab `w1:t1`, pane `w1:p1`.
Closed IDs are never reused. A pane moved into another workspace gets a new
workspace-qualified pane ID; after `pane move` continue with
`.result.move_result.pane.pane_id` or the live agent name — the old value
(`.result.move_result.previous_pane_id`) only resolves for the moved process's
inherited caller context.

Prefer `--current` so a pane command targets the calling pane. Omitting a
target may use the UI-focused pane, which can belong to the user or another
client.

Discovery commands:

```bash
herdr workspace list
herdr tab list --workspace "$HERDR_WORKSPACE_ID"
herdr pane current --current
herdr pane list --workspace "$HERDR_WORKSPACE_ID"
herdr agent list
```

Creation responses expose the IDs to use next: `workspace create` returns
`.result.workspace`, `.result.tab`, `.result.root_pane`; `tab create` returns
`.result.tab`, `.result.root_pane`; `pane split` returns the new pane as
`.result.pane`.

## Start and coordinate an agent

Default to a sibling pane in the current tab and the current working directory.
Do not create a workspace, tab, worktree, or different cwd unless the user asks
for that topology or location.

Honour a requested direction; otherwise inspect the caller pane:

```bash
herdr pane layout --pane "$HERDR_PANE_ID"
```

Split a wide pane right, a narrow/tall pane down. Avoid repeated same-direction
splits. Keep focus in the calling pane and preserve cwd:

```bash
herdr pane split --current --direction right --cwd "$PWD" --no-focus
```

Start a supported agent in an available shell pane (at its interactive prompt,
shell in foreground, no foreground command/editor/agent):

```bash
herdr agent start reviewer --kind codex --pane <returned-pane-id>
```

Use the kind the user asked for; run `herdr agent` for the installed kind list.
Pass native agent arguments only after `--`. A successful `agent start` returns
only after Herdr detects the agent and considers it ready for input; if it
blocks during startup the command returns `agent_not_ready` but the name stays
usable for `agent read` / `agent send-keys`. Startup timeout defaults to 30s.

Submit work through the agent surface:

```bash
herdr agent prompt reviewer "Review the current diff and report only actionable findings." --wait --timeout 120000
```

`agent prompt` honours the pane's bracketed-paste mode, sending text plus an
encoded Enter after a short delay. It refuses an agent sitting at an approval
or question dialog with `agent_blocked` — inspect the UI and ask the user
before answering it. `--wait` waits for the first settled `idle`, `done`, or
`blocked` state; do not repeat those defaults with `--until`. A prompt from a
non-working state must show an observed lifecycle change within five seconds,
otherwise Herdr returns `agent_prompt_stalled`.

Use `--until` only for a state-specific workflow:

```bash
herdr agent wait reviewer --until blocked --timeout 120000
```

Send logical keys for interactive agent UI controls:

```bash
herdr agent send-keys reviewer esc
herdr agent send-keys reviewer ctrl+c
```

Herdr validates all keys before writing bytes. Read results through the
resolved agent:

```bash
herdr agent get reviewer
herdr agent read reviewer --source recent-unwrapped --lines 120
```

If a wait fails or returns `blocked`, run `agent get` / `agent read` before
deciding what input to send. Use the pane surface only when raw terminal
control is intentional.

## Run an ordinary command in another pane

```bash
herdr pane split --current --direction right --cwd "$PWD" --no-focus
herdr pane run <returned-pane-id> "just test"
herdr pane wait-output <returned-pane-id> --match "test result" --timeout 120000
herdr pane read <returned-pane-id> --source recent-unwrapped --lines 120
```

`pane run` atomically sends command text and Enter. `pane wait-output` searches
the selected snapshot immediately, so already-existing output can match;
`--match <text>` is a literal substring, `--regex <pattern>` a Rust regex.
Omitting `--timeout` waits indefinitely.

Read sources: `visible` (rendered viewport), `recent` (recent rendered output,
soft wraps included), `recent-unwrapped` (soft wraps joined — prefer for logs
and transcripts), `detection` (plain-text bottom-buffer snapshot used for
agent detection). Use `--format ansi` when colors/styling are the evidence.

`--lines` draws on the pane's screen plus host scrollback. If more lines do
not reveal a completed response, the agent is likely on the terminal's
alternate screen: rows leaving the alternate screen never enter Herdr's host
scrollback. Fallback: ask the agent to write its complete response as Markdown
in a temporary directory and reply only with the file path, then read that file
directly with `read_file`. Do not request file output in the initial prompt.

## Run a long-lived service for the user

This user wants dev servers and other long-running services to run **in a herdr
pane**, visible in their terminal, not as a background process of the agent
session: split a pane to the **right** of the agent's pane and start the
service there.

```bash
herdr pane list --workspace "$HERDR_WORKSPACE_ID"          # find the agent's pane
herdr pane split <agent-pane-id> --direction right --cwd "$PWD" --no-focus
herdr pane run <new-pane-id> "pnpm start"                  # foreground in that pane
herdr pane focus --direction right --pane <agent-pane-id>  # show it to the user
```

Rules for this workflow:
- The service's output lives **in the pane**. Read it with
  `herdr pane read <pane-id> --source recent-unwrapped --lines N`; a log file
  the agent redirected earlier goes stale the moment the service moves panes.
- Restart the service by sending it a key (`herdr pane send-keys <pane-id>
  ctrl+c`) and re-running the command in the same pane — do not spawn a second
  instance elsewhere.
- After killing a process by hand, check for orphans (`pgrep`, `ss -ltnp`): a
  killed parent can leave the real server child alive, still holding the port
  and running its own workers.

Pitfalls:
- `--current` can fail with `pane_not_found`: the injected `HERDR_PANE_ID` goes
  stale when the agent's pane was moved or re-created. Resolve the real pane
  from `herdr pane list` (the one with your agent, or the focused one) and pass
  its id explicitly.
- `herdr pane focus` takes a direction, not a pane id: `herdr pane focus
  --direction right --pane <id>`.

## Safety and coordination rules

- Use `--no-focus` for background work unless the user asked to switch context.
- Use `--current`, an explicit pane ID, or a unique agent name — never rely on
  another client's focused pane.
- Parse IDs from JSON responses; do not derive them from sidebar order.
- Do not close workspaces, tabs, panes, or sessions you did not create unless
  explicitly asked.
- Never run `herdr server stop` from an active session unless the user intends
  to stop the server and its pane processes.
- Never kill the main Herdr process. Use named test sessions for isolated
  experiments.
- CLI server errors are JSON on stderr with exit status 1; CLI syntax errors
  exit with status 2.

## Pitfalls

- Running bare `herdr` inside a pane would nest a client — Herdr blocks nested
  launches by design.
- `agent read --lines 200` may still be empty on alternate-screen agents; that
  is expected, not a hang.
- `done` vs `idle` depends on whether the focused client has seen the tab; both
  mean "ready for input".
- Herdr is not tmux: `tmux`/`zellij` commands and configs do not apply.
- A Hermes pane that always shows `idle` is usually a stale detection
  manifest, not a broken integration. `herdr integration status` proves the
  integration is installed; it does not prove state detection works. Check
  `herdr agent explain <pane>` — `fallback_reason: default_known_agent_idle_fallback`
  with `rule: none` means the manifest's rules missed the screen. Fix with a
  local override at `~/.config/herdr/agent-detection/<agent>.toml`, then
  `herdr server reload-agent-manifests`. The Hermes integration reports session
  *identity* only; state always comes from screen detection.
- The Hermes plugin reports session identity only for `platform` in
  {cli, tui, desktop, acp}. Conversations served by the Hermes **gateway**
  (`platform=local`) never report identity, so their panes show
  `agent_session: None` even though state detection works. That is expected.
- `pane report-agent-session` cannot clear a previously reported session id:
  passing `agent_session_id: null` or `""` is ignored, and `release-agent` /
  `clear_agent_authority` clear state but leave the stored id. To correct a
  wrong id, report the real one with a higher `--seq` (the plugin uses
  `time.time_ns()`, so use `time.time_ns() + 1e12`).
- Pane ids in `HERDR_PANE_ID` go stale after a Herdr server restart (panes are
  renumbered). A long-lived gateway keeps the old id, so its reports fail with
  `pane_not_found`. Resolve panes from `herdr pane list`, not from inherited
  environment variables.

## Verification

- Confirm the pane is Herdr-managed: `test "${HERDR_ENV:-}" = 1`.
- Confirm the session view: `herdr agent list` returns the expected live agents
  with states; `herdr status` summarises the runtime.
- After `agent start`, `herdr agent get <name>` shows the agent and a
  classifiable state (not `unknown`) before prompting.

Upstream: https://github.com/herdrdev/herdr (Apache-2.0),
https://herdr.dev/docs/ — the installed binary's `--help` is authoritative.