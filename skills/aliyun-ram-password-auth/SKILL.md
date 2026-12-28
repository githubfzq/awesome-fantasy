---
name: aliyun-ram-password-auth
description: Authenticate Alibaba Cloud CLIs with RAM password only.
version: 1.0.0
license: MIT
author: Hermes Agent
metadata:
  hermes:
    tags: [aliyun, alibaba-cloud, ram, oauth, workbench, credentials]
---

## When to Use

The user has Alibaba Cloud **RAM username/password** (console logon) but **no AccessKey ID/Secret**, and needs a CLI tool to make OpenAPI calls. The RAM console password is NOT an API credential — no Alibaba Cloud API accepts it directly.

## Core Fact

Alibaba Cloud API auth accepts: AccessKey (AK/SK), STS token, RAM role assumption, ECS RAM role (IMDS), external credential process, credentials URI, CloudSSO, and OAuth. There is **no** "RAM username/password" mode anywhere in the official SDKs.

The RAM username/password works as an **indirection**: it is used to log into the Alibaba Cloud console, which is where you obtain a real credential. The Alibaba Cloud CLI's **OAuth mode** automates this via a browser login that ends in an OAuth token (AK/ST-equivalent), which the CLI persists into `~/.aliyun/config.json` as `oauth_access_token` / `oauth_refresh_token` / `oauth_access_token_expire` / `oauth_site_type`.

## Step 1 — Install the Alibaba Cloud CLI

```bash
curl -fsSL -o /tmp/aliyun-cli.tgz https://aliyuncli.alicdn.com/aliyun-cli-linux-latest-amd64.tgz
tar xzf /tmp/aliyun-cli.tgz -C /tmp && mkdir -p ~/.local/bin && cp /tmp/aliyun ~/.local/bin/ && chmod 755 ~/.local/bin/aliyun
aliyun version
```

## Step 2 — OAuth login with RAM username/password

```bash
aliyun configure --mode OAuth --profile ramuser --no-browser
```

- It prints a `https://signin.aliyun.com/oauth2/v1/auth?...` URL. The page title is **"RAM User Logon"** and it has `loginName` + `loginPassword` fields, plus a DingTalk QR-code tab.
- The user opens the URL, logs in with `<user>@<domain>` + password, and the browser redirects to `http://127.0.0.1:12345/cli/callback?code=...`.
- With `--no-browser` the user pastes that whole redirected URL back into the terminal. **The redirect page will fail to load — that is expected**, the code is in the address bar.
- On a headless/remote host, the browser lives on the user's own machine; the `127.0.0.1` callback cannot reach the server, so pasting the URL back is the only way. The CLI's local listener is just a placeholder for the URL shape.
- Drop `--no-browser` when the CLI runs on a desktop with a browser; it opens it automatically.
- `aliyun configure --mode OAuth` is the mode the CLI itself labels "(Recommended)".

Alternative RAM-password-driven modes, when the account uses CloudSSO:
`aliyun configure --mode CloudSSO --cloud-sso-sign-in-url <url> --cloud-sso-account-id <id> --cloud-sso-access-config <file>`

## Step 3 — Point workbench at the aliyun profile

`workbench` has **no** username/password mode (its `config` menu offers exactly 7 modes: AK, StsToken, RamRoleArn, CredentialsCmd, CredentialsURI, EcsRamRole, AliyunCLI — confirmed by `strings` on the binary; there is no Password/RamUser constant).

Use the **AliyunCLI** mode, which reads `~/.aliyun/config.json` **directly** — the `aliyun` binary does NOT need to be on PATH (verified by running workbench with a stripped PATH).

Write `~/.workbench/config.json` (mode `0600`):

```json
{
  "current": "default",
  "profiles": {
    "default": {
      "mode": "AliyunCLI",
      "aliyun_profile": "ramuser"
    }
  }
}
```

`aliyun_profile` must equal the profile `name` in `~/.aliyun/config.json`. Without it: `profile "ramuser" not found in config` (exit 4).

Then verify with a real call:

```bash
workbench config list
workbench list ack --profile default --output json
```

## Format Requirements (credentials-go CLI profile schema)

workbench parses `~/.aliyun/config.json` with the aliyun CLI's own schema. Verified by probing the binary:

- Top level: `{"current": "...", "profiles": [ {...} ], "meta_path": ""}` — `profiles` is an **array**, not a map.
- Each profile needs `name` and `mode`. For `mode: "OAuth"` you **must** set `oauth_site_type` to `CN` or `INTL`, or you get `invalid site type, support CN or INTL` (exit 1). Without `oauth_site_type` the profile fails to parse at all.
- Field names are identical in both binaries (verified against `strings`): `oauth_access_token`, `oauth_refresh_token`, `oauth_access_token_expire`, `oauth_site_type`, `cloud_sso_access_config`, `cloud_sso_sign_in_url`, `cloud_sso_account_id`, `oidc_provider_arn`, `oidc_token_file`, `ram_role_arn`, `source_profile`, `external_id`, `credential_process`, `sts_token`, `access_key_id`, `access_key_secret`.
- A profile that parses but has a stale token fails at the API with `failed to refresh token, status code: 400` (OAuth) or `CloudSSO access token is empty or expired, please re-login with cli` (CloudSSO).

## CredentialsCmd Mode — Exact Key Name

The SKILL.md for workbench says the mode takes a command, but the **config key is `process_command`, not `credentials_cmd`**. Using `credentials_cmd` yields `process_command is required for CredentialsCmd mode` (exit 4).

```json
{"mode": "CredentialsCmd", "process_command": "/abs/path/to/helper.sh"}
```

The helper must print JSON on stdout: `access_key_id`, `access_key_secret`, `security_token`, `expiration` (RFC3339). Verified working end-to-end.

## Credentials URI Mode

```json
{"mode": "CredentialsURI", "credentials_uri": "http://host:port/creds"}
```

## Pitfalls

1. **`workbench config` is interactive and hangs in a non-TTY Agent session.** Never run it bare. Prefer writing `~/.workbench/config.json` directly (the SKILL.md fallback), or have the user run it in their own terminal.
2. **`workbench config set` only accepts `language`, `log_level`, `agent`** — it cannot set credentials. Credential changes need a full `workbench config` or a hand-written file.
3. **`--limit` for `workbench list ecs` must be 10–100.** The ECS API page-size floor is 10; `--limit 3` fails with `--limit must be between 10 and 100`.
4. **RAM policy errors look like auth errors.** `403 Forbidden.RAM` / `NoPermissionType: ImplicitDeny` means the credential is **valid** and correctly signed but the RAM user lacks the action (e.g. `ecs:DescribeInstances`). Do not go hunting for a different credential. `list ack` may still succeed while `list ecs` is denied — different API products have different policy attachments.
5. **Never print AK/SK.** Read them programmatically into the config file. If displaying an existing config, redact. `~/.ossutilconfig` in some setups contains real keys whose values are masked in tool output — write them to the new config in Python rather than echoing them.
6. `workbench` reads `~/.aliyun/config.json` by itself; `ALIBABA_CLOUD_CONFIG_FILE` and `ALIBABA_CLOUD_PROFILE` are also honoured by the embedded credentials-go library.
