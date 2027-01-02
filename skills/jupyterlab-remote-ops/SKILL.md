---
name: jupyterlab-remote-ops
description: 云端 JupyterLab 终端查看、读历史、跑命令、遍历卷时用;走 Jupyter Server API。
---

# 远程 JupyterLab 终端操作(纯 API)

用户给一个形如 `https://host/<subpath>/lab?token=<TOKEN>` 的 JupyterLab URL(如 aillmp/OpenBayes 算力平台)。不要开浏览器:Jupyter Server REST API + websocket 就能读终端历史、执行命令、遍历文件。宿主机须能直连该 host(云 VPN 内网环境允许)。

## 步骤

1. **推导 base**:lab URL 去掉 `/lab/tree/...` 部分即 API 前缀(如 `https://aillmp.cmft.com/jobs/<org>/<job>`)。API 全部挂在该前缀下,不在根路径;漏掉前缀会 404。token 作为 query 参数附在每次请求后。
2. **侦察** `GET {base}/api/terminals`、`/api/sessions`、`/api/kernelspecs`。kernelspecs 的 argv 路径会直接暴露 conda env 名称和位置,常一击命中问题。
3. **读终端历史**(REST 拿不到 buffer,必须 websocket):
   - `wss://host/<subpath>/terminals/websocket/<name>?token=...`
   - 连上后先收 `["setup", {}]`,然后服务端把整个滚动缓冲以多条 `["stdout", text]` 消息回放(replay)。循环 `asyncio.wait_for(ws.receive(), timeout=6~10)` 直到超时即收完。
   - 拼接所有 stdout,过 ANSI 正则 `\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07|\r` 清洗后落盘到 scratch 目录,再分析。历史含行编辑回声(`\b` 退格字符反复出现),按 prompt 行(如 `(env) user@host:dir# cmd`)正则提取命令,勿逐字相信回显。
4. **执行命令用临时终端,不动用户现有终端**:`POST /api/terminals`(body `{}`)→ websocket 连新终端 → sleep 2s 排空其回放 buffer → `ws.send_json(["stdin", "echo __BEGIN__\n<cmds>\necho __DONE__\n"])` → 收 stdout 直到 `__DONE__` → `DELETE /api/terminals/<name>`(204)→ 再 GET 确认只剩用户原有终端。查询类命令(`conda env list`、`nvcc --version`、`find ...`)一律走这条路,有确凿实查结果,推断才立得住。
5. **遍历挂载卷**:云容器挂载点常是符号链接(如 `/openbayes/input/input0 -> /input0`)。`find /symlink/` 必须带**尾斜杠或用真实目标路径**,否则 find 不下钻、只输出链接本身。先 `ls -la` 看链接指向。

## 数据卷备份/迁移(大目录落地本地)

需要把容器里几十 GB 的目录(如 pip/uv 缓存)带走再关容器时,用 `GET {base}/files/<相对路径>?token=...` 直链流式下载——contents root 由 `GET /api/contents/?content=1` 探出(常见 root 是 `/openbayes`,则 `/files/home/x` ↔ `/openbayes/home/x`,`/files/input/input0/x` ↔ `/input0/x`;root 外路径 404)。完整打包→分片→逐片下载→md5 校验→清理远端的流程见 `references/volume-backup.md`。

## aillmp 鉴权与 URL 前缀(已实证 2026-12-26)

- **平台 API token ≠ JupyterLab token**:平台 REST(`/api/users/...`)用 Bearer token;JupyterLab 只认任务详情里返回的 `password` 字段(GET /api/users/{org}/jobs/{id} 的顶层 `password`,即 links 里 notebook-with-password 的 token)。拿错 token 会得到 403 或登录页 HTML。
- **REST 前缀不带 /lab，且 aillmp 的 job URL 是双 `/jobs`**：正确 API base 是 `https://aillmp.cmft.com/jobs/{org}/jobs/{jobId}`（`--base https://aillmp.cmft.com --path /jobs/{org}/jobs/{jobId}`）。写成 `.../jobs/{org}/{jobId}` 会 404 或落回控制台 docs 站（实测 2026-12-29）。`/lab/api/terminals` 会被 SPA fallback 钫持返回 HTML/405。终端 WS 路由是 `{base}/terminals/websocket/{name}`（不带 `/api`），REST 是 `{base}/api/terminals`。
- **token 就是 job 详情里的 `password` 字段**（GET /api/users/{org}/jobs/{id} 顶层 `password`，11 位）：拿到后 `curl -sk "{base}/api/terminals?token=$PW"` 应回 `[]`，回 HTML 就是路径或 token 错了。
- websocket-client(system python)对该平台代理握手会抛 "Invalid WebSocket Header";用技能脚本(内部 aiohttp 3.13)正常,`/usr/bin/python3` 直接跑。

## 直接读写挂载卷里的文本文件（不经终端）

Jupyter contents API 可以直接 GET/PUT 挂载卷（如平台的数据集卷 `input/input0/...`）里的文件，比 base64 走终端快且可靠：

- 读：`GET {base}/api/contents/input/input0/<path>?token=..&content=1` → JSON 的 `content` 字段（`format=text` 时直接是正文；`format=base64` 时解 base64）。
- 写：`PUT {base}/api/contents/input/input0/<path>?token=..`，body `{"type":"file","format":"text","content":"<正文>"}` → 201/200。**写入后文件权限位不会保留**，入口脚本要重新 `chmod +x`（或写入后用终端改权限）。
- contents root 用 `GET {base}/api/contents/?content=1` 探（常见含 `input/`、`home/` 两个目录）。
- 平台数据集卷是 ceph 直挂 RW，contents API 写进去的文件**立刻反映到数据集版本 tree**，不必新建版本。

## Pitfalls

- **终端通道有约 8s 的静默（idle）超时**：`jupyterlab_terminal.py run` 靠 ws 收输出判定结束，静默超过 ~8s 的命令（pip/uv 安装、编译、`sleep`）会被当成“已结束”并删掉终端，连带杀掉它启动的子进程。长步骤一律 `setsid nohup bash x.sh > log 2>&1 < /dev/null &` 后台跑，再另开终端轮询 log 的尾行标记（脚本结尾 echo 一个 DONE 标记）。
- **后台常驻任务(服务/打包)必须 `setsid nohup ... < /dev/null &`** 启动,并在删除临时终端后用新终端复核进程存活——nohup 只挡 SIGHUP,部分平台会在 PTY 终端删除时清理其启动的子进程。
- **临时终端 PTY 被长命令(shell 循环/大 rm)占住时,后续 stdin 会排队收不到输出**;别在同一终端上反复重连等待,直接 DELETE 重建一个新终端再查(远端后台任务不受影响)。
- 大流量下载要**分片进行、每片单独一次调用并 md5 校验**:单次执行通道有固定时长上限(约 300s),整包一次拉必超时且半截文件混在成品里;远端先 `split -b 4G` + `md5sum` 清单,本地逐片比对后再删源。
- VPN/内网偶发 `ConnectionResetError` 是瞬态,ws_run 外层套 3~4 次重试(间隔 5s)即可,不要当成配置问题排查。
- 不要用 `aiohttp.ClientWSTimeout`——部分已装的 aiohttp 版本没有该属性,AttributeError 被外层 try 捕获后会伪装成"连接成功但 0 消息",极难察觉。receive 超时一律用外层 `asyncio.wait_for`。
- 自签名/内网证书:`ssl.create_default_context()` 后 `check_hostname=False; verify_mode=ssl.CERT_NONE`。连平台 VPN 域名不需要出网代理。
- websocket 消息是 JSON 数组 `[type, payload]` 而非对象;按 type 过滤 `stdout`,别把 setup/心跳当内容。
- 给临时终端发 stdin 前必须先排空连接时自动回放的历史 buffer,否则命令输出和旧内容混在一起。

## 本地辅助脚本

`scripts/jupyterlab_terminal.py`:`python jupyterlab_terminal.py --base URL --path /subpath --token TOKEN list|read <n>|run <cmd>|delete <n>`。优先用它,别重写胶水代码。
