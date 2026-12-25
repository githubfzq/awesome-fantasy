---
name: gpu-stuck-reset-recovery
description: Use when a GPU card shows ERR! or requires reset.
---

# GPU 卡死（requires reset）排查与恢复

## 定性三步（先只读，别急着动手）
1. `nvidia-smi` 看目标卡是否 ERR!/N/A 功耗利用率；`nvidia-smi --query-compute-apps=pid,gpu_uuid,used_memory --format=csv` 确认无计算进程（fuser 只证明开过设备文件，不算数）。
2. `sudo dmesg | grep -iE 'xid|nvrm' | tail -50`：
   - 有 Xid 13/31/43/ECC → 硬件/CUDA fault 链，优先摘卡报修。
   - 只有 `NV_ERR_RESET_REQUIRED (0x62)` 断言刷屏、无 Xid → 驱动状态机卡死（典型诱因：PyTorch DDP 任务被 SIGTERM/SIGKILL 强杀，驱动不清理 context；NVIDIA 论坛已知 bug，driver 580~610 均可复现）。
3. `nvidia-smi -q -i N` 里多字段返回 "GPU requires reset"、`GPU Recovery Action: Reset` 即确诊。

## 恢复阶梯（由轻到重）
1. `sudo nvidia-smi -i N -r`：若返回 `Not Supported`，说明连软 reset 都不可用，直接跳到第 3 步，不要反复试。
2. **不要**在有进程打开该卡设备文件时做 PCI remove/rescan：内核会报 `remove device ... with non-zero usage count`，留下半卸载状态，之后 `echo 1 > /sys/bus/pci/rescan` 会卡死在 D 状态（本机 2026-12 实测）。先关掉 nvitop/监控类进程再操作。
3. 唯一干净恢复 = 整机重启（fullchip reset）。重启前确认训练有 checkpoint，估算损失；重启后立刻 nvidia-smi 验证，若仍 ERR! 才是卡级故障 → 摘卡报修。

## 代价控制
- PCI remove/rescan 会让后续卡索引整体前移一位；已初始化的训练进程绑的是物理卡，不受影响，无需重启训练。
- 卡死的 tee（写 sysfs 阻塞）用另一终端 `sudo kill -9` 清理；Ctrl+C 在 herdr pane 里可能无法送达。

## 预防
- 杀训练用 SIGTERM 并等待自然退出，不要 SIGKILL 后立刻复用卡。
- 卡被摘除期间按物理 BDF（如 0000:3e:00.0）从 CUDA_VISIBLE_DEVICES 轮换中排除。
