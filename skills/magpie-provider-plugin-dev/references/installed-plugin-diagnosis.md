# Diagnosing installed Magpie plugins (Windows host, from WSL)

Workflow for a Magpie provider plugin that misbehaves at runtime (quota card
empty, usage errors) when the fix belongs upstream or to configuration, not to
the local providers-hub repo.

## 1. Locate the installed plugin and read its bundled doc FIRST

- Installed plugins live in `C:\Users\<user>\.config\magpie\plugins\node_modules\`
  (from WSL: `/mnt/c/Users/1data/.config/magpie/plugins/node_modules/`). The
  registry is `plugins.json` (specs + options); tarballs of installed versions
  sit in `plugins/dist/`.
- The installed plugin's own `README.md` IS the official documentation for the
  installed version — read it before any web search. `package.json` gives the
  exact version and the upstream repo. The bundled doc usually documents the
  failure mode verbatim (its 排查/额度 sections); diagnose against it, not
  against the latest upstream README.
- Plugin options/UI switches: `magpie plugin options <provider-id> '<json>'`.

## 2. Magpie layout on the Windows host

| What | Path (Windows) |
|---|---|
| Config/state | `C:\Users\<user>\.config\magpie\` (`logins.json`, `limit-notices.json`, `balance-*.json`, `plugin-*.json`) |
| App logs | `%LOCALAPPDATA%\magpie\logs\app.log` (+ `app.old.log`) |
| App / CLI binary | `%LOCALAPPDATA%\Programs\magpie\magpie.exe` |
| Provider state (per plugin) | `%LOCALAPPDATA%\Temp\magpie-<plugin>-*` workdirs |

`limit-notices.json` shows per-account 429/quota notices with reset times —
check it before blaming the usage page.

## 3. Probe from WSL

- Run Windows binaries with `cmd.exe /c '<exe> args' 2>&1`. The UNC-cwd warning
  lines at the top are harmless noise.
- The magpie CLI talks to the **running** app — no second instance is started:
  - `magpie quota <provider> --json` — show cached quota state
  - `magpie quota refresh <provider> --json` — force a live read (this is the
    reproduction step for an empty usage card; read the `error` field)
- Grep `app.log` for the plugin's tagged JSON lines
  (`plugin: [<bridge-name>] {"event":...}`). Per-turn token-usage events are
  noise for quota diagnosis — filter by event name first.

## 3.5 How Magpie feeds a proxy to plugin-spawned programs (verified 2026-12-06)

- Magpie's plugin-host runtime (embedded in `magpie.exe`, not in the plugin) patches
  `Bun.spawn`/`Bun.spawnSync` with a `guard()` that calls `proxied(env)`: if the env
  already carries HTTPS_PROXY/HTTP_PROXY/ALL_PROXY (any case) it is left alone;
  otherwise the child gets `HTTPS_PROXY`+`HTTP_PROXY` = the **provider's own proxy**
  (AsyncLocalStorage `via`, the one set in the Providers page / `providers.json`) when a
  request for that provider is in context, else Magpie's global proxy
  (`MAGPIE_HTTPS_PROXY`/`MAGPIE_HTTP_PROXY`/`MAGPIE_ALL_PROXY` re-exported), and
  `via === "direct"` adds none. Children also get `NODE_USE_ENV_PROXY=1`.
- Magpie renames its own `*_PROXY` to `MAGPIE_*_PROXY` in the host env on purpose
  (Bun reads `*_PROXY` once and a fetch cannot opt out), so a plugin that spawns a CLI
  inherits only `MAGPIE_*_PROXY` — useless to Go/Node CLIs. The agy-cli plugin does no
  translation: `platform.mjs` `childEnv()` just copies `process.env` + account env, and
  `grep -i proxy` finds no proxy handling in its code at all. Hence **per-provider proxy
  reaches agy children only through Magpie's spawn wrapper, i.e. only for spawns that run
  inside that provider's request context.**
- Diagnose with: `grep -a 'host starts with' app.log` (Magpie logs the proxy vars the
  host was given — "no proxy" when Magpie itself has none), and by running the Windows CLI
  with a proxy in its own env: `cmd /c 'set HTTPS_PROXY=http://127.0.0.1:7899&& set
  HTTP_PROXY=…&& magpie.exe quota refresh <provider> --json'` — the log then shows those
  vars and the provider's child behavior changes (proves the env, not the plugin option,
  is what decides).
- `agy usage` (print mode) honors standard `HTTP(S)_PROXY` (Go): a bogus proxy gives
  `proxyconnect tcp: dial tcp 127.0.0.1:1: refused`, i.e. it inherits whatever Magpie's
  process env has. Its quota call is `POST https://daily-cloudcode-pa.googleapis.com/
  v1internal:loadCodeAssist`.
- FlClash-family probe (Windows, WSL-driven): Clash API on `127.0.0.1:9090` —
  `GET /configs` (mixed-port, mode), `GET /proxies` (Selector/URLTest groups and their
  current node), `GET /connections`; `GET /proxies` needs `curl -o file` then parse, since
  PSObject enumeration over the nested dict returns nothing.

## 4. agy-cli (Antigravity local agy CLI) quota mechanism

- Quota source: the plugin runs `agy usage` (agy ≥ 1.5.22; older: `agy -p
  /usage`) — agy's **print mode**, never direct token calls to Google. Magpie
  reads only on demand, caches the result, and backs off 10 minutes after a
  failed read. Magpie waits 20 s; the plugin's budget is 45 s
  (`AGY_BRIDGE_USAGE_TIMEOUT_MS`, max 120000) — slow/proxied reads show
  "agy 还在读" and serve last-read numbers.
- Key asymmetry: agy's **print mode and `agy models`** refuse on Google's
  region-eligibility check ("not eligible for Antigravity … not currently
  available in your location") while agy's **interactive UI and ACP serve
  normally**. So interactive `/usage` in a terminal shows numbers while the
  Magpie usage card shows the rejection — this is documented behavior, not a
  network failure.
- On region rejection the plugin falls back to reading the agy TUI status bar —
  which requires a terminal and is **not implemented on native Windows** (the
  bundled README says so), so Windows shows the rejection instead of numbers.
- Plugin env vars (`AGY_BRIDGE_*`) are inherited from the magpie **process**:
  set them as user env vars (`setx`), then quit magpie from the tray and
  relaunch — shell exports elsewhere never reach it.
- **Account-level eligibility, not the network** (confirmed 2026-12-06 by two independent
  projects): Antigravity rules on the country on the account's **Google Terms of Service
  page** (`policies.google.com/terms`), not on exit IP, Play country or billing address.
  Proxy/VPN egress — even in a supported region — does not change the ruling; switching
  nodes reproduces the same refusal. gugu PR #4640 traced it in the agy 1.5.24 binary:
  the gate is `printmode.run → printmode.waitForEligibility →
  backend.(*AuthStatus).EligibilityError`; only print mode, the TUI store and the
  usage/models entry points read it, **no `acp/*` does** — hence chat works while
  `agy usage` / `agy -p /usage` exit 1. magpie plugins#1602 adds: `loadCodeAssist`
  returns one `ineligibleTiers: [free-tier (UNSUPPORTED_LOCATION)]` entry next to
  `paidTier: g1-pro-tier`, and the TUI `/usage` panel still reads everything.
  Remedies users report: fix the ToS country (Country Association Form, use the target
  country's IP, submit once, 24–48 h+), age verification, personal `@gmail.com`, then
  `/logout`+`/login` in agy and `Antigravity: Reset Onboarding`. Client-side workaround:
  stop reading quota through print mode (gugu #4640; Orca #48162 proposes the direct
  `loadCodeAssist` + `retrieveUserQuotaSummary` read that this plugin's `usage.mjs` uses).
  **Do not poll print mode hard on an ineligible account** — Orca #48162 reports an
  account disabled with a ToS 403 after ~17 failed runs in an hour.
