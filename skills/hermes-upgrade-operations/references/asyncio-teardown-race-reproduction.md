# 复现"只在解释器/GC 退出时出现"的异步 traceback

案例：Hermes `hermes` CLI 执行 `/exit` 后打印

```
File ".../tools/mcp_tool.py", line 3295, in run
  parked = await self._wait_for_reconnect_or_shutdown(
File ".../tools/mcp_tool.py", line 2360, in _wait_for_reconnect_or_shutdown
  t.cancel()
File ".../asyncio/base_events.py", line 762, in call_soon
  self._check_closed()
RuntimeError: Event loop is closed
```

## 为什么普通复现会失败

这类 traceback **只在任务析构时**出现，进程正常运行时永远看不到：

- `loop.close()` 只置 `_closed = True`，**不会取消** pending task。
- 被取消的 coroutine 在 GC 时被 `Task.__del__` 恢复以投递取消 → 进入 `finally` 块。
- `finally` 里 `t.cancel()` → `Task.cancel()` 内部 `loop.call_soon()` → `_check_closed()` 抛 `RuntimeError`。
- 该异常逃出 coroutine，成为 "Task exception was never retrieved"，在**用户已经离开聊天之后**才打印。

复现脚本必须显式触发析构：

```python
import asyncio, gc, time

loop = asyncio.new_event_loop()
task = asyncio.ensure_future(waiter(), loop=loop)
loop.run_until_complete(asyncio.sleep(0))

# /exit 路径：主线程在 waiter 还挂着时关掉 loop
loop.call_soon_threadsafe(loop.stop)
loop.close()

# 关键三步：丢引用 + 强制 GC + 给析构器时间
del task
gc.collect()
time.sleep(0.5)
gc.collect()
```

只写 `loop.close()` 然后正常退出脚本**不会**复现——异常在 interpreter shutdown 时才被 flush。

## 有效的复现形态（按成本从低到高）

1. **同构最小脚本**：把出问题的 `finally` 块原样抄出来（两个 waiter task + `asyncio.wait` + `finally: t.cancel()`），用裸 `t.cancel()` 跑 → 必须出现一模一样的 traceback。**这是判定"复现成功"的唯一标准**：traceback 帧要能对上用户报的 `line 2360`。
2. **差分循环**：同一脚本跑 `MODE=old`（裸 cancel）与 `MODE=new`（加了 guard 的 helper），old 必须红、new 必须绿。见 `scripts/asyncio-teardown-race-repro.py`。
3. **真实对象路径**：直接调业务对象的方法（如 `MCPServerTask._wait_for_reconnect_or_shutdown(timeout=3600)`），比抄写版本更可信。

## 修法方向（按优先级）

1. **根因修复（首选）**：把 `loop.close()` 之前的所有 pending task 取消并 await 完。即 `drain → stop → join → close` 的顺序。loop 还开着时协程能正常 unwind，`finally` 不会碰到死 loop。
2. **防御性 guard**：`task.cancel()` 包 `try/except RuntimeError`——取消是 best-effort，loop 没了任务本来就已经死了。
3. **关闭时不要 await**：`finally` 里若 loop 已关闭再 `await task`，会得到另一种噪音 `RuntimeError: coroutine ignored GeneratorExit`，一样难看。先 `asyncio.get_running_loop().is_closed()` 判断，关闭则只 cancel 不 await。

## 本机验证要点

- Hermes 源码目录 `~/.hermes/hermes-agent/`，用它的 venv 解释器跑脚本：`~/.hermes/hermes-agent/venv/bin/python`。
- **系统 `python3` 是 Xcode 自带的 3.9**，解析不了 Hermes 源码里的 `match` 语句（`ast.parse` 直接 SyntaxError）。语法检查要用 `venv/bin/python` 或 `/opt/homebrew/bin/python3.11`。
- 该 venv **没有 pytest，也没有 pip**。装 pytest 会因 pip 镜像 403 失败。所以**用独立脚本做验证**，pytest 测试文件照样写进 `tests/` 供有 pytest 的环境跑。
- 判定修复有效要跑两次：`MODE=old` 必须复现原 traceback，`MODE=new` 必须完全静默。只有"new 不报错"而"old 没复现"是无效证据。
- 补丁写进 Hermes 源码后，**当前已运行的进程仍加载旧模块**——必须退出并重启 Hermes 才能验证端到端效果。
