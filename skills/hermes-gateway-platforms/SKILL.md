---
name: hermes-gateway-platforms
description: Set up and troubleshoot Hermes messaging gateway platforms.
---

# Hermes Gateway Platform Setup

## Trigger
Use when:
- Setting up a new messaging platform in Hermes
- Troubleshooting gateway platform connections
- Migrating platform configs from OpenClaw
- Gateway fails to start or connect to a platform

## Steps

### 1. Check available platforms
```bash
hermes plugins list --plain | grep platform
```

### 2. Enable the platform plugin
Plugins are opt-in. Even bundled ones must be explicitly enabled:
```bash
hermes plugins enable <name>-platform
```

### 3. Configure credentials
Add required env vars to `~/.hermes/.env`. Common variables:
- `FEISHU_APP_ID`, `FEISHU_APP_SECRET`, `FEISHU_DOMAIN`
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_USERS`
- `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`

### 4. Restart gateway
```bash
# Stop any running instances
pkill -f "hermes gateway run"

# Start fresh
hermes gateway run --replace
```

### 5. Verify connection
```bash
hermes gateway status
tail -f ~/.hermes/logs/gateway.log
```

### 6. Check channel directory
```bash
cat ~/.hermes/channel_directory.json
```

## Testing delivery

Use `hermes send` to test a platform without triggering a full agent session:
```bash
# Send to a platform's home channel
hermes send --to feishu "Test message"

# Send to a specific chat/thread
hermes send --to telegram:-1001234567890:17585 "Deploy finished"
hermes send --to slack:#ops --file /tmp/report.md
```

## Feishu / Lark specifics

### Discover chat IDs for Home Channel
Feishu does not expose chat IDs in the UI. Use the bot API to list chats:

```python
import requests, json
app_id = 'YOUR_APP_ID'
app_secret = 'YOUR_APP_SECRET'

# Get tenant_access_token
resp = requests.post(
    'https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': app_id, 'app_secret': app_secret})
token = resp.json()['tenant_access_token']

# List chats where bot is a member
resp = requests.get(
    'https://open.feishu.cn/open-apis/im/v1/chats?page_size=100',
    headers={'Authorization': f'Bearer {token}'})
for chat in resp.json()['data']['items']:
    print(f"{chat['name']}: {chat['chat_id']}")
```

Or use the bundled script:
```bash
python3 ~/.hermes/skills/devops/hermes-gateway-platforms/scripts/discover_feishu_chats.py
```

### Debugging message delivery
If inbound DMs are processed but the user receives no reply, see:
`references/feishu-delivery-debug.md` — a troubleshooting recipe for isolating adapter vs. API issues.

### Configure Home Channel
Then restart the gateway.

### Feishu env vars reference
| Variable | Required | Description |
|----------|----------|-------------|
| `FEISHU_APP_ID` | Yes | App ID from Feishu Open Platform |
| `FEISHU_APP_SECRET` | Yes | App Secret |
| `FEISHU_DOMAIN` | No | `feishu` (default) or `lark` |
| `FEISHU_CONNECTION_MODE` | No | `websocket` (default) or `webhook` |
| `FEISHU_GROUP_POLICY` | No | `open` or `mention` |
| `FEISHU_ALLOW_ALL_USERS` | No | `true` to allow any user (dev only) |
| `FEISHU_HOME_CHANNEL` | No | Chat ID for cron/notification delivery |
| `FEISHU_HOME_CHANNEL_NAME` | No | Display name for home channel |

## 盘点已配置的通知渠道 / 定向发送（敏感内容）

```bash
hermes gateway status                  # gateway 是否由 launchd 守护在跑
hermes gateway list                    # 活跃 gateway 实例
cat ~/.hermes/channel_directory.json   # 真正见到过的会话（feishu dm 条目等）
hermes send --list                     # 可发送目标
hermes send --list feishu              # 某平台的可发送目标
```

- 插件列表标 `enabled` ≠ 已配置：bundled 平台插件大多标 enabled，但没配凭据的平台发不出去。回答"配置了哪些通知渠道"以 channel_directory + `hermes send --list` 能列出的目标为准，再对照 gateway 日志有无该平台连接报错。
- **`hermes send --to <platform>` 发的是 HOME_CHANNEL，可能是群不是私聊**（如飞书 `FEISHU_HOME_CHANNEL` 指向某个群）。凭证/配对链接类内容必须显式发到用户私聊：`hermes send --to feishu:oc_<dm_chat_id>`，目标先用 `hermes send --list feishu` 确认。
- 加 `--json` 返回 `{"success":true,"message_id":"om_…"}`，把 message_id 当送达凭据。
- 附件：消息正文里写 `MEDIA:<绝对路径>` 可随文发图片/文档。

## Message formatting with `hermes send`

### Correct multiline messages
`hermes send` takes the raw message text. Passing a literal `\n` string produces literal backslash-n characters in the delivered message.

**Wrong** — produces literal `\n` in the output:
```bash
hermes send --to feishu "Line 1\nLine 2"
```

**Right** — pipe properly formatted text:
```bash
echo -e "Line 1\nLine 2" | hermes send --to feishu
hermes send --to feishu --file /tmp/message.md
```

## Troubleshooting

### "No messaging platforms enabled"
The platform plugin is not enabled. Run `hermes plugins enable <name>`.

### Duplicate gateway processes / startup race
If you see `Another gateway instance started during our startup. Exiting to avoid double-running`, ensure a clean shutdown before restarting:
```bash
pkill -f "hermes gateway run"
sleep 2
hermes gateway run --replace
```
`hermes gateway stop` may fail with "Permission denied" if the process was started by a different user or session.

### Connection errors
Check `~/.hermes/logs/gateway.error.log` and `~/.hermes/logs/errors.log`.

### Inbound messages processed but user receives no reply
Gateway logs may show the full chain:
```
inbound message: platform=feishu ...
response ready: platform=feishu ...
Sending response ... to <chat_id>
```
If the user still sees nothing, verify raw API access works to isolate adapter vs. credential issues:

```python
import requests, json
app_id = 'YOUR_APP_ID'
app_secret = 'YOUR_APP_SECRET'

# Get token
resp = requests.post(
    'https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': app_id, 'app_secret': app_secret})
token = resp.json()['tenant_access_token']

# Send directly via API
resp = requests.post(
    'https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id',
    headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
    json={
        'receive_id': 'CHAT_ID_HERE',
        'msg_type': 'text',
        'content': json.dumps({'text': 'Direct API test'})
    })
print(resp.status_code, resp.text)
```

If the direct API succeeds but the gateway does not, the issue is in the adapter's async send path (check for unhandled exceptions in `gateway.error.log`).

### OpenClaw migration leftovers
Platform configs from OpenClaw may be archived under:
`~/.hermes/migration/openclaw/<timestamp>/archive/channels-deep-config.json`

**Note:** Feishu config is NOT auto-migrated. Extract `appId`, `appSecret`, `connectionMode`, `domain`, and `groupPolicy` manually from the archived JSON and add to `.env`.

## Pitfalls

### Correct multiline messages
`hermes send` takes the raw message text. Passing a literal `\n` string produces literal backslash-n characters in the delivered message.

**Wrong** — produces literal `\n` in the output:
```bash
hermes send --to feishu "Line 1\nLine 2"
```

**Right** — pipe properly formatted text:
```bash
echo -e "Line 1\nLine 2" | hermes send --to feishu
hermes send --to feishu --file /tmp/message.md
```

## Troubleshooting

### "No messaging platforms enabled"
The platform plugin is not enabled. Run `hermes plugins enable <name>`.

### Duplicate gateway processes / startup race
If you see `Another gateway instance started during our startup. Exiting to avoid double-running`, ensure a clean shutdown before restarting:
```bash
pkill -f "hermes gateway run"
sleep 2
hermes gateway run --replace
```
`hermes gateway stop` may fail with "Permission denied" if the process was started by a different user or session.

### Connection errors
Check `~/.hermes/logs/gateway.error.log` and `~/.hermes/logs/errors.log`.

### Inbound messages processed but user receives no reply
Gateway logs may show the full chain:
```
inbound message: platform=feishu ...
response ready: platform=feishu ...
Sending response ... to <chat_id>
```
If the user still sees nothing, verify raw API access works to isolate adapter vs. credential issues:

```python
import requests, json
app_id = 'YOUR_APP_ID'
app_secret = 'YOUR_APP_SECRET'

# Get token
resp = requests.post(
    'https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': app_id, 'app_secret': app_secret})
token = resp.json()['tenant_access_token']

# Send directly via API
resp = requests.post(
    'https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id',
    headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
    json={
        'receive_id': 'CHAT_ID_HERE',
        'msg_type': 'text',
        'content': json.dumps({'text': 'Direct API test'})
    })
print(resp.status_code, resp.text)
```

If the direct API succeeds but the gateway does not, the issue is in the adapter's async send path (check for unhandled exceptions in `gateway.error.log`).

### OpenClaw migration leftovers
Platform configs from OpenClaw may be archived under:
`~/.hermes/migration/openclaw/<timestamp>/archive/channels-deep-config.json`

**Note:** Feishu config is NOT auto-migrated. Extract `appId`, `appSecret`, `connectionMode`, `domain`, and `groupPolicy` manually from the archived JSON and add to `.env`.

## Pitfalls
- Do NOT use `&` backgrounding with `terminal()` tool — use `background=true` instead.
- Deprecated `.env` entries like `MESSAGING_CWD` and `TERMINAL_CWD` should be moved to `config.yaml`.
- `hermes platform list` does not exist — use `hermes gateway list/status` instead.
- Gateway must be restarted after enabling a plugin for it to take effect.
- `hermes send` does NOT interpret escape sequences in the positional argument — always pipe formatted text or use `--file` for multiline messages.