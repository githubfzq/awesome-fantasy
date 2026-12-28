# Paseo 配对与远程 daemon 核查（细节）

## 关键路径

- 本机 CLI（随 App 发布，不在 PATH）：`/Applications/Paseo.app/Contents/Resources/bin/paseo`
- 本机 daemon 家目录：`~/.paseo/`（`config.json`、`server-id`、`daemon.log`、`paseo.db`）
- 桌面端数据：`~/Library/Application Support/Paseo/`（`IndexedDB/paseo_app_0.indexeddb.{leveldb,blob}`、`Local Storage/leveldb/`）
- 远程（Linux）daemon 家目录：`/home/<user>/.paseo/`

## `paseo daemon pair --json` 字段

| 字段 | 含义 |
|---|---|
| `relayEnabled` | daemon 是否已开 relay（false 时可加 `--relay` 或改 daemon 配置） |
| `url` | `https://app.paseo.sh/#offer=<b64url>` — 手机/网页配对链接；offer 解码 = `{v:2,serverId,daemonPublicKeyB64,relay:{endpoint:"relay.paseo.sh:443",useTls:true}}` |
| `qr` | 终端字符画二维码（ANSI + 半块字符），编码内容 = `url` |
| `connectionUri` | `relay://relay.paseo.sh:443/<serverId>?key=<secret>` — CLI `--host` 直连串，含密钥 |

解码验证 offer：
```python
import base64, json
off = url.split('offer=')[1]
j = json.loads(base64.urlsafe_b64decode(off + '=' * (-len(off) % 4)))
# {'v': 2, 'serverId': 'srv_…', 'daemonPublicKeyB64': '…', 'relay': {'endpoint': 'relay.paseo.sh:443', 'useTls': True}}
```

## 生成 PNG 二维码（macOS 无 qrencode）

segno 纯 Python 装到 scratch 即可：
```bash
python3 -m pip install --quiet --target ~/.hermes/cache/scratch/pylib segno
PYTHONPATH=~/.hermes/cache/scratch/pylib python3 - <<'EOF'
import json, segno
d = json.load(open('/Users/fanzuquan/Desktop/paseo-a100-pairing/pair.json'))
segno.make(d['url'], error='m').save('/Users/fanzuquan/Desktop/paseo-a100-pairing/qr.png', scale=8, border=2)
EOF
```
pair 返回的 `qr` 是 61×61 模块（v11，ECC M）的 35 行×69 字符半块字符画——聊天等宽字体撑不住，别当主交付物。

## "本机是否连过远程 daemon"证据链

- `~/.paseo/server-id` → 本机 daemon 的 `srv_…`（如 `srv_fHtSosP4tKab`）
- `~/Library/Application Support/Paseo/IndexedDB/paseo_app_0.indexeddb.leveldb/*.log` 里出现远程 `srv_r4C8jYt7eIFT` 字样的记录：provider-snapshot 索引 + 各 `kind:"project"` 缓存，每条带 `writtenAt` = 最后连接时间
- `Local Storage/leveldb` 里有按 server 分片的 `paseo/provider-snapshot-index/v3`、`paseo/provider-snapshot/v2` 键
- 远程侧 `~/.paseo/daemon.log` 的 `websocket-server` 行：`"transport":"direct"` + `"peer":"loopback"` = 本机回环（SSH 隧道后的 CLI）；经 relay 的连接会是别的 transport/peer

## 相关 CLI

- `paseo daemon status --json`：`localDaemon`、`connectedDaemon`、`pid`、`serverId`、`relay`、`tailscale`、`providers`
- `paseo --host ssh://<ssh别名> <子命令>`：直接对远程 daemon 执行（`ls` / `daemon status` / …），不需本机 daemon
- `paseo host ls|add <connection>`：daemon 级 host 注册表（需 daemon 在跑；停了报 DAEMON_NOT_RUNNING）
- ssh 经 ProxyJump 连接时 stderr 常报 `channel_setup_fwd_listener_tcpip: cannot listen to port: …`（本地 LocalForward 端口被占），只是转发被跳过，不影响远端命令执行
