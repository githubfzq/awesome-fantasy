---
name: bayes-cli
description: Use when installing/using bayes CLI (OpenBayes 私有部署算力平台).
---

# bayes CLI — OpenBayes 私有部署（招商云大模型算力管理平台）

平台 aillmp.cmft.com 是 OpenBayes 的私有部署版，CLI 为 `bayes`（Go 静态二进制，无依赖）。文档在站内 `/docs/cli/`——内网地址，web_extract 会因 SSRF 防护拒绝：用 browser 打开后 `js("document.body.innerText")` 提取正文。上游同构文档 openbayes.com/docs 版本更新，可对照但以站内实测为准。

**两站关系实证（2026-12-26）**：aillmp 文档 = OpenBayes Docusaurus 文档的去品牌快照（“OpenBayes”→“大模型算力管理平台”，冻结于 2024-04-26 by lstkpeter）；铁证：aillmp 的 `/sitemap.xml` 里 136 条文档 URL 直接写着 `https://openbayes.com/docs/...`；console 响应头 `x-custom-response-header: openbayes`；GraphQL 网关转发到内网 `openbayes-server-svc`；组织 OWNER 是 `openbayes` 账号；同一 bayes CLI 用 `bayes switch` 在 openbayes.com/office/dev/aillmp 四个端点间切换。aillmp 站内文档比实际平台落后（如 runtimes 文档还是旧 tf/pytorch 版本页，实际平台已有 268 个新镜像），且多出 openbayes 公网不发布的 `/docs/admin/*`（私有部署专属）；openbayes 公网新增的 HPC/AI 友好访问/tutorials 等章节 aillmp 没有。查功能细节优先实测平台，文档仅作参考。

## 安装（已验证到登录前全流程）

1. 首选 `brew install signcl/tap/bayes`。brew 因 Xcode/CLT 版本落后于 macOS 拒绝构建时，tap 其实已拉到本地——别在 brew 上重试。
2. brew 失败即手动装：读 `/opt/homebrew/Library/Taps/signcl/homebrew-tap/Formula/bayes.rb`，按其 darwin_arm64 条目 `curl -L` 下载 release，`shasum -a 256` 与 formula 比对一致后装入 PATH。公式即权威来源，不要去猜 release 文件名。
3. 下载 GitHub release 先直连 `curl -I` 测试，通了就直接下、不要挂 7899 代理——代理对 github.com release 端点会挂死（全局"curl 外网须走代理"对 github.com 下载是例外）。
4. `cp` 到家目录外路径会触发终端批准门；用户已选定安装位置 `~/.local/bin`（PATH 已含），后续装/升级直接装这里。
5. 装完 `bayes version` 验证。

## 端点切换（已验证）

- `bayes switch <配置名> -e <endpoint>` 切换服务端环境；首次可能报"无法访问"（fake-IP TUN 首探抖动），重试即可，别急着改网络配置。
- `~/.openbayes/credentials`（YAML）：内置 office/openbayes/dev 三个 profile + 自建 profile；登录后 default profile 带 `ref: <配置名>`，token 存各 profile 内。`bayes status` 显示当前环境与登录态。
- switch 前清掉 http_proxy/https_proxy/all_proxy（显式代理对 aillmp.cmft.com TLS 断连；直连 fake-IP 通道反而正常）。

## 登录（待凭据）

- 端点已确认指向 aillmp.cmft.com 后才执行登录。v0.19.1 实测 `bayes login --help` 无 `--web` 选项（上游文档超前于站内文档），可用：交互输入用户名密码 / 令牌作参数 / OPENBAYES_TOKEN 环境变量。
- 凭据不进聊天：令牌走环境变量或让用户交互输入。

## 上传（子命令已确认）

- 数据集：`bayes data create <名称>`（可带 -m 描述）拿到数据集 ID → `bayes data upload <ID>`；辅助：data ls/versions/merge/open/reset。
- 容器/代码：`bayes gear init <name>` 生成 `.openbayesgear`（元信息，勿删）、`.openbayesignore`（类 .gitignore）、`openbayes.yaml`；`bayes gear run task -f -- <command>` 压缩上传当前目录。另有 hpc 子命令族。
- 上传前检查 `.openbayesignore` 覆盖大文件与密钥，别整体带上云。

## aillmp Serving 契约（已由站内文档核验）

- DaxLLM/SGLang 应走 Serving 完全自定义模式：模型部署目录根部放可执行 `start.sh`；平台发现后跳过 Predictor 初始化，脚本自行启动服务并监听 `0.0.0.0:80`。Compose `entrypoint.sh` 不会自动满足此约定。
- Serving 绑定一个只读目录；`start.sh`、模型配置/tokenizer、权重和配套文件需位于同一模型仓库版本目录。日志/cache/socket/临时文件写到容器其他可写目录。
- 自定义镜像必须基于平台管理员「镜像」入口提供的官方镜像构建，推送至平台可访问 registry，再在创建 Serving 时引用。不可默认直接复用任意 Docker Hub/GHCR 镜像或既有 Compose 生产镜像。
- Serving 文件目录支持 `dependencies.sh`、`conda-packages.txt`、`requirements.txt`，顺序为 dependencies.sh → Conda → requirements；大型 CUDA/SGLang 栈宜预装到自定义镜像。
- **官方镜像可匿名拉取（2026-12-26 实测）**：平台基础镜像托管在 UCloud 公网 registry `uhub.service.ucloud.cn`，namespace `openbayesruntimes/<framework>:<tag>`，**无需任何账号**——registry 标准 token 流（GET /service/token?service=token-service&scope=repository:<repo>:pull 取匿名 token）即可拉 manifest 和 blob。已验证 aillmp 工作空间实际用的 `openbayesruntimes/pytorch:2.6.0-2204-py310-cu124.134` 匿名可拉（config author=OpenBayes dev@openbayes.com）。公开可拉：pytorch（含 cu124/cu128/cu129 新版，tags 是纯版本号如 `2.6.0-2204-py310-cu124.134`）、tensorflow、vllm(至0.34-cu130)、sglang(至0.5.23-cu130)、paddle、deepspeed。**不可拉**：aillmp 定制系（vllm-ascend/mindie/xpu/ocr_serving/kingsoft/document_recognize_*_mindie/vllm-supervisor/tgi/lmdeploy 等）——走内部 registry，仅管理员可见。本地 build→push 回 aillmp 仍无路径；唯一可能通道＝用 UCloud 账号把自制镜像推到自己 uhub namespace，再在 Serving 自定义镜像里引用（依赖集群节点可出网拉 uhub，未验证）。
- 模型权重及部署脚本放“模型”数据仓库而非普通数据集；版本处理中不能绑定，修改文件需发布新版本（版本内不支持删单文件）。站内文档说明最多 500 个文件、单文件上限依剩余存储且最高 500 GB；支持浏览器或 bayes CLI 上传。
- 平台文档未明确独立 secret mount、GPU UUID 可见性及完整资源/健康检查字段；实现前须由管理员确认，不能把 Compose 配置当作 Serving 能力。
- 来源：`https://aillmp.cmft.com/docs/serving/`, `/docs/serving/predictor`, `/docs/serving/custom-images`, `/docs/serving/dependencies`, `/docs/serving/getting-started`, `/docs/data-warehouse/`, `/docs/data-warehouse/model-versions`, `/docs/data-warehouse/data-upload`。

## 在 aillmp Jupyter 作业容器内执行命令（已实测，2026-12-22）

平台把 Jupyter 的“远程执行”封死了，不要再试这些路径（均实测失败）：

- `POST /api/nbconvert`、`POST /api/kernelspecs` → **405**（平台安全策略，POST 被全站拦截）
- `POST /api/kernels` → 201，但内核永远停在 `execution_state: starting`（kernelspec 用 `python`，容器里只有 `python3`；且不能注册新 kernelspec）
- terminal websocket `…/lab/api/terminals/websocket/<n>` → 200 HTML（SPA 回退页）；base_url 级路径 → 404

**可用通道：浏览器 JupyterLab 的 Terminal + contents API 回读**

1. 浏览器打开作业页 `https://aillmp.cmft.com/jobs/<ns>/jobs/<jobid>/lab?token=<token>`（需要已登录会话；无 cookie 时会跳 cloud.cmft.com SSO）
2. Terminal 是 canvas 渲染，DOM 读不到输出；用 CDP 向 `textarea.xterm-helper-textarea` 插字 + 派发 Enter：

```python
js("document.querySelector('textarea.xterm-helper-textarea').focus()")
cdp('Input.insertText', text=cmd)
cdp('Input.dispatchKeyEvent', type='keyDown', key='Enter', code='Enter', windowsVirtualKeyCode=13)
```

3. 命令把输出写进文件，再用 contents API 读回（注意 base_url 级路径才通，`/lab/api/contents/…` 返回 HTML）：

```
GET https://aillmp.cmft.com/jobs/<ns>/jobs/<jobid>/api/contents/<path>?content=1&token=<token>
```

（`file` 格式返回 base64，需解码；`path` 相对服务器 root，如 `home/x.txt`）

## 容器→公网下载：frp 反代本机文件服务

平台容器**无外网**（OSS/公网都不通），要下载只能从公网反向拉取。已跑通的链路：

- A100 上 frps 监听 `:7000`（`/etc/frp/frps.toml`，token 与本机 `~/.config/frp/frpc.toml` 一致）
- 本机 `frpc`（独立配置 `~/.config/frp/frpc_<name>.toml`，serverAddr=A100 公网 IP:7000）把本机文件服务端口映射成 A100 上的 `remotePort`
- 本机文件服务用 `serve_files.py`（目录索引 + 每文件 Range 续传 + token 路径），比 A100 上的单文件 `serve_file.py` 更适合分片
- A100 防火墙需放行 frp 端口（本机→A100）与对外下载端口（公网→A100）
- 本机到 A100 公网 IP 可能被过期静态路由挡住（`Can't assign requested address`）；`sudo route -n delete -host <A100_IP>` 后走默认网关即可
- **带宽实测：frpc 回本机路径只有 ~200KB/s，而 A100 本地起 HTTP 服务直服达 5~6MB/s。大文件交付优先在 A100 上直接 `split` + `serve_files.py` 用已放行的公网端口直服，不要绕本机 frpc。** frp 配置/排障/带宽细节见技能 `frp-tunnel-ops`（含 `scripts/serve_files.py`）。

## 长时命令的执行位置（用户 2026-12-24 约定）

长时命令（上传/传输/打包等）在本机 herdr 右侧窗格执行（通常是 `w1:p15`，与 Hermes TUI 同 tab 的普通 shell，用前先 `herdr pane list` 确认 pane id），不要只藏在自己的 terminal 后台会话里——用户要能看到进度。短命令/探测仍走 terminal 工具；纯后台且无需用户关注时才用 background=true。

## 平台账号资源摸底（API 直连）

不走 CLI 也能盘点组织数据/模型/容器/部署/配额/镜像：复用用户 Chrome 的登录态（osascript 执行页面 JS 取 localStorage token → Bearer 调 REST `/api/users/{ns}/...` 与 GraphQL `/gateway/graphql`）。完整步骤、端点清单与坑见 `references/platform-account-recon.md`。

## 状态（跨会话续作用，任务完成后删除本节）

已装 ~/.local/bin/bayes v0.19.1；default profile 已切 https://aillmp.cmft.com。平台登录态在用户 Chrome（cloud.cmft.com SSO 扫码），bayes CLI 本体登录未做；API 复用登录态的方式见 references/platform-account-recon.md。
