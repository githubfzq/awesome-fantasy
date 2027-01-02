# OpenCode 会话状态与技能检查

当 `herdr pane read` 只能看到最终回复、无法判断会话阶段或实际调用的 skill 时，使用 OpenCode 的本地会话数据库做只读核查。

## 定位会话

常见数据库路径：`~/.local/share/opencode/opencode.db`。始终以只读方式打开；不同版本的 schema 可能不同，先查看 `sqlite_master`，不要假设表名固定。

```bash
python3 - <<'PY'
import sqlite3
p = '/home/data/.local/share/opencode/opencode.db'
con = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
con.row_factory = sqlite3.Row

rows = con.execute("""
select id, title, directory, agent, model, time_created, time_updated, time_idle
from session_v2
where directory = ?
order by time_updated desc
limit 10
""", ('/path/to/project',)).fetchall()
for row in rows:
    print(dict(row))
PY
```

用 pane 的 `cwd` 和 `terminal_title` 匹配 `directory` / `title`，不要仅按最近时间选择，因为同一项目可能有主会话和子代理会话。

## 提取阶段与技能

对匹配到的 `session_id` 查询：

```sql
select seq, type, data
from session_message
where session_id = ?
order by seq;

select key, value, removed
from instruction_entry
where session_id = ?;
```

重点读取：

- 最早的 user 消息：通常包含 `/command`、技能名、任务范围和禁止事项。
- assistant 消息：区分内部计划、已完成的调研、最终交付和等待用户确认的问题。
- `session_v2.title`：用于确认会话主题。
- `time_idle` 与 herdr 的 `agent_status`：判断当前是工作中还是空闲等待。

如果命令名和技能名不同，例如 `/ce-ideation` 实际加载 `ce-ideate`，回答时明确区分「调用命令」与「实际技能」。

## 输出规则

只报告有证据支持的结论：

- **状态**：working / idle。
- **阶段**：调研、方案、文档产出、等待确认等；不要笼统称为「开发中」。
- **技能**：给出实际加载的 skill 名；有斜杠命令时同时注明。
- **产物**：只列最终文档或代码路径。
- **下一步**：仅列仍在等待用户确认的决策。

不要输出完整消息历史、内部推理过程或数据库中的凭据字段。
