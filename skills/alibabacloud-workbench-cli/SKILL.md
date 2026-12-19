---
name: alibabacloud-workbench-cli
description: Agent-native CLI for managing ECS instances without public IPs, primarily for single-instance operations. It supports millisecond-level remote command execution and large file transfers up to 1GB. It offers seven authentication modes (AK, StsToken, RamRoleArn, CredentialsCmd, CredentialsURI, EcsRamRole, and AliyunCLI). Use it to run commands, deploy code, view logs, check processes, transfer files, or query and filter ECS instance lists. It also lists ACK clusters and Simple Application Server (SWAS) instances, connects to SWAS for exec/transfer, and runs local Kubernetes clients (kubectl, Helm) against an ACK cluster's private API Server through a Workbench tunnel, with no public cluster endpoint. Requires the workbench CLI binary installed (Linux/macOS amd64/arm64, Windows amd64) and network access to *.aliyuncs.com and Workbench backend WebSocket endpoints.
version: 1.2.0
---

# Workbench CLI Expert

Help users operate Alibaba Cloud ECS instances — especially those **without public IP addresses** — using the `workbench` command-line tool. Core capabilities for Agent workflows: millisecond-level remote command execution (`exec`) and file transfer up to 1GB (`upload`/`download`). It also reaches ACK clusters: `list ack` finds a cluster and `ack exec` runs a local `kubectl` / Helm against it through a private tunnel. Simple Application Server (SWAS) is covered too: `list swas` finds an instance, and `connect` / `exec` / `upload` / `download` accept SWAS IDs directly. This skill covers: install → configure credentials → exec/transfer → ACK access → SWAS access → manage sessions → troubleshoot errors.

> **Running inside the `alibabacloud-workbench` plugin?** Then a SessionStart hook already checked (and, if needed, installed) the CLI, and injected the binary path plus credential state into the conversation. Two helpers are available — always call them with `bash`:
> `bash "${QODER_PLUGIN_ROOT}/scripts/install-cli.sh"` (install/upgrade, user scope, no sudo) and
> `bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" check|set|verify|show` (credentials).
> The `/alibabacloud-workbench:setup` command wraps both; `/alibabacloud-workbench:doctor` diagnoses.
> Skip to step 3 whenever the injected status says the CLI is present and credentials are `ok`.

## Instructions

### 1. Install the Workbench CLI

**Pre-check:**

```bash
workbench version     # Should print version, commit, build date
```

If `workbench` is not on `PATH`, it may still be installed in a user-scope directory. Check, in order:
`~/.workbench/qoder/bin-path` (written by the plugin), `/usr/local/bin/workbench`, `~/.local/bin/workbench`.
When the binary is not on `PATH`, invoke it by absolute path for every command instead of editing shell profiles.

**Plugin-managed install (preferred inside Qoder):**

```bash
bash "${QODER_PLUGIN_ROOT}/scripts/install-cli.sh"              # latest, no sudo
bash "${QODER_PLUGIN_ROOT}/scripts/install-cli.sh" --version 0.2.0 --dir ~/.local/bin
```

It reuses the official installer (checksum-verified) and picks the first writable directory among
`/usr/local/bin`, `~/.local/bin`, and the plugin data dir. Set `WORKBENCH_QODER_AUTO_INSTALL=0` to disable
the automatic background install entirely; the install log is `${QODER_PLUGIN_DATA}/bootstrap.log`.

**Linux / macOS (manual):**

```bash
curl -fsSL https://workbench-cli.oss-cn-hangzhou.aliyuncs.com/install.sh | bash
```

**Windows (PowerShell):**

```powershell
irm https://workbench-cli.oss-cn-hangzhou.aliyuncs.com/install.ps1 | iex
```

Installs to `C:\Program Files\workbench\`. Note: on Desktop/RDP sessions, logoff and re-login is required for PATH to take effect.

**Upgrade:**

```bash
workbench upgrade                        # Upgrade to latest
workbench upgrade --version 0.2.0        # Upgrade to specific version
```

**ACK and SWAS need CLI v1.0.5 or newer.** The plugin's install script deliberately skips a
binary that is already present, so an older install is never upgraded automatically: when the
injected (or `workbench version`) output is below v1.0.5, run `workbench upgrade` — or
`bash "${QODER_PLUGIN_ROOT}/scripts/install-cli.sh" --force` — before using `list ack`,
`ack exec`, `list swas` or a SWAS instance ID. On an older binary those commands do not exist.

### 2. Configure credentials

Credentials are stored in `~/.workbench/config.json` with `0600` permissions. **Never run bare `workbench config`** in an Agent session — it is interactive and will hang waiting on a TTY.

**Plugin-managed (preferred): `wb-config.sh`** — merges into existing profiles, enforces `0600`, and never echoes the secret. Pass the AccessKeySecret on **stdin** so it never lands in the process list:

```bash
# state of install + credentials (text or --json)
bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" check --json

# AK mode
printf '%s' '<AccessKeySecret>' | bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" \
  set --mode AK --access-key-id '<AccessKeyId>' --access-key-secret-stdin

# RamRoleArn mode (production; STS tokens auto-refresh)
printf '%s' '<AccessKeySecret>' | bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" \
  set --mode RamRoleArn --access-key-id '<AccessKeyId>' --access-key-secret-stdin \
      --ram-role-arn 'acs:ram::<account-id>:role/<role>' --profile prod --no-activate

# keyless modes
bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" set --mode CredentialsURI --credentials-uri '<url>'
bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" set --mode CredentialsCmd --credentials-cmd '<command>'
bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" set --mode AliyunCLI --aliyun-profile '<profile>'   # reuse local aliyun CLI; omit --aliyun-profile to follow its current

# live check: one real API call
bash "${QODER_PLUGIN_ROOT}/scripts/wb-config.sh" verify --region cn-hangzhou
```

The helper also accepts `WORKBENCH_ACCESS_KEY_SECRET` / `WORKBENCH_STS_TOKEN` from the environment, which is the
right choice when the user does not want to paste the secret into the conversation.

**Fallback (no plugin helper available): write the file directly.**

```bash
# Create config directory
mkdir -p ~/.workbench

# Write config file (example: AK mode)
cat > ~/.workbench/config.json << 'EOF'
{
  "current": "default",
  "profiles": {
    "default": {
      "mode": "AK",
      "access_key_id": "<AccessKeyID>",
      "access_key_secret": "<AccessKeySecret>"
    }
  }
}
EOF

# Set secure permissions
chmod 600 ~/.workbench/config.json
```

**Config file schema by mode:**

AK mode:
```json
{
  "current": "default",
  "profiles": {
    "default": {
      "mode": "AK",
      "access_key_id": "LTAI...",
      "access_key_secret": "..."
    }
  }
}
```

RamRoleArn mode (auto-refreshes STS tokens):
```json
{
  "current": "default",
  "profiles": {
    "default": {
      "mode": "RamRoleArn",
      "access_key_id": "LTAI...",
      "access_key_secret": "...",
      "ram_role_arn": "acs:ram::123456789:role/WorkbenchRole",
      "role_session_name": "workbench-session"
    }
  }
}
```

CredentialsURI mode (HTTP endpoint returns credentials):
```json
{
  "current": "default",
  "profiles": {
    "default": {
      "mode": "CredentialsURI",
      "credentials_uri": "http://localhost:8080/credentials"
    }
  }
}
```

EcsRamRole mode (auto-fetch from IMDS on an ECS instance, no AccessKey):
```json
{
  "current": "default",
  "profiles": {
    "default": {
      "mode": "EcsRamRole"
    }
  }
}
```
> `role_name` is optional (auto-detected from IMDS when omitted). `disable_imds_v1` defaults to `true` (IMDSv2 hardened); set to `false` to allow IMDSv1 fallback on older instances. Only works when the CLI runs on an Alibaba Cloud ECS/ECI instance bound to a RAM role.

AliyunCLI mode (reuse credentials from the local Alibaba Cloud CLI, no AccessKey stored in workbench):
```json
{
  "current": "default",
  "profiles": {
    "default": {
      "mode": "AliyunCLI",
      "aliyun_profile": "myprofile"
    }
  }
}
```
> `aliyun_profile` is optional: omit it to follow the aliyun CLI's current profile (which also honours the `ALIBABA_CLOUD_PROFILE` environment variable). Requires the Alibaba Cloud CLI (`aliyun`) installed and configured locally (`~/.aliyun/config.json`).

| Mode | When to use |
| --- | --- |
| **AK** (default) | Development, long-lived credentials |
| **StsToken** | Temporary security credentials (AccessKey + STS Token) |
| **RamRoleArn** | Production, cross-account, least-privilege via STS role assumption (auto-refreshes tokens) |
| **CredentialsCmd** | Zero-trust / Vault integration — external command outputs credential JSON |
| **CredentialsURI** | Metadata service / sidecar — HTTP endpoint returns credential JSON |
| **EcsRamRole** | CLI runs on an ECS instance bound to a RAM role — auto-fetches STS credentials from IMDS, no AccessKey needed |
| **AliyunCLI** | Reuse credentials from the local Alibaba Cloud CLI (`~/.aliyun/config.json`) — no AccessKey stored in workbench |

**Profile management (non-interactive):**

```bash
workbench config list                     # List all profiles (* marks active)
workbench config switch --profile prod    # Switch active profile
workbench config get                      # Show current profile details (JSON)
workbench config get --profile prod       # Show specific profile details
workbench config delete --profile old     # Delete a profile (cannot delete active)
```

### 3. Command reference

```
workbench
├── exec             # Execute remote command (non-interactive, millisecond-level)
├── upload           # Upload local file to instance (up to 1GB, via OSS relay)
├── download         # Download file from instance (up to 1GB, via OSS relay)
├── list             # List ECS (ecs), ACK (ack), or SWAS (swas) resources
├── ack              # Run a Kubernetes client against one ACK cluster (exec)
├── session          # Session management (list / close / stats)
├── daemon           # Daemon lifecycle (start / status / stop)
├── config           # Credential configuration & profile management
│   ├── set          # Set a single config field
│   ├── list         # List all profiles
│   ├── switch       # Switch active profile
│   ├── get          # Show profile details
│   └── delete       # Delete a profile
├── upgrade          # Self-update
└── version          # Print version info
```

**Global flags:**

| Flag | Purpose | Default |
| --- | --- | --- |
| `--output` / `-o` | Output format: `text|json` | `text` |
| `--region` / `-r` | Alibaba Cloud region (e.g., `cn-hangzhou`). ECS commands can infer it from the instance ID. `list ack` uses it to narrow to one region. `ack exec` does not need it and ignores it: the daemon resolves the region from the cluster. SWAS session commands cannot infer it (SWAS IDs encode no region), so pass it or set a profile region; `list swas` falls back like `list ecs` (profile region, then `cn-hangzhou`). | auto-inferred from instance ID prefix |
| `--profile` / `-P` | Use a specific profile (overrides active profile). For `ack exec` the ACK session belongs to that profile. | current active profile |

### 4. List instances

```bash
workbench list ecs --region cn-hangzhou
workbench list ecs --region cn-hangzhou --status Running
workbench list ecs --region cn-hangzhou --tag env=prod --tag team=infra
workbench list ecs --region cn-hangzhou --instance-type ecs.g7.large
workbench list ecs --region cn-hangzhou --instance-name my-instance
workbench list ecs --region cn-hangzhou --image-id ubuntu_22_04_x64_20G_alibase_20230907.vhd
workbench list ecs --region cn-hangzhou --output json
```

`--region` is **required** for `list ecs`. Filters: `--status` (Running|Stopped|Starting|Stopping), `--tag` (key=value or key, repeatable, AND logic), `--instance-type` (e.g. ecs.g7.large), `--instance-name` (supports wildcards `*`), `--image-id`, `--vpc-id`, `--zone-id`, `--vswitch-id`, `--private-ip` (comma-separated), `--limit` (1-100, default 50), `--next-token` (pagination).

JSON output schema:

```json
[{
  "instance_id": "i-bp1xxxxx",
  "instance_name": "web-prod-01",
  "instance_type": "ecs.g7.large",
  "region_id": "cn-hangzhou",
  "status": "Running",
  "private_ip": "172.16.0.10",
  "public_ip": "",
  "os_type": "linux",
  "image_id": "ubuntu_22_04_x64_20G_alibase_20230907.vhd",
  "tags": {"env": "prod"}
}]
```

List ACK clusters (use it to find a cluster ID for `ack exec`):

```bash
workbench list ack                              # every region
workbench list ack --region cn-shanghai         # one region only
workbench list ack --page-number 2 --page-size 20
workbench list ack --output json
```

`--region` is optional here and never falls back to the profile region. Paging is
`--page-number` (default 1) and `--page-size` (default 50), both ≥ 1. Text columns are
`CLUSTER_ID NAME REGION TYPE STATE VERSION`; when more pages remain, the table is followed
by `Showing N of T clusters.` and the exact next-page command. JSON output schema:

```json
{
  "clusters": [{
    "cluster_id": "c8f1a2b3c4d5e",
    "name": "prod",
    "region_id": "cn-shanghai",
    "cluster_type": "ManagedKubernetes",
    "cluster_spec": "ack.pro.small",
    "state": "running",
    "current_version": "1.31.1-aliyun.1",
    "vpc_id": "vpc-xxx",
    "created": "2026-01-01T00:00:00+08:00"
  }],
  "page_info": {"page_number": 1, "page_size": 50, "total_count": 1}
}
```

List SWAS instances (Simple Application Server):

```bash
workbench list swas                              # flag → profile region → cn-hangzhou
workbench list swas --region cn-beijing
workbench list swas --region cn-beijing --status Running --tag env=prod
workbench list swas --region cn-beijing --page-number 2 --page-size 20
workbench list swas --region cn-beijing --output json
```

SWAS IDs are 32 hex characters with no `i-` prefix, so they encode no region. `list swas` resolves
the region like `list ecs` (flag → profile region → `cn-hangzhou`). Filters: `--status`,
`--tag`, `--instance-name`, `--plan-type`; paging is `--page-number` / `--page-size` (1-100).
JSON output:

```json
{
  "instances": [{
    "instance_id": "b06cd1d133534905a9433893458582ba",
    "instance_name": "web",
    "status": "Running",
    "region_id": "cn-beijing",
    "public_ip": "1.2.3.4",
    "private_ip": "10.0.0.1",
    "cpu": 2,
    "memory_gb": 4,
    "os_type": "linux"
  }],
  "page_info": {"page_number": 1, "page_size": 50, "total_count": 1}
}
```

### 5. Remote command execution

**Built-in safety**: The CLI is a non-interactive executor — it does NOT provide a persistent shell. Each invocation is isolated and stateless, which prevents accidental cascading damage from lingering shell sessions.

**Agent pre-check requirement**: Before executing destructive commands (e.g., `rm -rf`, `shutdown`, `reboot`, `mkfs`, `dd`, service stop/restart, or any command that deletes data or halts the system), the Agent MUST confirm with the user by describing the intended action, the target instance, and the potential impact. Do NOT execute destructive commands without explicit user approval.

```bash
workbench exec --instance-id i-bp1xxxxx --command "df -h"
workbench exec --instance-id i-bp1xxxxx --command "sleep 30" --timeout 10
workbench exec --instance-id i-bp1xxxxx --command "df -h" --output json
```

| Flag | Required | Description | Default |
| --- | --- | --- | --- |
| `--instance-id` / `-i` | Yes | Instance ID (ECS `i-…` or SWAS 32-hex) | — |
| `--command` / `-c` | Yes | Command to execute | — |
| `--timeout` | No | Timeout in seconds | `30` |
| `--product` | No | `auto|ecs|swas`; forced product when a session must be created | `auto` |

**SWAS targets**: `--product auto` recognizes a 32-hex ID as SWAS and treats everything else as ECS.
SWAS supports Linux/SSH only; Windows instances and `--auth-type certificate` are rejected before
login. SWAS session commands need a region (`--region` or a profile region) because SWAS IDs encode
none. SWAS sessions backed by SSM support only the interactive shell — `exec`, `upload` and
`download` fail with the usual SSM error.

**SWAS authentication**: `--auth-type none` (the default) is passwordless and is the only mode an
Agent can use. `--auth-type password` reads the password from an interactive terminal prompt with
no echo — there is no password field in `~/.workbench/config.json` and no flag to pass one, so in a
non-TTY session it fails with `authentication value required but stdin is not a terminal`. When
passwordless login is unavailable on the instance, tell the user to run the command in their own
terminal; do not try to script the password. `--auth-type certificate` is rejected for SWAS.

**Important**: Each `exec` invocation runs in an independent shell context. State (cd, export) is NOT preserved between calls. Use `&&` or `;` to chain commands that need shared context in a single invocation.

JSON output schema:

```json
{
  "instance_id": "i-bp1xxxxx",
  "session_id": "s-7f3c2a",
  "request_id": "E4A1...",
  "command": "df -h",
  "exit_code": 0,
  "stdout": "Filesystem ...\n",
  "output": "Filesystem ...\n",
  "stderr": "",
  "started_at": "2026-11-19T10:00:00+08:00",
  "duration": "128ms",
  "timed_out": false
}
```

Read **`stdout`**; `output` is the same text under the field name shipped before `stdout`
existed, kept only so older scripts keep working. `instance_id`, `request_id` and `timed_out`
are omitted when empty/false. On timeout the JSON is still printed (with `timed_out: true`
and whatever the command produced) and the CLI exits **124**.

### 6. File transfer

**Built-in safety**: The `upload` command has a built-in overwrite protection. When the remote destination file already exists, the CLI prompts for confirmation before overwriting:

```
Remote file "/root/id.txt" already exists (728 B, modified Jul 27 10:42). Overwrite? [y/N]
```

The default answer is **No** — if the user does not explicitly confirm, the upload is aborted. This prevents accidental overwriting of existing remote files.

**Agent pre-check requirement**: When using `upload` in automated/Agent workflows where interactive confirmation is not possible, the Agent MUST first check whether the target file exists on the remote instance (e.g., via `workbench exec --command "ls -la <path>"`) and inform the user if a file will be overwritten.

```bash
workbench upload ./app.jar /opt/app/app.jar --instance-id i-bp1xxxxx
workbench download /var/log/app.log ./ --instance-id i-bp1xxxxx
workbench download /var/log/app.log /tmp/local-copy.log --instance-id i-bp1xxxxx
```

Transfer goes through OSS as intermediary — transparent to the user, no OSS configuration needed. `download` second arg (local-path) is optional, defaults to current directory. SWAS instances use the same commands: product auto-detection accepts their 32-hex IDs, or pass `--product swas`. SSM-backed sessions cannot transfer files.

### 7. Session management

```bash
workbench session list
workbench session list --output json
workbench session close <session-id>
workbench session close --all
workbench session stats <session-id>                        # ACK sessions only
workbench session stats <session-id> --interval 1s --count 10
workbench session stats <session-id> --output json          # NDJSON, one object per interval
```

**Session lifecycle**: OPEN → RECONNECTING → BROKEN → CLOSED. Idle timeout: ECS sessions 30min, ACK tunnels 15min → auto CLOSED. Multiple operations on same instance share one session (transparent multiplexing).

`session list` shows ECS sessions, ACK tunnels and SWAS sessions together: the `TYPE` column is `ecs`, `ack`, or `swas`, and `TARGET` is the instance ID or the cluster ID. In JSON, `type`, `cluster_id` and `close_reason` are stable field names. `session close` works for all types; SWAS close calls SWAS-OPEN `EndInstanceSession` (best-effort) instead of Workbench `EndSessions`.

`session stats <session-id>` samples one ACK tunnel every `--interval` (default `2s`) until Ctrl-C, the session ends, or `--count` samples (default `0` = keep watching) are printed. It reads local daemon counters only and makes no cloud API call.

- Text output prints the session limits once (`limit: up 90.0KiB/s, burst 256.0KiB | down unlimited (local) | streams max 8 ...`), then one row per interval: `TIME UP/s DOWN/s THROTTLE BURST STREAMS OPENING WAITING QUEUED REJECTED`.
- `THROTTLE` is the share of the interval spent waiting on the uplink limiter; `WAITING` / `QUEUED` / `REJECTED` show stream-slot pressure. Limits are per session and shared by every `kubectl` using that cluster and profile.
- JSON output is NDJSON: each line carries `up_bytes_per_sec`, `down_bytes_per_sec`, `throttle_percent` plus the raw cumulative `stats` object. If the session is no longer open, one final object with `state` and `close_reason` is printed and the command exits 0.
- Errors: an ECS session ID → exit 2; unknown session → exit 3; daemon not running → exit 6.

### 8. ACK cluster access

`workbench ack exec` runs a **local** Kubernetes client (kubectl, Helm, k9s, …) with a
one-time kubeconfig for one ACK cluster. Traffic reaches the cluster's API Server through
the private Workbench tunnel; no public endpoint is required on the cluster.

```bash
workbench ack exec --cluster-id c8f1a2b3c4d5e -- kubectl get nodes
workbench ack exec --cluster-id c8f1a2b3c4d5e --profile prod -- kubectl get pods -A
```

Agent-facing contract:

- Everything after `--` is the child's argv. Workbench does not parse it, does not wrap it
  and does not rewrite its stdout, so `--output json` changes only Workbench's own errors.
- The child's exit code is the CLI's exit code. `127` means the local client is missing and
  **no session was created**; anything else is what the client reported.
- No `--region` is needed: on the first `ack exec` for a cluster the daemon looks up the
  cluster's region by its ID; a passed `--region` / `-r` is ignored. An unknown
  cluster ID, or one this profile cannot see, fails with exit 2 and `ClusterNotFound`
  before any cloud session is created.
- The session belongs to one profile and is reused by the next `ack exec` for the same
  profile and cluster; it is closed automatically after 15 minutes idle.
- The child inherits the entire parent environment, with only `KUBECONFIG` replaced by the
  per-session file path. All other existing parent variables, including `SecurityToken`,
  remain unchanged; Workbench does not additionally inject cloud credential variables, and
  the CLI never reads the kubeconfig body.
- If the tunnel died during the command, one line appears on stderr:
  `ACK session s-xxx disconnected (<reason>); re-run the command`. It never changes the
  exit code; re-running the command is the correct recovery.
- The kubeconfig is requested for the cluster's **private (intranet) API Server endpoint**
  (`PrivateIpAddress=true`). Its `server` is rewritten to a local `127.0.0.1` listener and
  `tls-server-name` keeps the private endpoint host, so TLS still verifies the real API Server.
  The file lives at `~/.workbench/run/ack/<session-id>/kubeconfig` (dir `0700`, file `0600`) and
  holds no credential: an `exec` helper fetches it from the daemon's memory, refreshed when less
  than 2 minutes of validity remain. The whole directory is deleted when the session closes.
- RAM only decides whether Workbench may fetch the kubeconfig and open the tunnel. What the
  client may do **inside** the cluster is decided by Kubernetes RBAC: a `kubectl` `Forbidden`
  error means the RAM identity lacks cluster RBAC authorization (grant it in the ACK console),
  not a missing RAM policy.
- Not supported: downloading large files with `kubectl cp` / `kubectl exec` (Kubernetes
  RemoteCommand may close before all output is delivered). Use a dedicated file transfer
  path or object storage instead.

### 9. Daemon management

```bash
workbench daemon start      # Manual start (usually not needed)
workbench daemon status
workbench daemon stop       # Closes all sessions
```

- **Auto-start**: Spawned on first CLI invocation.
- **Auto-exit**: 60 seconds after last session closes.
- **Singleton**: One per OS user (PID file lock).
- **IPC**: JSON-RPC over Unix socket (`~/.workbench/run/daemon.sock`).

### 10. Region inference

The CLI auto-infers region from the instance ID 3-character prefix (covers 290+ regions). If inference fails, `--region` is required. For `list ecs`, `--region` is always required; for `list ack` it is optional (omitted = all regions). `ack exec` needs no region and ignores `--region`. SWAS IDs are 32 hex characters and encode no region: `list swas` resolves like `list ecs` (flag → profile region → `cn-hangzhou`), while SWAS session commands require `--region` or a profile region.

## Exit Codes

| Code | Constant | Trigger |
| --- | --- | --- |
| **0** | `ExitSuccess` | Successful execution |
| **1** | `ExitGeneral` | Unclassified runtime error (includes instance not found, API errors, etc.) |
| **2** | `ExitArgument` | Missing, malformed, or invalid flag value |
| **3** | `ExitSessionNotFound` | Session ID invalid or expired |
| **4** | `ExitAuth` | Authentication or authorization failed |
| **5** | `ExitNetwork` | Network timeout, WebSocket exception |
| **6** | `ExitDaemonUnreach` | Local daemon not running or socket invalid |
| **7** | `ExitSessionBusy` | Session attached by another TTY |
| **124** | `ExitTimeout` | `exec`: the command exceeded `--timeout` (partial JSON result is still printed) |
| **127** | `ExitCommandNotFound` | `ack exec`: the local client to run is not in `PATH` (no session created) |
| **N** | *(exec / ack exec)* | Pass-through of the remote command's or local client's exit code |

Error JSON output (on failure with `--output json`):

```json
{
  "code": 1,
  "message": "InvalidParameter.InstanceId: the specified instance does not exist"
}
```

## RAM Permissions

Policy covering every command (ECS + ACK + SWAS):

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs-workbench:*"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeInstances",
        "ecs:DescribeCloudAssistantStatus",
        "ecs:StartTerminalSession"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "cs:GetClusters",
        "cs:DescribeClusterUserKubeconfig"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "swas-open:ListInstances",
        "swas-open:LoginInstance",
        "swas-open:EndInstanceSession"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "ram:CreateServiceLinkedRole",
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "ram:ServiceName": "workbench.ecs.aliyuncs.com"
        }
      }
    }
  ]
}
```

What each command calls (use this to drop statements you do not need):

| Command | Cloud API called | RAM action |
| --- | --- | --- |
| `list ecs` | ECS `DescribeInstances` | `ecs:DescribeInstances` |
| `list swas` | SWAS-OPEN `ListInstances` | `swas-open:ListInstances` |
| `connect` / `exec` / `upload` / `download` | Workbench `LoginECSInstance`, `EndSessions` (and related session APIs) | `ecs-workbench:*` |
| SWAS session create | SWAS-OPEN `ListInstances` (Windows pre-check), `LoginInstance` | `swas-open:ListInstances`, `swas-open:LoginInstance` |
| `forward` — hidden and **not released yet**; every invocation fails with `port-forward is not available yet` | (would call ECS `DescribeCloudAssistantStatus`, `StartTerminalSession`) | `ecs:DescribeCloudAssistantStatus`, `ecs:StartTerminalSession` |
| `list ack` | CS `DescribeClustersV1` | `cs:GetClusters` |
| `ack exec`, new session | CS `DescribeClustersV1` (region lookup), `DescribeClusterUserKubeconfig`; Workbench `LoginCSCluster` | `cs:GetClusters`, `cs:DescribeClusterUserKubeconfig`, `ecs-workbench:*` |
| `ack exec`, reused session with < 2min kubeconfig validity left | CS `DescribeClusterUserKubeconfig` | `cs:DescribeClusterUserKubeconfig` |
| ACK session close (`session close`, idle reap, `daemon stop`) | Workbench `EndSessions` | `ecs-workbench:*` |
| SWAS session close (`session close`, idle reap) | SWAS-OPEN `EndInstanceSession` | `swas-open:EndInstanceSession` |
| `session list` / `session stats` / `daemon status` | none (local daemon only) | — |

- **ACK only:** keep `ecs-workbench:*` and the `cs:` statement; the three `ecs:` actions are not needed.
- **ECS only:** drop the `cs:` and `swas-open:` statements.
- **SWAS only:** keep only `swas-open:ListInstances`, `swas-open:LoginInstance` and `swas-open:EndInstanceSession`; SWAS session creation and close do not call the ECS/ACK Workbench session APIs.
- `ram:CreateServiceLinkedRole` is only needed while the Workbench service-linked role does not yet exist in the account; the CLI itself never calls it.
- `ecs-workbench:*` stays a wildcard on purpose: `LoginECSInstance`, `LoginCSCluster` and `EndSessions` are not in the public ECS-Workbench RAM action list yet, so per-action names cannot be guaranteed.
- No OSS permission is needed: `upload` / `download` use a temporary token issued by the service.

Narrowing resources:
- ECS: `acs:ecs:<region>:<account-id>:instance/<instance-id>`
- `cs:DescribeClusterUserKubeconfig`: `acs:cs:<region>:<account-id>:cluster/<cluster-id>`
- `cs:GetClusters` is account-level (`acs:cs:*:<account-id>:cluster/*`); keep it on `*` or that pattern, because `ack exec` uses it to resolve the cluster's region.
- If you add the `cs:KubeConfigDurationMinutes` condition to `cs:DescribeClusterUserKubeconfig`, allow at least `15`: the CLI requests a 15-minute credential.

RAM does not grant Kubernetes permissions. Operations inside the cluster are authorized by
ACK RBAC; a `kubectl` `Forbidden` means the RAM identity needs cluster RBAC authorization in the ACK console.

## Troubleshooting

| Error message pattern | Exit Code | First Action |
| --- | --- | --- |
| `InvalidAccessKeyId` / authentication errors | 4 | Verify AK/SK in `~/.workbench/config.json`. Re-write it with `wb-config.sh set ...` (or `/alibabacloud-workbench:setup`), then `wb-config.sh verify`. |
| `profile not found` | 1 | Check profile name with `workbench config list`. |
| `not found in <region>` / instance not found | 1 | Verify instance ID and region. Use `workbench list --region <region>` to confirm. |
| Network timeout / WebSocket errors | 5 | Check network connectivity to `*.aliyuncs.com`. Verify security group rules. |
| Session busy / attach errors | 7 | Another terminal is attached. Close it first, or use `workbench session close <id>`. |
| `cannot start daemon` / socket errors | 6 | Run `workbench daemon status`. If stopped, any command will auto-restart it. |
| Permission denied (RAM) | 4 | Attach the RAM policy from `## RAM Permissions` to the user or role. |
| 403 / `Forbidden` on `swas-open:ListInstances`, `swas-open:LoginInstance` or `swas-open:EndInstanceSession` | 4 (foreground) / daemon log (close) | Add the `swas-open:` statement from `## RAM Permissions`. `list swas` needs `ListInstances`; creating a SWAS session needs `ListInstances` and `LoginInstance`; close is best-effort and needs `EndInstanceSession`. |
| `--region is required for SWAS instances` | 2 | SWAS **session** commands (`connect` / `exec` / `upload` / `download`) need `--region` or a profile `region`. `list swas` does not: it falls back to the profile region, then `cn-hangzhou`. |
| `runs Windows — connect and exec are not supported` | 2 | Windows instances are not supported. List the instance to confirm its OS, and use a Linux instance. |
| `SWAS does not support --auth-type certificate` | 2 | Use `--auth-type none` (passwordless, default) or `--auth-type password`. |
| `Passwordless login is unavailable` / `Passwordless login is disabled` | 2 | The instance/account requires a password. `--auth-type password --user-name root` prompts for it on a **TTY**, so an Agent cannot complete it: ask the user to run the command in their own terminal, or start Cloud Assistant / enable passwordless login on the instance. |
| `Password login for SWAS requires both --user-name and a password` | 2 | The backend rejected the password login. There is no password field in the config and no flag to pass one — the password is only read from an interactive prompt. Retry in a real terminal with `--auth-type password --user-name <user>`. |
| `authentication value required but stdin is not a terminal` | 2 | `--auth-type password` (or `certificate`) was used without a TTY. Use `--auth-type none`, or hand the command to the user's terminal. |
| `This instance has reached its active session limit` | 1 | Close another session on that instance (`workbench session list`, then `session close`), then retry. |
| SWAS `Instance not found` | 2 | SWAS IDs are 32 hex characters with no region. Check the ID and pass the matching `--region`. Use `workbench list swas --region <region>` to confirm. |
| `The instance is not running` | 1 | Start the SWAS instance in the console, then retry. |
| `exec is not supported in SSM mode` / `file upload is not supported` / `file download is not supported` | 1 | The login returned the SSM protocol, which has no command channel. Interactive `connect` still works, but an Agent cannot run commands or transfer files on that instance — report this instead of retrying. |
| `command not found: workbench` | 127 | Not installed or not on `PATH`. Run `bash "${QODER_PLUGIN_ROOT}/scripts/install-cli.sh"`, check `${QODER_PLUGIN_DATA}/bootstrap.log`, or use the absolute path from `wb-config.sh check`. |
| `insecure permissions` | 2 | Run `chmod 600 ~/.workbench/config.json`. |
| STS token expired | 4 | If using `RamRoleArn` mode, the CLI auto-refreshes. If using static STS, update the token. |
| `kubectl not found in PATH; install it before using workbench ack exec` | 127 | Install the local client and retry; Workbench does not download it. |
| `ClusterNotFound` | 2 | Check the cluster ID with `workbench list ack`, or use a profile with `cs:GetClusters` for cluster discovery. |
| `CredentialRejected` / cluster credential rejected | 4 | The kubeconfig refresh was rejected due to cloud credentials or RAM authorization and the session was closed. Update the profile credentials with `wb-config.sh set`, and check that the RAM identity still has `cs:DescribeClusterUserKubeconfig` on that cluster. |
| `ACK session s-xxx disconnected (NetworkLost); re-run the command` | Client exit code unchanged | Retry once; if it persists, check private API Server reachability and security groups. |
| `kubectl`: `Error from server (Forbidden)` | Client exit code | Not a RAM problem. Grant the RAM identity Kubernetes RBAC permissions on the cluster in the ACK console. |
| `session stats is only available for ACK sessions` | 2 | The ID is an ECS session. Pick an `ack` row from `workbench session list`. |
| `kubectl cp` download incomplete / `unexpected EOF` | Client exit code | Large-file download through `kubectl cp` / `kubectl exec` is not supported. Use a dedicated file transfer path or object storage. |
