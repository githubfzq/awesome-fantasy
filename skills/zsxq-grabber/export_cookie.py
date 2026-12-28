#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
导出知识星球登录 Cookie 工具
从已登录的浏览器导出 cookie 到文件
"""

import json
import subprocess
from pathlib import Path


def export_cookie(profile='openclaw', output_file='cookie.txt'):
    """从浏览器导出 cookie"""
    print(f"[1/3] 启动浏览器 (profile={profile})...")
    
    # 启动浏览器
    result = subprocess.run(
        ['openclaw', 'browser', 'start', '--profile', profile],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        print(f"[错误] 浏览器启动失败：{result.stderr}")
        return False
    
    print("[2/3] 导航到知识星球...")
    
    # 导航
    subprocess.run(
        ['openclaw', 'browser', 'navigate', '--profile', profile, 'https://wx.zsxq.com/digests/15552545485212'],
        capture_output=True,
        text=True,
        timeout=30
    )
    
    import time
    time.sleep(5)
    
    print("[3/3] 提取 Cookie...")
    
    # 使用 JavaScript 获取 cookie
    js_code = "() => { return document.cookie; }"
    result = subprocess.run(
        ['openclaw', 'browser', 'act', '--profile', profile, '--kind', 'evaluate', '--fn', js_code],
        capture_output=True,
        text=True,
        timeout=30
    )
    
    if result.returncode == 0:
        cookie = result.stdout.strip()
        
        # 尝试解析 JSON
        if cookie.startswith('{') or cookie.startswith('['):
            try:
                data = json.loads(cookie)
                if 'output' in data:
                    cookie = data['output']
            except:
                pass
        
        # 保存到文件
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(cookie)
        
        print(f"\n✅ Cookie 已导出到：{output_file}")
        print(f"Cookie 长度：{len(cookie)} 字符")
        
        # 验证 cookie
        if 'zsxq_access_token' in cookie:
            print("✓ 包含 zsxq_access_token (有效)")
        else:
            print("⚠ 警告：未找到 zsxq_access_token，可能未登录")
        
        return True
    else:
        print(f"[错误] 提取失败：{result.stderr}")
        return False


def manual_export_guide():
    """手动导出指南"""
    print("\n" + "=" * 60)
    print("手动导出 Cookie 指南")
    print("=" * 60)
    print("""
如果自动导出失败，请按以下步骤手动操作：

1. 在 Chrome 中访问：https://wx.zsxq.com/digests/15552545485212
2. 确保已登录（能看到文章列表）
3. 按 F12 打开开发者工具
4. 切换到 Network (网络) 标签
5. 刷新页面 (Cmd+R)
6. 找到 digests/15552545485212 请求
7. 点击请求，右侧选择 Headers (请求头)
8. 找到 Cookie 字段，复制整行值
9. 粘贴到 cookie.txt 文件

Cookie 格式示例:
sensorsdata2015jssdkcross=xxx; zsxq_access_token=xxx_AAA; ...
""")
    print("=" * 60)


def main():
    print("=" * 60)
    print("知识星球 Cookie 导出工具")
    print("=" * 60)
    print()
    
    output_file = Path('cookie.txt')
    
    # 尝试自动导出
    success = export_cookie(output_file=output_file)
    
    if not success:
        print("\n自动导出失败，请手动导出 Cookie\n")
        manual_export_guide()
        return 1
    
    print("\n✅ 导出完成！")
    print(f"\n下一步：运行抓取脚本")
    print(f"  python3 grab_articles.py --count 50")
    
    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
