---
name: magpie-cli
description: "Use when listing or filtering magpie's models and providers."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [magpie, models, providers, gateway, catalog, cli]
---

# magpie CLI

magpie is a local model router: it holds provider keys, exposes one OpenAI-compatible
gateway, and every agent (Hermes, Claude Code, Codex, OpenCode, …) picks models through it.
Providers appear to agents as `<provider>/<model>` ids.

## When to Use

- The user asks which models a provider or vendor offers, or how to filter magpie's model list
  (by vendor, by provider, by model family).
- A model is missing from `magpie models` and you need to know whether it exists at all.
- Wiring a client (Hermes, an SDK, curl) to the magpie gateway's base URL and model ids.
- Debugging a provider's model count, key, or catalog staleness after a refresh.

Not for: the magpie desktop app's UI, or managing provider keys (that is `magpie provider add`).

## Always-on rules

- **Discover with the CLI's own help, never from memory.** `magpie --help`, `magpie model help`,
  `magpie provider help`, `magpie group help` are the authoritative command lists. The binary is
  a Go blob whose help text changes between releases; guessing a subcommand wastes a session.
- **Flags are not free-form.** `magpie models --json` and `magpie models --all` do NOT exist —
  the first positional argument is an AGENT name, so an unknown flag is parsed as an agent and
  errors with "unknown agent". Use `magpie <command> help` for real options.
- **`magpie models` is a chat-only view.** It lists only models an agent can actually pick.
  Decide/router models and image-generation models are absent from it AND from the gateway's
  `GET /v1/models`. To see the complete catalog, read the refreshed cache file
  (see `references/remote-magpie-catalog.md`).
- **The vendor of a model is the first path segment of its id** (`openrouter/nvidia/…` → vendor
  `openrouter`; `vllm-deploy/vllm-sr/vela3-mini` → vendor `vllm-deploy`). Filter by prefix, not by
  a separate vendor field — for remote-magpie entries the `Provider` field is empty and
  `owned_by` is unreliable (it counts routing-group members, not vendors).
- **Refresh before answering.** Run `magpie sync` so the catalog matches what the user just
  refreshed in the app; it writes the catalog and per-provider model lists and prints counts.
- **Filter with `jq`, do not scrape the human-formatted output.** `magpie provider models <id>`
  truncates with "… N more"; the cache JSON is complete.

## Task recipes

### Which models does a provider expose?

```bash
magpie providers                       # every provider: host, key, model count, who uses it
magpie provider models <provider-id>   # head of that provider's list (truncated)
magpie sync                            # refresh catalog + per-provider lists
```

### Filter a model list by vendor

Use the cache-based helper (complete list, includes decide/image models). The script sits in this
skill's `scripts/` directory — copy it out or run it by its path there:

```bash
magpie-vendor.sh                 # vendor -> model count
magpie-vendor.sh vllm-deploy     # every model of one vendor
magpie-vendor.sh openrouter --chat   # only models an agent can chat with
```

Raw equivalents and field notes: `references/remote-magpie-catalog.md`.

### Point a client at the gateway

The gateway serves `/v1/chat/completions`, `/v1/responses`, `/v1/messages`,
`/v1beta/models/*`, plus `/v1/magpie/{quotas,usage,route,trace}`. Model ids are the same
`<provider>/<model>` strings the CLI prints, so a client config needs no rewriting.

## Pitfalls

- **Don't conclude a vendor is absent from `magpie models`.** It may be a decide-only vendor
  (e.g. one that only serves router models) and therefore invisible in every chat listing.
  Check the cache before reporting "no such vendor", and ask the gateway for the decision
  side explicitly: `curl -s -H 'X-Magpie-Deciders: 1' http://127.0.0.1:3425/v1/models`.
- **Don't compare `/v1/models` counts to `magpie models` counts and call it a bug.** The gateway
  serves the chat side; the cache also holds decide-side and draw-side entries.
- **Don't hand-edit `~/.config/magpie/providers.json`.** It is live state for the running gateway;
  use `magpie provider add|key|rm` so the gateway picks the change up.