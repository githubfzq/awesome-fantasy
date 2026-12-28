#!/usr/bin/env python3
"""
PhoneAgent OpenClaw 工具
通过 OpenClaw 调用 PhoneAgent 控制手机

使用方法:
    python phoneagent_tool.py "打开微信"
    python phoneagent_tool.py "打开bilibili"
"""

import subprocess
import sys
import os

# PhoneAgent 配置
PHONEAGENT_DIR = os.path.expanduser("~/Public/Projects/PhoneAgent")
VENV_PYTHON = os.path.join(PHONEAGENT_DIR, "venv/bin/python")
RUN_CLI = os.path.join(PHONEAGENT_DIR, "run_cli.py")

def run_task(task: str) -> bool:
    """
    执行 PhoneAgent 任务
    
    Args:
        task: 自然语言任务描述
        
    Returns:
        是否成功
    """
    if not os.path.exists(VENV_PYTHON):
        print(f"错误: 虚拟环境不存在: {VENV_PYTHON}")
        print("请先部署 PhoneAgent")
        return False
    
    if not os.path.exists(RUN_CLI):
        print(f"错误: run_cli.py 不存在: {RUN_CLI}")
        return False
    
    try:
        # 构建命令
        cmd = [VENV_PYTHON, RUN_CLI, task]
        
        # 执行
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=PHONEAGENT_DIR
        )
        
        # 输出结果
        print(result.stdout)
        if result.stderr:
            print("错误输出:", result.stderr, file=sys.stderr)
        
        return result.returncode == 0
        
    except subprocess.TimeoutExpired:
        print("错误: 任务执行超时")
        return False
    except Exception as e:
        print(f"错误: {e}")
        return False

def check_device() -> bool:
    """检查设备是否连接"""
    try:
        result = subprocess.run(
            ["adb", "devices"],
            capture_output=True,
            text=True,
            timeout=10
        )
        lines = [l for l in result.stdout.split('\n') if 'device' in l and 'List' not in l]
        return len(lines) > 0
    except:
        return False

def main():
    if len(sys.argv) < 2:
        print("用法: python phoneagent_tool.py <任务>")
        print("示例:")
        print("  python phoneagent_tool.py '打开微信'")
        print("  python phoneagent_tool.py '打开bilibili'")
        print("  python phoneagent_tool.py '打开小红书'")
        sys.exit(1)
    
    task = sys.argv[1]
    
    # 检查设备
    if not check_device():
        print("错误: 手机未连接")
        print("请确保:")
        print("  1. 手机已开启 USB 调试")
        print("  2. 已通过 USB 或 WiFi 连接")
        print("  3. 已授权 ADB 调试")
        sys.exit(1)
    
    print(f"执行任务: {task}")
    print("-" * 50)
    
    success = run_task(task)
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()