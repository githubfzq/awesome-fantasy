---
name: repo-progress-review
description: Use when 用户问某项目"开发到什么进度/现状如何"——盘点 git 状态、未提交改动、测试健康度并给出进度报告。
version: 1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [git, testing, progress-report]
    related_skills: [work-progress-reporter, gitlab-glab-login]
---

# Repo 进度盘点

## When to Use

用户问"这个项目现在什么进度 / 现状如何 / 做到哪了"，或需要向他人汇报某个 repo 的开发状态时。

用户问"这个项目现在什么进度"时，交付的是一份有证据支撑的现状报告：已提交主线 / 进行中改动 / 测试健康度，而不是泛泛描述。

## 步骤

1. **盘 git 状态**（一批并行跑）：`git status` + `git log --oneline -15` + `git diff --stat`。会话开始时的 working tree 快照可能过期，以命令实际输出为准。
2. **看进行中改动的实质**：`git diff` 改动集中的文件 + 头部浏览未跟踪的新文件。diff 统计（+N 行）只是量，报告要说出"在做什么功能"。
3. **跑测试验证健康度**，再写报告：
   - 先找项目自带解释器：`ls -d .venv venv`，**用 `.venv/bin/python -m pytest` 跑，不要用环境默认 python**——环境 python 常缺项目依赖，测试假失败，会把环境问题误报成代码没写完。
   - 新增功能的测试先单独跑（`pytest tests/test_<feature>.py`），确认新改动本身是绿的，再跑全量。
   - **先基线存量失败**：全量套件里与本次改动无关的旧失败（老测试的 fixture/依赖问题、收集期网络超时），报出来时要标注"改动前就存在"，并把它们与新改动的结论分开。用 `--ignore=tests/test_xxx.py` 跳过收集期就报网络错误的文件，别让整个套件 Interrupted 卡住。
4. **报告结构**（用户偏好：中文、直接、表格/分节）：已提交主线（近期 commit）→ 进行中未提交工作（模块表）→ 测试状态（绿/红分开，标注存量）→ 下一步建议（可给 2-3 条，如整理提交、修存量问题、未跟踪文件去留）。
5. **结束给行动选项**：如"要我帮你把这批改动整理提交吗？"——用户常在盘完进度后想继续动手。

## 坑

- 管道 `pytest ... | tail` 的 exit_code 是 tail 的，不是 pytest 的——判断成败要么不加管道，要么看输出里的 passed/failed 计数。
- pytest 输出被输出压缩工具截断时，子进程 traceback 可能只剩一行摘要；把完整输出落到文件再 grep，或用项目 venv 的 pytest 直接跑（绕过 PATH 里的 wrapper），才能看到 `ModuleNotFoundError` 这类真实原因。