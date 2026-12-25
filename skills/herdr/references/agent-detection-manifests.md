# Agent detection manifests

How Herdr decides that a pane showing `idle`, `working`, or `blocked`. Read this when `herdr agent explain` reports `rule: none` with `fallback_reason: default_known_agent_idle_fallback`.

## Two ways an agent gets a state

1. **Self-reporting** — the agent's own integration calls `herdr pane report-agent` with a state. Herdr trusts those reports and stops reading the screen. The `herdr` integration for Hermes only reports *session identity* for resume, not lifecycle, so Hermes stays screen-based.
2. **Screen manifest** — Herdr matches the live bottom of the pane against rules in a per-agent manifest.

## Where manifests live

| Kind | Path |
| --- | --- |
| Cached remote (auto-updated from herdr.dev) | `~/.local/state/herdr/agent-detection/remote/<agent>.toml` |
| Local override (always wins) | `~/.config/herdr/agent-detection/<agent>.toml` |

Never hand-edit the cached remote copy: the background manifest updater replaces it. Put changes in the local override.

Inspect and reload:

```bash
herdr server agent-manifests          # active vs cached version, and whether a local override shadows the remote
herdr server reload-agent-manifests   # apply the override to the running server (no Herdr restart)
herdr server update-agent-manifests   # fetch remote manifest updates now
```

`herdr server agent-manifests` is a subcommand of `herdr server`; there is no top-level `herdr agent-manifests`.

The remote catalog is public: `https://herdr.dev/agent-detection/index.toml` lists every agent and points at `<agent>.toml`. Fetch a single manifest directly from `https://herdr.dev/agent-detection/<agent>.toml` to diff it against a local override. Product docs (state semantics, why blocked detection is deliberately strict): `https://herdr.dev/llms.txt` indexes them; `docs/agents.mdx` and `docs/add-herdr-support.mdx` are the two relevant pages.

## Manifest schema

```toml
id = "hermes"
version = "2026.11.06.1"     # must be present
min_engine_version = 2
updated_at = "2026-11-06T03:40:00Z"
aliases = ["hermes-agent"]   # extra process names that count as this agent

[[rules]]
id = "busy_working"
state = "working"            # working | idle | blocked
priority = 1050             # higher wins when several rules match
region = "bottom_non_empty_lines(2)"
visible_working = true      # drives the sidebar badge
contains = ["ctrl+c stop"]
```

Matchers on a rule: `contains` (literal substrings), `regex`, `line_regex` (per-line Rust regex; add `(?i)` for case-insensitive), plus combinators `all`, `any`, `not`. Each of those holds a list of matcher groups; a group is a table with one of the matcher keys.

Regions:
- `osc_title` — the pane's OSC window title
- `bottom_lines` / `bottom_non_empty_lines(N)` — the last N non-empty lines of the live bottom buffer
- `whole_recent` — recent output
- `after_current_prompt_block_marker` / `before_current_prompt_block_marker` — relative to the current prompt

Prefer `bottom_non_empty_lines(N)` over `bottom_lines` for UI that ends with a separator or status row.

## Writing a rule that matches a real agent

1. Capture the screen in each state you care about:
   ```bash
   herdr pane read <pane-id> --source detection > /tmp/state.txt
   ```
   `--source detection` is the plain-text bottom-buffer snapshot Herdr itself matches against.
2. Read the actual strings out of the agent's source rather than guessing. For the Hermes CLI, the footer hints and panel titles are locale strings: `locales/en.yaml` under `cli.modern.*`, `cli.tui.*`. Grep the checkout for the literal (e.g. `hint_stop`, `approval_title`) instead of pattern-matching the binary.
3. Anchor on strings unique to that state. A busy footer hint is a better `working` signal than a generic spinner; a panel title plus its confirm hint is a better `blocked` signal than one keyword.
4. Give every state its own rule, including `idle`. Without an `idle` rule the pane falls back to idle silently and you cannot tell a matched idle from a failed match.
5. Replay each captured screen before touching the live server:
   ```bash
   herdr agent explain --file /tmp/state.txt --agent <kind>
   ```
   Confirm `rule:` names the rule you expect and `state:` is what you expect. A rule that is silently wrong still returns a plausible state.

## Pitfalls

- A stale manifest fails **silently**: no error, no warning, every pane just says `idle`. Always check `rule:` in `agent explain` — a correct-looking `state:` with `rule: none` is the fallback, not a match.
- Matchers are case-sensitive by default. `contains = ["dangerous"]` will not match a panel titled `Dangerous Command`; use the real capitalization or `line_regex = ['(?i)...']`.
- Matcher arrays are ANDed, not ORed: putting two alternative `line_regex` patterns in one array makes the rule require both. Use `any` for alternatives, or a single regex.
- For the Hermes CLI, do not anchor `working` solely on `Working…`: the same spinner row also shows random thinking verbs such as `processing...` and `reflecting...`. Match the braille spinner row itself; this also works in narrow panes where the `ctrl+c stop` footer disappears.
- Do not rely on a rule that needs the terminal to be wide. Footer hints are dropped below a width threshold, so a rule keyed on a footer hint alone silently stops working in a narrow pane. Give the state a second, width-independent rule.
- The pane's OSC title is frequently plain text with no state glyph. Rules anchored on `osc_title` only fire for agents that deliberately write one.
- An `idle` rule matching the bare prompt character can also match while the agent is mid-turn. Keep `idle` at a low priority and anchor `working`/`blocked` above it.
- Do not hand-write the rule strings from memory of the agent's UI. Read them out of the agent's own source — for the Hermes CLI, `~/.hermes/hermes-agent/locales/en.yaml` holds every footer hint and panel title under `cli.modern.*` and `cli.tui.*` (`hint_stop`, `hint_interrupt`, `approval_title`, `clarify_title`, `sudo_title`, `hint_approval`). The upstream manifest is often stale precisely because it was written against a different UI revision than the one installed.
- Diff the upstream manifest against the installed agent before authoring anything, so you can see which assumption broke: `curl -s https://herdr.dev/agent-detection/<agent>.toml` and compare its regions and matchers with what the agent actually draws.
- The upstream manifest may be updated on herdr.dev after you write an override. A local override shadows it permanently, so re-read the upstream file when the agent ships a new UI rather than accumulating local patches.