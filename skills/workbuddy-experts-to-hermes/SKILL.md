---
name: workbuddy-experts-to-hermes
description: Migrate WorkBuddy experts and teams to Hermes profiles.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [migration, workbuddy, delegation, profiles, multi-agent]
    category: autonomous-ai-agents
---

# WorkBuddy 专家/专家团 → Hermes 迁移

## When to Use

- 需要把 WorkBuddy / CodeBuddy 的自定义专家（专家）或专家团（专家团）搬到 Hermes Agent。
- 需要在 Hermes 里搭建"主理人 + 成员"的多 Agent 团队，用 `delegate_task` 按成员 profile 调度。
- 遇到 `Delegation backend 'profile_routes' is not installed` 或 `the delegation backend is 'default', which does not take 'profile'` 这类报错。

## WorkBuddy 机制（实测）

专家 = 可安装的角色包（CodeBuddy plugin 格式），不是模型：

```
plugins/marketplaces/<marketplace>/
├── .codebuddy-plugin/marketplace.json   # 注册表 plugins[]
└── plugins/<expert>/
    ├── .codebuddy-plugin/plugin.json     # expertType: agent|team
    ├── agents/<agent-id>.md              # 人格正文
    ├── skills/<skill>/SKILL.md
    └── avatars/*.png
```

`plugin.json` 关键字段：`expertType`(`agent`/`team`)、`agentName`(调度 ID = md 文件名)、
`teamInfo.{leadAgent,memberAgents}`、`members[]`、`displayName`/`profession`/`displayDescription`、
`defaultInitPrompt`/`quickPrompts`。

专家团运行时原语（Hermes **没有**）：`TeamCreate` / `Agent spawn(agent_id)` / `SendMessage` / 主理人汇编。
铁律：主理人不代写成员产出、成员禁互连（星型）、禁跳阶段。

## Hermes 对应物

| WorkBuddy | Hermes |
|---|---|
| 专家人格包 | Profile(=Bot)：`SOUL.md` + 自带 skills + 独立 model/凭据/记忆 |
| 专家中心/召唤 | Bot Mode（Desktop）；CLI 用 `hermes -p <name> chat` |
| `Agent spawn(agent_id)` | `delegate_task(..., profile="<profile 名>")`（需 `advanced-delegation` 插件的 `profile_routes`） |
| `TeamCreate` | 无 → 主理人自己就是编排者（父代理） |
| `SendMessage` | `delegate_task` 结果自动回父代理；纠偏用 `delegate_task(action="steer")` |
| 团队工作区/inbox | Kanban（`~/.hermes/kanban.db`） |

**结构性优势**：Hermes 子代理只向父代理返回，成员间天然不能直连 —— WorkBuddy 靠提示词强制的星型拓扑在 Hermes 里是结构保证。

## 迁移映射

```
agents/*.md        → <profile>/SOUL.md（+ 追加《Hermes 运行时约定》映射表）
skills/<s>/        → <profile>/skills/<s>/
displayName/profession → profile.yaml: display_name / ui_meta.hermes-bots.title
displayDescription → profile.yaml: description（也供 Kanban 路由）
teamInfo           → delegation.backends.profile_routes.profiles（lead 作 default）
```

## 迁移后的两种运行形态

迁过去的专家**不是子 agent，是独立的 profile**；但同一份人格在两种形态下都能跑：

- **profile 形态（专家本人）**：`hermes -p <expert> chat` —— 自己的 home、自己的
  `memories/MEMORY.md`、自己的 `state.db` 会话库、独立 gateway、Desktop Bot Mode
  里是一张带头像的卡片，可被直接 @。
- **子代理形态（被叫来干活的那一次）**：主理人 `delegate_task(profile="<member>")`。
  此时该专家是委派里的子代理实例，带着自己的 SOUL.md 与 skills，但**不预加载
  MEMORY.md**（`skip_memory=True`），且 `memory`/`clarify`/`cronjob_manage`/
  `send_message` 工具被剥离。

两者可叠加：专家既能被人直接召唤，也能作为专家团成员被编排。取舍：

| 专家类型 | 建议形态 | 理由 |
|---|---|---|
| 需要跨会话记住东西（上次周会、草稿留存） | profile | 子代理不写共享记忆 |
| 纯执行、无需留痕（取数、出片） | 子代理即可 | 不必为每次调用建 profile |
| 专家团成员 | 子代理 | 铁律写进 SOUL.md 后，子代理形态同样生效 |

## 专家团路由表要包含全部专家

`delegation.backends.profile_routes.profiles` 的每一项都要写上（包括主理人自己），
描述要写清"这个成员是谁、干什么"，因为**只有名字和一句描述会进 tool schema**，
模型靠它选人。路由表要写进**每一个**专家 profile 自己的 `config.yaml`（profile 是
独立 home），且每个 profile 都要装一份 `advanced-delegation` 插件。

## 专家团运行时靠 advanced-delegation 插件

`profile_routes` 不是 Hermes 核心自带的，它是官方插件 `advanced-delegation`
（`NousResearch/hermes-official-plugins` 仓库的 `advanced-delegation/` 子目录，
catalog 里 `tier: official`）提供的 **delegation backend**：

| 模式 | `delegation.backend` | 子任务能选什么 |
|---|---|---|
| 默认（核心自带） | `default` | 只能选 `delegation.model` / `delegation.provider` |
| 模型路线 | `model_map` | 每个子任务挑一条命名模型路线 |
| **profile 路线** | `profile_routes` | 每个子任务挑一个 Hermes profile，跑成那个 profile（用自己的 config/model/凭据/skills/SOUL.md） |

`profile_routes` 给 `delegate_task` 的每个 task 加一个 `profile` 枚举参数，
枚举值就是你列的 profile 名单 —— **只有名字和一句描述进 tool schema**，模型看不到
provider/model/key，也不能自造路线；路线不存在就显式报错，不静默降级。

安装（GitHub 直连常超时，见坑 6）：

```bash
hermes plugins install advanced-delegation --enable
```

每个专家 profile 都要单独装一份（坑 5）。

## 迁过去后怎么召唤专家

```bash
hermes -p work-chronicler chat              # 专家本人（独立 home/记忆/会话）
hermes -p work-assistant-team-lead chat      # 专家团（主理人自己编排成员）
work-chronicler chat                        # wrapper 别名，等价
```

每个表面的完整寻址方式（CLI / TUI / Web Dashboard / Desktop Bot Mode / API server）、
**profile 间 skills 不共享、需靠 `skills.external_dirs` 共享** 的规则，以及路由生效的
验证方法，都在 `hermes-agent` 技能的 `profile-vs-subagent` 参考里 —— 先加载它再回答
"怎么跟某个 profile 对话" 类问题。

## 验证方法

- **看子代理实际跑在哪**：`<profile>/cache/delegation/live/<delegation_id>/task-N.log`
  （追加写，子代理跑的时候实时追加）。
- **看会话血缘**：查**父 profile** 的 `state.db` —
  `select id,parent_session_id,source,title from sessions order by rowid desc`，
  子代理行的 `source='subagent'` 且 `parent_session_id` 指向父会话。
  子代理记录落在父库而不是自己库，这是 core 有意为之（保血缘 + session_search）。
- **看人格是否真的带上了**：让子代理自述职责边界，看它说的是不是该专家的
  人设与红线，而不是通用助手话术。

## 必踩的坑

1. **profile 是独立 home**：model 配置、凭据、插件、delegation 配置、**skills** 都不共享 → 逐 profile 复制 `config.yaml`/`.env`/插件。专家自己的 skills 拷进 `<profile>/skills/`；若多个专家要共用同一批技能（如 obsidian、pdf），用 `skills.external_dirs` 指向共享目录，而不是每个 profile 复制一份（复制份数会随专家数膨胀，且改一处要改 N 处）。共享目录不是写保护边界，`skill_manage` 会直接写进去。
2. **不要 `shutil.copytree` 手搓 profile 目录**：Hermes 靠 `profile.yaml`/`state.db` 等身份文件识别 profile；手搓目录被当成"有残留的空壳"而拒绝。必须 `hermes profile create <name> --no-skills`。
3. **`--clone` 很慢**（克隆 75 个内置技能，~2min/profile）。专家只需自己的技能 → `--no-skills` + 手动复制主 profile 的 `config.yaml`/`.env`。
4. **会话固定 backend**：`delegation.backend` 写进缓存的 tool schema。改完配置必须开新会话，否则报 `the delegation backend is 'default', which does not take 'profile'`。
5. **插件要逐 profile 装**：主 profile 装了 ≠ 专家 profile 有，否则报 `Delegation backend 'profile_routes' is not installed`。需 `~/.hermes/profiles/<id>/plugins/<name>/` + 该 profile 的 `plugins.enabled`。
6. **GitHub 直连常超时**：`hermes plugins install` 克隆官方插件仓库可能 443 不通 → 用 `codeload.github.com/<org>/<repo>/tar.gz/refs/heads/main` 下载手动放 `~/.hermes/plugins/<name>/`，再 `hermes plugins enable <name>`。`gh-proxy.com` 也可用。
7. **WorkBuddy 专有 frontmatter**：`allowed-tools`/`triggers`/`description_zh`/`description_en` Hermes 不认，剥掉；技能目录名带 `__skillhub` 后缀的按 frontmatter `name` 匹配。
8. **路径改写**：`.workbuddy/memory/MEMORY.md` → `~/.hermes/memories/MEMORY.md`；`.workbuddy/skills/` → `~/.hermes/skills/`。
9. **跨 OS 凭据**：Windows 宿主有 SSH 私钥而 WSL 没有时，用 `/mnt/c/Windows/System32/OpenSSH/ssh.exe`（读 Windows 侧 `~/.ssh/config` 与密钥）。
10. **WorkBuddy 的 frontmatter `skills:` 绑定在 Hermes 里无对应机制**：WorkBuddy 技能全局共享（`~/.workbuddy/skills/`），agent md 用 frontmatter 的 `skills:` 声明"我挂哪些"；Hermes 技能按 profile 隔离，只能靠**物理存在于 `<profile>/skills/<name>/SKILL.md`** 才可见。迁移必须：(a) 从 frontmatter **和正文反引号提到的技能名**两处收集清单（后者覆盖跨专家引用，如纪事引用浏览器专家的 `wecom-docs-manager`）；(b) 在 SOUL.md 末尾追加《绑定技能》小节，明写“先 `skill_view(name=...)` 加载”，否则专家不知道自己有该技能、不会去加载。
11. **转换器要支持 `--update`**：重建 profile 会丢记忆与会话；修绑定只需就地刷新 SOUL.md / skills / profile.yaml。
10. **子代理里的相对路径指向"发起方" profile**：被路由的子代理读 `MEMORY.md` 拿到的是**发起方**那份（`search_files` 会同时列出两份），要读目标专家自己的文件必须用绝对路径 `~/.hermes/profiles/<target>/memories/MEMORY.md`。
11. **`-q` 单查询模式会卡住脚本类命令**：用 `hermes -p <profile> chat -q "..."` 做验证时，子代理里的 `python -c` / `execute_code` 会被拦（无人在场审批），表现为日志里的 `BLOCKED: ... single-query mode (-q) runs without a user present`。验证人格/路由这类事不依赖脚本，改成让模型读文件、回答问题即可。
12. **子代理不是"专家本体"**：被路由的子代理只是该专家的一次运行形态；专家的长期身份在 profile 里（自己的记忆、自己的会话库）。报告结论时别把两者混为一谈。

## 写 delegation 配置的正确姿势

不要手改 config.yaml（会破坏 gateway）。用插件自带的 store 模块：

```python
# 用 Hermes 自己的解释器（需 hermes_yaml/ruamel 可导入）
import store
store.save_profiles([{"name": "member-a", "description": "..."}], default="lead")
store.set_mode("profile_routes")
```

`HERMES_HOME=<profile>` 时写的是该 profile 自己的 config.yaml —— 逐 profile 都要写。

## 参考实现

- `scripts/wb2herms.py`（本技能内附）—— WorkBuddy→Hermes 专家转换器，幂等：
  ```bash
  <python-with-yaml> scripts/wb2herms.py <workbuddy-marketplace> \
    --out <out-dir> --wb-skills <workbuddy-skills-dir> [--install]
  ```
  `--install` 会跑 `hermes profile create <id> --no-skills`，再复制主 profile 的
  `config.yaml`/`.env`、专家 `SOUL.md`、专家自带 skills、`profile.yaml`。
  已存在的 profile 跳过，不覆盖。
- 产物：`profiles/<id>/{SOUL.md,profile.yaml,skills/}`、`MIGRATION.md`、
  `migration-report.json`、`delegation.profile_routes.yaml`。
- 完整调研结论 + 验证记录：`/home/reese/workbuddy-experts-migrated/MIGRATION-PLAN.md`

## 交付注意

交付脚本类产物时在**两个位置**留副本（技能内 + 工作目录），并在写完后用
`test -f` + `stat` 复核 —— `ls` 看到的目录项不代表文件真的在。只留一份会丢。