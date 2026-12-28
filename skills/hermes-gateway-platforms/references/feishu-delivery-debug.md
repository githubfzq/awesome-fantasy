# Feishu/Lark Message Delivery Debugging

## Symptom
User sends a DM to the bot. Gateway logs show:
```
inbound message: platform=feishu ...
response ready: platform=feishu ... response=11 chars
[Feishu] Sending response (11 chars) to <chat_id>
```
But the user receives nothing.

## Root causes (in order of likelihood)

1. **Async send task dropped** — The adapter schedules the send but the task never completes or throws an exception that isn't logged at INFO level. Check `gateway.error.log` for websockets or lark_oapi errors.

2. **Content format rejected by Feishu API** — The adapter may send `msg_type=post` (rich text) which gets rejected for some chat types or content shapes, and the fallback-to-text path may also fail silently.

3. **Wrong receive_id type** — Some Feishu API endpoints require `open_id` vs `chat_id`. The adapter uses `chat_id` for group chats and may use a different path for DMs.

## Quick verification

Test direct API delivery to isolate the problem:
```python
import requests, json

app_id = 'YOUR_APP_ID'
app_secret = 'YOUR_APP_SECRET'

# 1. Get token
resp = requests.post(
    'https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': app_id, 'app_secret': app_secret})
token = resp.json()['tenant_access_token']

# 2. List chats to find the DM chat_id
resp = requests.get(
    'https://open.feishu.cn/open-apis/im/v1/chats?page_size=100',
    headers={'Authorization': f'Bearer {token}'})
print(resp.json())

# 3. Send directly to that chat_id
chat_id = 'oc_xxxxxxxxxxxxxxxx'
resp = requests.post(
    'https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id',
    headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
    json={
        'receive_id': chat_id,
        'msg_type': 'text',
        'content': json.dumps({'text': 'Direct API test message'})
    })
print(resp.status_code, resp.text)
```

If step 3 returns HTTP 200, the bot has permission to send to that chat. The issue is in the adapter's send path.

## Log locations
| Log | What to grep for |
|-----|------------------|
| `~/.hermes/logs/gateway.log` | `inbound message`, `response ready`, `Sending response` |
| `~/.hermes/logs/gateway.error.log` | `Lark`, `websockets`, `send error` |
| `~/.hermes/logs/errors.log` | `feishu`, `adapter` |

## Adapter source
The Feishu adapter lives at:
`~/.hermes/hermes-agent/plugins/platforms/feishu/adapter.py`

Key methods:
- `send()` — builds payload and calls `_feishu_send_with_retry()`
- `_feishu_send_with_retry()` — actual API call via lark_oapi SDK
- `_finalize_send_result()` — converts SDK response to `SendResult`

If direct API works but adapter fails, inspect these methods for unhandled exceptions or incorrect payload shapes.
