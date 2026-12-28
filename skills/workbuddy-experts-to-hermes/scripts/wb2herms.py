#!/usr/bin/env python3
"""WorkBuddy 专家/专家团 -> Hermes profile(Bot) 转换器。

读取 WorkBuddy 专家包（.codebuddy-plugin/plugin.json + agents/*.md），
按 Hermes 的 profile/Bot 模型导出：

  expertType=agent -> 一个 profile（专家）
  expertType=team  -> lead + members 各一个 profile（专家团），lead 的 SOUL.md 里
                       把 WorkBuddy 的 TeamCreate/spawn/SendMessage 铁律改写成
                       Hermes delegate_task 语义

用法：
  python3 wb2herms.py <workbuddy-marketplace-or-plugin-dir> --out <dir>
  python3 wb2herms.py <dir> --install      # 落到 ~/.hermes/profiles/

注意：
  * 需要能 import yaml 的解释器（Hermes 自带 venv 满足）。
  * --install 会对每个专家跑 `hermes profile create <name> --no-skills`，
    再复制主 profile 的 config.yaml/.env、专家 SOUL.md、专家自带 skills、profile.yaml。
  * 已存在的 profile 会跳过（幂等），不会覆盖。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

# WorkBuddy 专家正文里对 WorkBuddy 运行时的硬绑定，Hermes 里要改写。
# 规则：只做"追加语义注解"，不改写原句结构，避免破坏原文的加粗/编号排版。
WB_RUNTIME_REWRITES = [
    (
        r"(建立团队[^\n]*TeamCreate[^\n]*)",
        r"\1 〔Hermes：没有 TeamCreate 原语；建团等价于主理人自己作为编排者，"
        r"成员由 `delegate_task` 按 `delegation.backends.profile_routes` 指定 profile 选出；"
        r"严禁委派成员建团或代替主理人编排〕",
    ),
    (
        r"(调度成员[^\n]*)",
        r"\1 〔Hermes：用 `delegate_task(tasks=[{goal, context, profile: '<成员 profile 名>'}])` 调度；"
        r"成员 profile 名与 Hermes profile id 一致，禁止中文名或自创名称〕",
    ),
    (
        r"(消息中转[^\n]*)",
        r"\1 〔Hermes：成员产出经 `delegate_task` 结果自动回传主理人，"
        r"过程纠偏用 `delegate_task(action='steer')`；成员之间不得直连，"
        r"Hermes 子代理本就只向父代理返回〕",
    ),
    (
        r"(Agent 工具的\s*`name`[^\n]*)",
        r"\1 〔Hermes：改用成员 profile 名，经 delegation backend 的 `profile_routes` 指定〕",
    ),
    (
        r"(❌?\s*禁止跳过 TeamCreate[^\n]*)",
        r"\1 〔Hermes：禁止主理人跳过编排、自己模拟成员发言或并行写出多角色内容〕",
    ),
    (
        r"(❌?\s*禁止\s*`?spawn`?\s*主理人自己[^\n]*)",
        r"\1 〔Hermes：禁止把主理人自己作为子代理 spawn〕",
    ),
    (
        r"(`subagent_type`[^\n]*)",
        r"\1 〔Hermes：子代理的 profile 由 delegation backend 的 `profile_routes` 决定〕",
    ),
]

# WorkBuddy 专属路径/配置在 Hermes 里的对应物。
PATH_REWRITES = [
    (r"\.workbuddy/memory/MEMORY\.md", "`~/.hermes/memories/MEMORY.md`（Hermes 记忆）或 OpenViking 记忆库"),
    (r"\.workbuddy/memory/", "`~/.hermes/memories/`"),
    (r"`\.workbuddy/memory", "`~/.hermes/memories"),
    (r"\.workbuddy/secrets/", "`~/.hermes/.env` / `~/.hermes/secrets/`"),
    (r"\.workbuddy/skills/", "`~/.hermes/skills/`"),
    (r"`\.workbuddy/skills", "`~/.hermes/skills"),
]

# Hermes skill frontmatter 不认识的 WorkBuddy 字段，导出时剥掉。
WB_ONLY_FRONTMATTER = {"allowed-tools", "triggers", "description_zh", "description_en", "display_name", "display_name_en"}


def split_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    raw = text[3:end]
    body = text[end + 4 :].lstrip("\n")
    try:
        import yaml

        fm = yaml.safe_load(raw) or {}
    except Exception:
        fm = {}
        for line in raw.splitlines():
            if ":" in line and not line.startswith((" ", "\t", "-")):
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip().strip("'\"")
    return fm, body


def dump_frontmatter(fm: dict) -> str:
    import yaml

    return "---\n" + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).strip() + "\n---\n\n"


def rewrite_body(body: str) -> str:
    for pat, rep in WB_RUNTIME_REWRITES:
        body = re.sub(pat, rep, body)
    for pat, rep in PATH_REWRITES:
        body = re.sub(pat, rep, body)
    return body


def clean_skill_frontmatter(fm: dict) -> dict:
    out = {}
    for k, v in fm.items():
        if k in WB_ONLY_FRONTMATTER:
            continue
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[k] = v
        elif isinstance(v, list):
            out[k] = [x for x in v if isinstance(x, (str, int, float, bool))]
        elif isinstance(v, dict):
            out[k] = v
    out.setdefault("name", "unnamed-skill")
    if "description" not in out:
        out["description"] = out.get("description_zh", "Migrated from WorkBuddy.")
    out["description"] = out["description"].strip()
    return out


TEAM_SOUL_APPENDIX = """

## Hermes 运行时约定（迁移自 WorkBuddy 专家团铁律）

WorkBuddy 用 `TeamCreate` / `Agent spawn` / `SendMessage` 三个原语编排专家团；
Hermes 没有这些原语，对应物是 `delegate_task` + `delegation.backend: profile_routes`：

| WorkBuddy | Hermes |
|---|---|
| `TeamCreate(team_name)` | 主理人自己作为编排者（父代理），不额外建"团"对象 |
| `Agent spawn(agent_id, task)` | `delegate_task(tasks=[{goal, context, profile: "<成员 profile 名>"}])` |
| `SendMessage(member -> lead)` | `delegate_task` 的结果自动回到主理人上下文；过程纠偏用 `delegate_task(action="steer")` |
| 成员间禁止直连 | Hermes 子代理只对父代理返回，天然满足 |
| 每阶段结束传完整原文给下一阶段 | 把上一阶段结果原文拼进下一阶段的 `context` |

硬性要求：
1. 建立团队 = 主理人亲自编排，**严禁**委派成员编排或代替成员产出。
2. 调度成员时用**成员 profile 名**（不是中文名）指定成员。
3. 主理人**不代写**任何成员的专业产出。
4. 未完成前序阶段不进入后续阶段（没有上游 report 就不许下游凭空造数据）。
5. 成员之间不直连，所有跨成员信息流经主理人中转。
"""


def find_plugins(root: Path) -> list[Path]:
    """root 下所有含 .codebuddy-plugin/plugin.json 的目录。"""
    out = []
    for pj in root.rglob(".codebuddy-plugin/plugin.json"):
        out.append(pj.parent.parent)
    return sorted(out)


def load_manifest(plugin_dir: Path) -> dict | None:
    for name in (".codebuddy-plugin/plugin.json", ".workbuddy-plugin/plugin.json"):
        f = plugin_dir / name
        if f.exists():
            try:
                return json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None


def collect_skill_sources(plugin_dir: Path, wb_skills_root: Path | None) -> dict[str, Path]:
    """manifest/agent 里引用的 skill 名 -> 源目录。"""
    out: dict[str, Path] = {}
    roots = [plugin_dir / "skills"] + ([wb_skills_root] if wb_skills_root else [])
    for root in roots:
        if not root or not root.exists():
            continue
        for d in root.iterdir():
            if not (d.is_dir() and (d / "SKILL.md").exists()):
                continue
            # 目录名可能带后缀（如 ssh-remote-control__skillhub），以 frontmatter 的 name 为准，
            # 同时保留目录名作为别名。
            out.setdefault(d.name, d)
            try:
                fm, _ = split_frontmatter((d / "SKILL.md").read_text(encoding="utf-8"))
            except Exception:
                fm = {}
            if fm.get("name"):
                out.setdefault(fm["name"], d)
    return out


def convert_skill(src: Path, dst: Path) -> None:
    fm, body = split_frontmatter(src.joinpath("SKILL.md").read_text(encoding="utf-8"))
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "SKILL.md").write_text(dump_frontmatter(clean_skill_frontmatter(fm)) + rewrite_body(body), encoding="utf-8")
    for extra in src.rglob("*"):
        if extra.is_file() and extra.name != "SKILL.md" and extra.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            rel = extra.relative_to(src)
            if any(part in {".git", "__pycache__"} for part in rel.parts):
                continue
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(extra, dst / rel)


def agent_files(plugin_dir: Path, manifest: dict) -> dict[str, Path]:
    """agent name -> md 路径。"""
    out = {}
    for rel in manifest.get("agents", []) or []:
        p = plugin_dir / rel
        if not p.exists():
            continue
        fm, _ = split_frontmatter(p.read_text(encoding="utf-8"))
        name = fm.get("name") or p.stem
        out[name] = p
    return out


def write_profile(
    out_root: Path,
    pid: str,
    agent_md: Path,
    manifest: dict,
    team_info: dict,
    skill_sources: dict[str, Path],
) -> dict:
    fm, body = split_frontmatter(agent_md.read_text(encoding="utf-8"))
    zh = fm.get("displayName") or {}
    prof = fm.get("profession") or {}
    display = zh.get("zh") if isinstance(zh, dict) else zh
    profession = prof.get("zh") if isinstance(prof, dict) else prof
    title = f"{display}（{profession}）" if display and profession else (display or profession or pid)

    is_lead = bool(team_info.get("leadAgent") == pid)
    soul = rewrite_body(body)
    if is_lead:
        soul += TEAM_SOUL_APPENDIX

    prof_dir = out_root / "profiles" / pid
    prof_dir.mkdir(parents=True, exist_ok=True)
    (prof_dir / "SOUL.md").write_text(
        f"# {title}\n\n> 迁移自 WorkBuddy 专家 `{pid}`。原文身份与人设保留；运行时原语已改写为 Hermes 语义。\n\n{soul}",
        encoding="utf-8",
    )

    desc = manifest.get("displayDescription") or {}
    description = desc.get("zh") if isinstance(desc, dict) else desc
    description = description or manifest.get("description") or fm.get("description") or title
    profile_yaml = {
        "name": pid,
        "description": description.strip(),
        "display_name": display or pid,
        "ui_meta": {"hermes-bots": {"title": title}},
    }
    (prof_dir / "profile.yaml").write_text(
        "\n".join(
            [
                f"name: {pid}",
                f"description: {json.dumps(description.strip(), ensure_ascii=False)}",
                f"display_name: {json.dumps(display or pid, ensure_ascii=False)}",
                "ui_meta:",
                "  hermes-bots:",
                f"    title: {json.dumps(title, ensure_ascii=False)}",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # 该专家引用的 skills -> profile 内 skills/
    wanted = list(fm.get("skills") or [])
    for s in manifest.get("skills") or []:
        wanted.append(Path(s).name if isinstance(s, str) else str(s))
    copied = []
    for sname in dict.fromkeys(wanted):
        src = skill_sources.get(sname)
        if src is None:
            continue
        convert_skill(src, prof_dir / "skills" / sname)
        copied.append(sname)

    return {
        "id": pid,
        "title": title,
        "role": "lead" if is_lead else "member",
        "maxTurns": fm.get("maxTurns"),
        "skills": copied,
        "missing_skills": [s for s in dict.fromkeys(wanted) if s not in skill_sources],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="WorkBuddy marketplace 或 plugins 目录")
    ap.add_argument("--out", default="~/workbuddy-experts-migrated")
    ap.add_argument("--wb-skills", default=None, help="WorkBuddy 技能目录（~/.workbuddy/skills）")
    ap.add_argument("--install", action="store_true", help="写入 ~/.hermes/profiles/")
    args = ap.parse_args()

    root = Path(args.root).expanduser()
    out_root = Path(args.out).expanduser()
    wb_skills = Path(args.wb_skills).expanduser() if args.wb_skills else None

    plugin_dirs = find_plugins(root)
    if not plugin_dirs:
        print(f"未找到专家包（.codebuddy-plugin/plugin.json）：{root}", file=sys.stderr)
        return 1

    report = []
    for pdir in plugin_dirs:
        manifest = load_manifest(pdir)
        if not manifest:
            continue
        name = manifest.get("name") or pdir.name
        skill_sources = collect_skill_sources(pdir, wb_skills)
        agents = agent_files(pdir, manifest)
        team_info = manifest.get("teamInfo") or {}
        experts = []
        for pid, md in agents.items():
            experts.append(write_profile(out_root, pid, md, manifest, team_info, skill_sources))
        report.append(
            {
                "package": name,
                "version": manifest.get("version"),
                "expertType": manifest.get("expertType", "agent"),
                "lead": team_info.get("leadAgent"),
                "members": team_info.get("memberAgents") or [],
                "experts": experts,
            }
        )

    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "migration-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = ["# WorkBuddy -> Hermes 专家迁移报告", ""]
    team_routes: list[dict] = []
    for r in report:
        kind = "专家团" if r["expertType"] == "team" else "专家"
        lines.append(f"## {r['package']} v{r['version']}（{kind}）")
        if r["expertType"] == "team":
            lines.append(f"- 主理人：`{r['lead']}`")
            lines.append(f"- 成员：{', '.join('`'+m+'`' for m in r['members'])}")
        for e in r["experts"]:
            lines.append(f"- **{e['id']}** — {e['title']}（{e['role']}）")
            if e["skills"]:
                lines.append(f"  - 技能：{', '.join(e['skills'])}")
            if e["missing_skills"]:
                lines.append(f"  - ⚠ 缺失技能源：{', '.join(e['missing_skills'])}")
        lines.append("")
        if r["expertType"] == "team":
            for e in r["experts"]:
                team_routes.append({"name": e["id"], "description": f"{e['title']}。{e['role']}"})
    (out_root / "MIGRATION.md").write_text("\n".join(lines), encoding="utf-8")

    # 专家团 -> delegation profile_routes 配置片段（需装 advanced-delegation 插件）
    if team_routes:
        import yaml

        snippet = {
            "delegation": {
                "backend": "profile_routes",
                "backends": {
                    "profile_routes": {
                        "profiles": team_routes,
                        "default": next(
                            (r["lead"] for r in report if r["expertType"] == "team" and r["lead"]),
                            None,
                        ),
                    }
                },
            }
        }
        (out_root / "delegation.profile_routes.yaml").write_text(
            yaml.safe_dump(snippet, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )

    if args.install:
        import yaml

        dest_root = Path("~/.hermes/profiles").expanduser()
        default_home = Path("~/.hermes").expanduser()
        for r in report:
            for e in r["experts"]:
                src = out_root / "profiles" / e["id"]
                dst = dest_root / e["id"]
                if dst.exists():
                    print(f"跳过已存在：{dst}", flush=True)
                    continue
                # 1) 用 Hermes 自己的命令建 profile：拿到合法的目录结构、config.yaml、.env、state.db。
                #    --no-skills：克隆 75 个内置技能太慢且与专家无关，专家只需要自己那几项技能。
                subprocess.run(
                    ["hermes", "profile", "create", e["id"], "--no-skills"],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                # 2) 继承主 profile 的模型/凭据配置（profile 需要自己的 provider 才能独立跑）
                for fname in ("config.yaml", ".env"):
                    s = default_home / fname
                    if s.exists():
                        shutil.copy2(s, dst / fname)
                # 3) 人设 = 专家正文
                shutil.copy2(src / "SOUL.md", dst / "SOUL.md")
                # 4) 专家自带的技能
                src_skills = src / "skills"
                if src_skills.exists():
                    for s in src_skills.iterdir():
                        if s.is_dir():
                            shutil.copytree(s, dst / "skills" / s.name)
                # 5) 元数据（描述/显示名/Bot Mode 标题）
                meta = yaml.safe_load((src / "profile.yaml").read_text(encoding="utf-8")) or {}
                (dst / "profile.yaml").write_text(
                    yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8"
                )
                print(f"已安装 profile：{dst}", flush=True)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\n产物目录：{out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())