# PhoneAgent Skill

通过 OpenClaw 调用 PhoneAgent 控制 Android 手机。

## 功能

- 执行自然语言任务（如"打开微信"、"打开bilibili"）
- 检查设备连接状态
- 获取已连接设备列表

## 配置

确保 PhoneAgent 已部署：

```bash
# PhoneAgent 路径
~/Public/Projects/PhoneAgent
```

## 使用方法

### 1. 直接调用 Python API

```python
import subprocess
import os

PHONEAGENT_DIR = os.path.expanduser("~/Public/Projects/PhoneAgent")
VENV_PYTHON = os.path.join(PHONEAGENT_DIR, "venv/bin/python")

def phoneagent_run(task: str) -> dict:
    """执行 PhoneAgent 任务"""
    cmd = [VENV_PYTHON, os.path.join(PHONEAGENT_DIR, "run_cli.py"), task]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=PHONEAGENT_DIR)
    return {
        "success": result.returncode == 0,
        "stdout": result.stdout,
        "stderr": result.stderr
    }

# 使用示例
result = phoneagent_run("打开bilibili")
if result["success"]:
    print("任务完成")
else:
    print(f"失败: {result['stderr']}")
```

### 2. 调用 REST API

PhoneAgent 提供 FastAPI 服务：

```bash
# 启动服务
cd ~/Public/Projects/PhoneAgent
bash scripts/server/start.sh

# API 地址
http://localhost:8000
```

创建任务：

```python
import httpx

response = httpx.post("http://localhost:8000/api/v1/tasks", json={
    "instruction": "打开微信",
    "device_id": "device_6100"  # 可选
})
print(response.json())
```

### 3. 命令行调用

```bash
cd ~/Public/Projects/PhoneAgent
source venv/bin/activate
python run_cli.py "打开bilibili"
```

## 示例任务

| 任务 | 描述 |
|------|------|
| `打开微信` | 启动微信应用 |
| `打开bilibili` | 启动哔哩哔哩 |
| `打开小红书` | 启动小红书 |
| `打开设置` | 打开系统设置 |
| `打开抖音` | 启动抖音 |

## 故障排除

### 设备未连接

```bash
# 检查 ADB 连接
adb devices

# 重新连接
adb connect 192.168.1.8:5555
```

### yadb 截图失败

yadb 会自动回退到标准截图，不影响使用。

### 应用启动失败

- 检查应用是否已安装
- 某些应用（如微信）可能安装在双开用户，需要在主用户安装

## 依赖

- PhoneAgent 已部署
- Python 3.11+
- ADB 已安装
- 手机已开启 USB 调试