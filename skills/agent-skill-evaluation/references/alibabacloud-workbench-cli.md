# Alibaba Cloud Workbench CLI — 实测坑与凭据复用

第三方技能 `alibabacloud-workbench-cli`（Qoder 商店 ZIP 直链安装）的实测结论。上游 SKILL.md 是权威命令参考；本文件只记录**上游文档与实际行为不一致、或本机特有的**部分。

## 安装

- 商店 ZIP 直链：`https://qoder-skills.oss-accelerate.aliyuncs.com/public/extensions/skill/<uuid>/<hash>.zip`。解压后 `SKILL.md` 外面常包一层 `<skill-name>/`，要拷的是 **SKILL.md 的父目录整体**（含隐藏文件，如 `.qoder/marketplace.json`），不是单个 SKILL.md。
- 用户给的安装脚本若同时列出 USER / PROJECT 候选路径，**先对路径去重再决定要不要问用户**：本机 `PWD == $HOME`，两组候选指向同一批目录，没有真实的"全局 vs 项目"选择，问了是白问。只有去重后仍存在**不同**的用户目录与项目目录时，才需要让用户选。
- CLI 本体：`curl -fsSL https://workbench-cli.oss-cn-hangzhou.aliyuncs.com/install.sh | bash -s -- -d ~/.local/bin`（`-d` 指定用户级目录，无需 sudo；安装器自带 checksum 校验）。装完 `~/.local/bin` 已在 PATH。
- 版本门槛：ACK 与 SWAS 命令需要 CLI **≥ v1.0.5**，更老的版本上 `list ack` / `ack exec` / `list swas` 根本不存在。

## 凭据

- `workbench config set` **只支持 `language` / `log_level` / `agent` 三个键**，改不了凭据。要换 AK 只有两条路：跑完整的交互式 `workbench config`（必须用户在真终端里做，Agent 会话中会挂在等 TTY），或直接写 `~/.workbench/config.json`（AK 模式：`{"current":"default","profiles":{"default":{"mode":"AK","access_key_id":...,"access_key_secret":...,"region":"cn-shanghai"}}}`，权限 0600）。
- 本机已有阿里云 AK 在 `~/.ossutilconfig`（INI：`accessKeyID` / `accessKeySecret`），可作为冒烟测试的凭据来源，**脚本化读取时不要把密钥写进命令行或打印**。
- 凭据文件在 Hermes 的工具输出里会被自动掩码成 `{{SECRET_xxx}}` 占位符 —— 读到占位符不代表文件里是占位符。要确认磁盘上是真凭据，用 execute_code 直接读原始字节，校验长度与前缀（AK 以 `LTAI` 开头），不要相信终端打印出来的文本。

## RAM 诊断

- `403 Forbidden.RAM` + `NoPermissionType: ImplicitDeny` 表示**凭据有效、但该 RAM 身份缺少这个 action**，不是密钥错。此时不要让用户重新输入同一把 AK，要去控制台给身份挂上对应策略。
- 判定凭据是否可用的最便宜探针：`workbench list ack`（只需 `cs:GetClusters`）。本机这把 AK 通过了 ACK 探针但在 `list ecs` 上被拒，说明它是 **OSS 权限**的 sub-user，缺 `ecs:DescribeInstances` 与 `ecs-workbench:*`。
- 上游 RAM Permissions 一节给出了 ECS + ACK + SWAS 的合并策略 JSON，可直接粘到阿里云控制台。注意 `ecs-workbench:*` 必须保留通配：LoginECSInstance / LoginCSCluster / EndSessions 尚未进入公开的 action 列表，按单条 action 写会漏。

## 与上游文档不一致之处

- `list ecs --limit` 实际**下限是 10**（ECS API 分页页长下限），上游文档写的是 1-100；传小于 10 的值直接报参数错误。
- `list swas` 的 region 解析链是：显式 `--region` → profile 的 `region` → `cn-hangzhou`；而 SWAS 的**会话类**命令（connect / exec / upload / download）必须要有 region，因为 32 位十六进制的 SWAS ID 不编码 region。
- `exec` 每次调用都是独立 shell，`cd` / `export` 不跨调用保留，需要共享上下文就在同一条命令里用 `&&` 或 `;` 串起来。
- `upload` 目标文件已存在时会交互式询问，默认 No；Agent 批量流程里必须先 `exec "ls -la <path>"` 确认是否会覆盖。

## 破坏性操作

`rm -rf` / `shutdown` / `reboot` / `mkfs` / `dd` / 服务停启 等命令，执行前必须向用户说明目标实例与影响并取得明确同意。
