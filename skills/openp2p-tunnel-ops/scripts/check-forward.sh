#!/bin/bash
# 快速体检 openp2p 本地转发端口。用法: check-forward.sh <port>
PORT="${1:?用法: check-forward.sh <port>}"
echo "=== 1. openp2p 进程 (daemon=PPID 1, worker=其子进程) ==="
ps -axo pid,ppid,command | grep -i 'openp2p' | grep -v grep || echo "!! 无 openp2p 进程"
WORKER_PID=$(ps -axo pid,command | grep 'openp2p -nv' | grep -v grep | awk '{print $1}' | head -1)
echo "当前 worker PID: ${WORKER_PID:-未找到}"
echo
echo "=== 2. 端口 $PORT 监听 ==="
lsof -nP -iTCP:"$PORT" -sTCP:LISTEN || echo "!! 无监听 (转发未建立)"
echo
echo "=== 3. banner 探测 ==="
BANNER=$(nc -w 3 127.0.0.1 "$PORT" </dev/null 2>&1 | head -c 100)
if [ -n "$BANNER" ]; then
  echo "OK: $BANNER"
else
  echo "!! 无 banner (隧道卡死或远端 sshd 无响应)"
fi
echo
echo "=== 4. 该端口最近的 LISTEN/错误记录 ==="
grep -E "tcp:$PORT |:$PORT " /usr/local/openp2p/log/openp2p.log 2>/dev/null | tail -5
echo
echo "=== 5. 当前 worker 最近的 peer offline 告警 ==="
[ -n "$WORKER_PID" ] && grep " $WORKER_PID " /usr/local/openp2p/log/openp2p.log 2>/dev/null | grep -i "offline" | tail -5
echo
echo "=== 6. config.json 中该端口的映射 ==="
python3 - "$PORT" <<'EOF' 2>/dev/null
import json, sys
port = int(sys.argv[1])
for a in json.load(open('/usr/local/openp2p/config.json')).get('Apps', []):
    if a.get('SrcPort') == port:
        print(f"{a.get('AppName')} -> 节点 {a.get('PeerNode')} : {a.get('DstHost')}:{a.get('DstPort')} ({a.get('Protocol')})")
EOF
