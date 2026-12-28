#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识星球文章抓取 - Evaluate 点击版
使用 JavaScript evaluate 进行点击，绕过 aria-ref 问题
"""

import subprocess
import json
import time
import re
from datetime import datetime
from pathlib import Path

LIST_URL = "https://wx.zsxq.com/digests/15552545485212"
OUTPUT_DIR = Path('./articles')
COUNT = 10
DELAY = 3

def log(msg):
    ts = datetime.now().strftime('%H:%M:%S')
    print(f"[{ts}] {msg}")

def run_cmd(args, timeout=60):
    """运行 openclaw browser 命令"""
    cmd = ['openclaw', 'browser'] + args
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        output = result.stdout.strip()
        if result.returncode == 0:
            # 尝试解析 JSON
            if output.startswith('{') or output.startswith('['):
                try:
                    return json.loads(output)
                except:
                    pass
            return {'output': output} if output else {}
        else:
            log(f"错误：{result.stderr[:200]}")
            return None
    except Exception as e:
        log(f"异常：{e}")
        return None

def evaluate(js):
    """执行 JavaScript"""
    # 转义 JS 代码
    escaped = js.replace('\n', '\\n').replace('"', '\\"')
    result = run_cmd(['evaluate', '--fn', js], timeout=30)
    return result

def evaluate_simple(js_code):
    """执行简单 JS"""
    cmd = ['openclaw', 'browser', 'evaluate', '--fn', js_code]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            # 提取 result 字段
            match = re.search(r'"result":\s*"([^"]+)"', result.stdout)
            if match:
                return match.group(1)
            # 或者返回整个输出
            return result.stdout.strip()
        return None
    except:
        return None

def navigate(url):
    """导航"""
    result = run_cmd(['navigate', url], timeout=120)
    time.sleep(3)
    return result

def get_snapshot():
    """获取快照"""
    result = run_cmd(['snapshot', '--format', 'aria', '--limit', '800'], timeout=60)
    return result

def click_article_js(index=0):
    """使用 JS 点击文章"""
    js = f"""
    const items = document.querySelectorAll('app-digest-topic-item, [class*="topic-item"], [class*="digest-item"]');
    if(items[{index}]) {{
        items[{index}].scrollIntoView();
        items[{index}].click();
        return 'clicked';
    }}
    return 'not found';
    """
    
    cmd = ['openclaw', 'browser', 'evaluate', '--fn', js]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            if 'clicked' in result.stdout:
                return True
        return False
    except:
        return False

def get_article_count():
    """获取文章数量"""
    js = """
    const items = document.querySelectorAll('app-digest-topic-item, [class*="topic-item"]');
    return items.length.toString();
    """
    cmd = ['openclaw', 'browser', 'evaluate', '--fn', js]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        match = re.search(r'return (\d+)', result.stdout)
        if match:
            return int(match.group(1))
        return 0
    except:
        return 0

def get_page_content():
    """获取页面文本内容"""
    js = """
    const content = document.querySelector('.topic-content, .article-content, [class*="content"]');
    if(content) return content.innerText;
    return document.body.innerText;
    """
    cmd = ['openclaw', 'browser', 'evaluate', '--fn', js]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        # 提取内容
        return result.stdout.strip()
    except:
        return None

def get_page_url():
    """获取当前 URL"""
    js = "return window.location.href;"
    cmd = ['openclaw', 'browser', 'evaluate', '--fn', js]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        match = re.search(r'https://[^"]+', result.stdout)
        if match:
            return match.group(0)
        return None
    except:
        return None

def parse_content_from_text(text):
    """从页面文本解析内容"""
    if not text:
        return None
    
    lines = text.split('\n')
    
    # 查找标题（通常在第一行或包含特定关键词）
    title = '无标题'
    for line in lines[:10]:
        line = line.strip()
        if len(line) > 10 and len(line) < 100:
            title = line
            break
    
    # 查找正文（跳过短行）
    content_lines = []
    for line in lines:
        line = line.strip()
        if len(line) > 50:
            content_lines.append(line)
    
    content = '\n\n'.join(content_lines[:50])  # 限制长度
    
    return {'title': title, 'content': content}

def save_article(index, title, content, date=''):
    """保存文章"""
    safe_title = re.sub(r'[^\w\s\u4e00-\u9fff_-]', '', title[:30]).strip()
    if not safe_title:
        safe_title = 'article'
    
    filename = f"{index:03d}-{date or 'nodate'}_{safe_title}.md"
    filepath = OUTPUT_DIR / filename
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    md = f"""# {title}

**抓取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

{content}

---

*本文由 zsxq-grabber 抓取*
"""
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(md)
    
    log(f"✓ 保存：{filename}")
    return filename

def main():
    log("=" * 50)
    log("知识星球抓取 - Evaluate 点击版")
    log("=" * 50)
    log(f"目标：{COUNT} 篇")
    log(f"输出：{OUTPUT_DIR.absolute()}")
    
    # 1. 导航
    log("\n[1] 导航到知识星球...")
    navigate(LIST_URL)
    
    # 2. 检查文章数量
    log("\n[2] 检查文章列表...")
    # 使用快照检查
    snapshot = get_snapshot()
    if snapshot and 'output' in snapshot:
        # 简单检查是否加载成功
        if '精华主题' in snapshot['output']:
            log("✓ 页面加载成功")
        else:
            log("⚠ 页面可能未完全加载")
    
    # 3. 开始抓取
    log(f"\n[3] 开始抓取...")
    
    fetched = 0
    failed = 0
    
    for i in range(COUNT):
        log(f"\n[{fetched+1}/{COUNT}] 处理第 {i+1} 篇...")
        
        # 使用 JS 点击
        log("  点击文章...")
        if not click_article_js(i):
            log("  ✗ 点击失败")
            failed += 1
            continue
        
        time.sleep(3)
        
        # 检查 URL 是否改变
        url = get_page_url()
        log(f"  URL: {url[:60]}...")
        
        # 获取内容
        log("  获取内容...")
        content_text = get_page_content()
        
        if content_text and len(content_text) > 200:
            content_data = parse_content_from_text(content_text)
            if content_data:
                save_article(fetched + 1, content_data['title'], content_data['content'])
                fetched += 1
            else:
                log("  ✗ 解析失败")
                failed += 1
        else:
            log("  ✗ 内容太短")
            failed += 1
        
        # 返回
        log("  返回...")
        navigate(LIST_URL)
        time.sleep(DELAY)
    
    # 4. 报告
    log("\n" + "=" * 50)
    log("📊 报告")
    log("=" * 50)
    log(f"✅ 成功：{fetched}")
    log(f"❌ 失败：{failed}")
    log(f"📁 输出：{OUTPUT_DIR.absolute()}")
    log("=" * 50)

if __name__ == '__main__':
    main()
