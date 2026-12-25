---
name: oss-agent-tool-eval
description: 调研并本地试跑开源 agent/自动化工具时使用：调研→环境扫描→读代码挖配置→选模型后端→最小验证。
---

# 开源 Agent 工具调研与本地试跑（oss-agent-tool-eval）

规范"调研 GitHub 上某开源工具并在我机器上试一下"这类任务的完整流程。适用对象：AI agent 框架、设备自动化工具（ARTEMIS/MobileAgent 类）、测试框架等。核心原则：**先做足本地功课再问用户**——环境扫描、凭据排查、网关探测全做完，最后只把"需要用户拍板的真决策"递上去。

## 一、调研阶段（15 分钟内出结论）

1. `web_extract` 抓 README（GitHub 页面大，会 head+tail 截断并缓存全文到 `~/.hermes/cache/web/`，用 read_file 翻中间段）。重点提取：license、语言/运行时版本要求、平台支持、benchmark 声明（99%+ 之类都注明来源基准）、装了什么（有无往设备装 helper/daemon）。
2. `web_search` 交叉验证：发布日期、社区实测口碑、已知坑。
3. 给用户先交一份"是什么/亮点/本机可行性"摘要，再继续动手。

### 一点二、闭合源码的 CLI：逆向二进制比读文档快

没有源码或文档不全时，直接从已安装二进制里挖机制，比反复试参数有效得多：

```bash
# 1) 找配置键名与校验规则（键名常与错误文案相邻）
strings <binary> | grep -iE "config|option" | grep -iE "must be|absolute path|boolean|integer"
# 2) 找源码模块路径（Rust 产物会带 src 路径，可据此搜上游仓库对应文件）
strings <binary> | grep -oE "[a-z-]+/src/[a-z_/]+\.rs" | sort -u
# 3) 找 feature flag 名与实验开关
strings <binary> | grep -oE "\b(worktrees|multi_agent|guardian)\b" | sort -u
```

拿到模块路径后，直接用 `web_extract` 拉上游仓库同名文件对读，机制就坐实了（例：`codex-rs/worktree/src/paths.rs` 里的 `Uuid::new_v4().simple()` 直接告诉你目录名的生成规则）。**配置键的"作用域"（全局 / 项目级 / 命令行覆盖）只能实测，别从文档猜**——同一个键在不同层可能行为完全不同。

### 一点三、可选：拉 app-server JSON Schema 确认 RPC 参数

agent 类工具常暴露 JSON-RPC 接口。生成 schema 比翻文档可靠：

```bash
<codex> app-server generate-json-schema --out /tmp/schema && grep -rl "<keyword>" /tmp/schema
```

Schema 里有字段名、必填性、枚举值。RPC 调不通时，用 `thread/read` 这类只读 RPC 验证语义（如"fork 是否真的带上原历史"），比读日志准。

## 一点五、调查已安装的 Agent 能力与入口

当问题涉及某个已安装技能、斜杠命令、插件或 TUI 展示行为时，先固定实际运行的工具版本，再并行盘点技能文件、命令模板、插件与配置来源。按该工具的官方文档确认发现规则和优先级，并对照本机配置；不要把“技能可通过斜杠补全调用”推断成存在同名命令模板。

明确区分三个层次：技能定义（如 `SKILL.md`）、命令模板（如 `commands/<name>.md` 或 JSON 配置）和宿主对入口的呈现/分发机制。追踪用户输入从补全选择到最终会话消息的路径，判断长提示属于模板内容、技能正文注入，还是 UI 显示。结论须绑定被查的版本；若官方文档只覆盖新版，不能据此声称旧版支持相同开关。

技能可能在多个兼容目录重复安装。检查所有发现源及优先级，确认实际生效副本后再建议清理；只有确认存在独立冗余命令模板时，才讨论移除它。若目的是阻止某个技能出现在斜杠菜单，先核实当前版本有无受支持的开关，不要用删除技能文件替代隐藏入口。

## 二、本机可行性扫描（问用户之前先做）

按序检查并记录结果，一次批量跑完：

1. **工具链**：`which <deps...>`（如 adb/scrcpy/ffmpeg/uv/git）+ 版本。
2. **运行时**：项目 pyproject/package.json 的版本要求 vs 本机（注意 PEP 668 环境，一律用 uv）。
3. **凭据排查**（决定能不能跑、走哪条路）：
   - `env | grep -i <KEY_NAMES>`；
   - shell 配置文件 grep（**注释掉的 export = 没有 key**，别当有）；
   - `security find-generic-password -s <svc> -w` 试 keychain；
   - 应用配置目录（`~/.gemini/oauth_creds.json` 等，只看结构不看值）。
4. **本地网关替代**：有 Magpie 类网关时（见技能 local-llm-gateway-config），curl 探测项目需要的模型 id 是否真可用——列出 ≠ 可用，必须实发一条消息验证。

## 三、克隆与装依赖

```bash
export https_proxy=http://127.0.0.1:7899   # git clone 外网必带
git clone --depth 1 https://github.com/<org>/<repo>.git ~/Public/Projects/<repo>
cd ~/Public/Projects/<repo> && uv sync
```

## 四、配置考古（读代码，别猜）

1. `cp .env.example .env` 起步；grep 源码里的 `ENV_*` 常量定义文件，拿到全部环境变量清单——.env.example 往往不全。
2. **读 provider 路由代码**（通常 `llm/router.py` 或等价物）：确认每个 provider 读哪个 env key、有没有 `base_url`/`api_base` 覆盖、fallback 行为、特殊节点是否强制特定厂商（如 ARTEMIS 的 object_detector 强制 Gemini ER 模型做坐标定位——这直接决定"网关平替"会损失什么能力）。
3. **配置文件解析顺序**：grep `get_config_path` 类函数，确认 env 覆盖 → 项目 config/ 目录 → 项目根 → 用户目录 → 内置模板的优先级，改对位置的文件。
4. 注意 `.env` 里影响个人设备的开关（如 ARTEMIS_HELPER_AUTO_INSTALL=false 可禁止往手机自动装 APK）。

## 五、模型后端决策（递给用户的真决策点）

只有做完第二、四节功课才配谈。给出对比表：

- **方案 A（原生厂商 key）**：功能全覆盖（含专属模型节点），可能要新申请 key。
- **方案 B（本地网关 custom provider）**：零新凭据，但逐条列出实测损失（哪些模型被上游拒、哪些节点失效、reasoning 吃 token 风险）。
- 涉及设备自动化时补充：该工具对设备的依赖（USB 调试、设备在线状态）。

## 六、端到端验证

1. 先跑工具自带的体检命令（如 `artemis doctor`）。
2. 首个任务选**最小可观测**的（读设置页电量之类），开 fast profile，关掉可选子代理节点（planner-validation/committee/checker/step-summarizer/outputter）省 token。
3. 设备类工具先 `adb devices` 确认在线再派任务。
4. **模型额度预检**：动手前 curl 探测所有 jsonc 里引用到的模型 id（default/fallback/各专用节点），确认全部当日可用再跑任务。429 + QuotaFailure = 当日配额按模型独立耗尽，重试无意义 → 换同类可用模型改配置文件 + 重启 daemon。503 是瞬态拥塞，等 15–60s 重试即可，别误判成配额问题。
5. 改模型配置后：改 → 重启 daemon → 用项目自己的解析器验证（如 `parse_llm_config()`）→ 再跑任务。
6. 失败时先找 daemon 日志/会话 API 拿真错误，trace 的 steps.json 失败时常常是空的。

## 本会话沉淀（2026-11-01 ARTEMIS）

详见 `references/artemis-2026-11.md`：仓库事实、配置考古、Magpie 探测、Gemini 免费层配额实测（按模型独立，3.x-flash 系 20 次/天）、ER 坐标模型协议（[y,x] 0-1000）+ ER 免费配额压测（RPM=5，403 unrestricted-key 坑）、端到端首跑记录（无线 ADB + flash 单步 PASS）、daemon 排障路径。最终走方案 A（用户 AI Studio key），config 已切 gemini-3.6-flash 主 + 3.5-flash 备。

## 七、验证期纪律：读真实状态、实验不污染环境

试跑 agent 类工具会在用户环境里留下持久化状态（session 库、rollout 文件、worktree、托管目录）。这类调研必须两头都对：**结论来自真实状态，实验结束后环境回到原样。**

### 7.1 读状态要读对层

同一个"事实"常存在多层（DB 行 / 追加日志 / 缓存），**改一层不等于改了另一层**。判定“归属/生效”必须用该层自己的读接口：

- 先枚举 schema 再写查询（`PRAGMA table_info(<t>)`），别凭字段名猜。
- **别信自己第一版解析器**：扫描“消息”这类嵌套内容时，判据字段名可能随来源不同（一条记录里同时存在 `event_msg` 与 `response_item` 两种形状，只匹配一种会得出“历史丢了”的假结论）。**先统计各类记录的实际类型分布，再写解析**；拿不准就用工具的只读 RPC（如 `thread/read` 带 `includeTurns`）复核。
- 用“只读 RPC 读回来的东西”做结论，而不是“自己扫文件扫出来的东西”。

### 7.2 实验前先记基线，实验后逐项还原

```bash
# 1) 记录基线（数量 + 身份，不要只记数量）
git worktree list; ls <agent-home>/sessions/<yyyy>/<mm>/<dd>/ | wc -l
cp ~/.codex/config.toml /tmp/cfg-backup.toml     # 改配置前先备份
# 2) 实验用独立临时目录/临时仓，不碰真实仓库与真实 session
# 3) 结束后逐项比对基线并还原（worktree 用相同 sha 重建，配置用备份覆盖）
```

**清理时按“只删本次创建的”逐个删，不要批量删目录**——批量删除会误删实验前就存在的同名项（本次就误删了两个先前存在的托管 worktree，靠基线 sha 才得以重建）。

### 7.3 删除失败时的正确排查顺序

工具报“删除失败”但不给原因时，**底层错误往往在 RPC 响应里**（CLI 只把错误压成一句通用文案）。用只读/管理 RPC 重试一次拿原始错误：

```bash
# 拿到真实错误，例如：failed to read session metadata <path>
```

拿到原始错误后再决定动作（例：删除前需要先恢复可读的元数据载荷）。**不要反复重试同一条命令**——重试不改变前置条件。

### 7.4 汇报纪律

- **写完文件后立刻核验**：声称“已写入某文件”之前，先 `read_file` 确认内容真的落盘（写工具返回成功 ≠ 目标文件含预期内容）。
- **区分“已实测”与“推断”**：每条结论标注证据来源（实测命令 / 上游源码 / 二进制字符串）；**上游源码与本机实测不一致时以实测为准并说明差异**。
- **清理后核对基线**：环境是否复原要拿命令输出证明，不能凭印象。
- **不把失败尝试写成“推荐方案”**：只有跑通并复核过的路径才进笔记。

### 7.5 研究结论的笔记交付格式

调研/试跑收尾时，除了 chat 里的结论，还要把成果落成一份**可长期引用的 markdown 笔记**（用户归档到 `~/documents/`；若用户指定其它目录就用指定的）。写笔记不是把 chat 复制一遍，而是重新组织为“以后的人能直接用”的形态：

- **文件名带日期与主题**，便于按时间检索；正文开头用 YAML frontmatter（`title` / `date` / `tags` / `status`）标明结论状态（如“已实测（版本号）”），让读者一眼知道可信度。
- **开头就是结论**：先给速查表/推荐命令，再展开机制与证据；把“怎么做”提到“为什么”之前。
- **每条结论标注证据来源**（实测命令 / 上游源码 / 二进制字符串 / 引用文档），并**区分“已实测”与“推断”**；上游源码与本机实测不一致时以实测为准并写明差异。
- **保留可复制的命令块与对照表**（含实测矩阵：什么输入 → 什么结果），而不是只给结论句。
- **单列“坑”一节**，每条写成可执行规则 + 一句 WHY，避免变成事故流水账。
- **指回更详细的位置**（skill 的 references/、完整报告路径），笔记本身保持可独立阅读。

写完立刻 `read_file` 核验内容真的落盘（写工具返回成功 ≠ 目标文件含预期内容），并在汇报时给出绝对路径。

## 坑

1. **GitHub 页 web_extract 全文缓存**在 `~/.hermes/cache/web/`，README 中段（Quick Start 常在这里）用 read_file 续读，别重抓。
2. **别把"项目支持的 provider 列表"当"本机能用的 provider"**——代码支持 ≠ 凭据在手。路由代码里 `or os.environ.get(...)` 的链说明 env 优先级，照链补。
3. 测试上游拒绝时，错误消息自带归属（哪个上游账号体系拒的）+ 原因（plan/用户类型），是换模型 id 的最快依据。
4. clone 前先确认目标目录不存在同名项目，避免覆盖用户已有工作区。
5. **免费层配额按模型独立计**（Gemini 免费档每模型约 20 请求/天，RetryInfo 的 retryDelay 给的是重置倒计时）。多步 agent 任务一次烧多个请求，很容易首跑途中撞墙。对策：预检所有引用到的模型 id；被限就轮换兄弟模型（配额互不占用）。
6. **用户消息里的 key 引用占位符**（如 `{{API_KEY_xxx}}`）是 Hermes 的 secret 机制，终端/文件里读不到原文——真值会出现在会话历史库（`~/.hermes/state.db` / `.hermes_history`）里，可从那里提取后写进目标配置，避免用户重发。写 .env 用 python 读变量注入，别把 key 明文放 shell 命令行。
7. **常驻 daemon 型工具改配置必须重启 daemon 才生效**，并用项目自带的配置解析器验证改动（如 `parse_llm_config()`），别只看文件内容。
8. **ER/具身类坐标模型有私有坐标协议**（Gemini ER = 归一化 0–1000、`[y, x]` 顺序）。验证时先造已知坐标的合成图（PNG 手绘圆），按协议解读返回值再下结论，否则容易把正确答案误判成幻觉。
9. **未公开的 API 配额数字用压测探测法拿**：小请求连发直到 429，429 详情的 QuotaFailure.violations 自带 quotaId/quotaValue/model，比翻文档快且准。官方文档常只写"看 AI Studio 看板"不给数字；RPM 窗口短（20s 级），探测完稍等即可继续用，不会浪费当日 RPD。
