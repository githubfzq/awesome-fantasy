#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识星球文章全文抓取脚本 - Browser Tool 直接调用版
直接使用 browser tool API，避免 CLI gateway 问题
"""

import sys
import json
import time
import re
from datetime import datetime
from pathlib import Path

# 导入 browser tool
sys.path.insert(0, '/Users/fanzuquan/.openclaw')

class ZsxqGrabber:
    """知识星球抓取器 - Browser Tool 版"""
    
    LIST_URL = "https://wx.zsxq.com/digests/15552545485212"
    
    def __init__(self, count=50, output_dir='./articles', delay=3.0):
        self.count = count
        self.output_dir = Path(output_dir)
        self.delay = delay
        
        # 进度文件
        self.progress_file = self.output_dir.parent / 'progress.json'
        self.log_file = self.output_dir.parent / 'grab.log'
        
        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载进度
        self.progress = self.load_progress()
        
        # 统计
        self.stats = {'fetched': 0, 'failed': 0, 'start_time': None, 'end_time': None}
        
        # browser tool 状态
        self.target_id = None
        self.profile = 'openclaw'
    
    def log(self, message):
        """日志输出"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_line = f"[{timestamp}] {message}"
        print(log_line)
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_line + '\n')
    
    def load_progress(self):
        """加载进度"""
        if self.progress_file.exists():
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {'last_article_date': '', 'total_captured': 0, 'status': 'idle', 
                'last_updated': '', 'captured_titles': []}
    
    def save_progress(self):
        """保存进度"""
        self.progress['last_updated'] = datetime.now().isoformat()
        self.progress['status'] = 'running'
        self.progress['total_captured'] = self.stats['fetched']
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(self.progress, f, ensure_ascii=False, indent=2)
    
    def browser_action(self, action, **kwargs):
        """调用 browser tool"""
        # 这里需要通过某种方式调用 browser tool
        # 由于在 Python 脚本中无法直接调用 tool，我们使用 subprocess 调用 openclaw
        import subprocess
        
        cmd = ['openclaw', 'browser', action]
        
        # 处理特殊参数
        if action == 'navigate' and 'url' in kwargs:
            cmd.append(kwargs.pop('url'))
        
        for key, value in kwargs.items():
            key = key.replace('_', '-')
            if isinstance(value, bool):
                if value:
                    cmd.append(f'--{key}')
            else:
                cmd.append(f'--{key}')
                cmd.append(str(value))
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            output = result.stdout.strip()
            
            # 尝试解析 JSON
            if output.startswith('{') or output.startswith('['):
                try:
                    return json.loads(output)
                except:
                    pass
            
            return {'output': output} if output else {}
        except Exception as e:
            self.log(f"[错误] {str(e)}")
            return None
    
    def navigate(self, url):
        """导航"""
        self.log(f"[导航] {url}")
        result = self.browser_action('navigate', url=url, profile=self.profile)
        time.sleep(5)
        
        if result and 'targetId' in result:
            self.target_id = result['targetId']
            self.log(f"[成功] targetId: {self.target_id[:16]}...")
        
        return result
    
    def snapshot(self, format='aria', limit=500):
        """获取快照"""
        self.log(f"[快照] format={format}")
        result = self.browser_action('snapshot', format=format, limit=limit, profile=self.profile)
        return result
    
    def click(self, ref):
        """点击"""
        self.log(f"[点击] ref={ref}")
        cmd = ['openclaw', 'browser', 'click', ref]
        if self.target_id:
            cmd.extend(['--target-id', self.target_id])
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return result.returncode == 0
        except:
            return False
    
    def parse_refs(self, snapshot_output):
        """解析 refs"""
        if not snapshot_output:
            return []
        
        pattern = r'generic \[ref=(e\d+)\] \[cursor=pointer\]:'
        matches = re.findall(pattern, snapshot_output)
        
        refs = []
        for ref in matches:
            try:
                if int(ref[1:]) >= 60:
                    refs.append(ref)
            except:
                pass
        
        # 去重
        seen = set()
        unique = []
        for ref in refs:
            if ref not in seen:
                seen.add(ref)
                unique.append(ref)
        
        return unique[:self.count]
    
    def parse_content(self, snapshot_output):
        """解析内容"""
        if not snapshot_output:
            return None
        
        # 标题
        title = '无标题'
        match = re.search(r'heading.*?\[ref=e\d+\]:\s*(.+?)(?=\n|$)', snapshot_output)
        if match:
            title = match.group(1).strip()[:100]
        
        # 正文
        parts = []
        paragraphs = re.findall(r'paragraph \[ref=e\d+\]:\s*(.+?)(?=\n\s*[a-z]+\[|$)', snapshot_output, re.DOTALL)
        for p in paragraphs:
            if len(p.strip()) > 50:
                parts.append(p.strip())
        
        if not parts:
            texts = re.findall(r'text:\s*(.+?)(?=\n\s*[a-z]+\[|$)', snapshot_output, re.DOTALL)
            for t in texts:
                if len(t.strip()) > 100:
                    parts.append(t.strip())
        
        content = '\n\n'.join(parts)
        
        # 作者/日期
        author = ''
        date = ''
        author_match = re.search(r'(作者 | 楼主)[:：]?\s*(\S+)', snapshot_output)
        if author_match:
            author = author_match.group(2)[:50]
        date_match = re.search(r'(\d{4}/\d{2}/\d{2})', snapshot_output)
        if date_match:
            date = date_match.group(1)
        
        return {'title': title, 'content': content[:15000], 'author': author, 'date': date}
    
    def save_article(self, title, content, author='', date=''):
        """保存文章"""
        safe_title = re.sub(r'[^\w\s\u4e00-\u9fff_-]', '', title[:30]).strip()
        if not safe_title:
            safe_title = 'untitled'
        
        filename = f"{self.stats['fetched']+1:03d}-{date or 'nodate'}_{safe_title}.md"
        filepath = self.output_dir / filename
        
        md = f"""# {title}

**作者**: {author or '未知'}
**日期**: {date or '未知'}
**抓取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

{content}

---

*本文由 zsxq-grabber 自动抓取*
"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(md)
        
        self.log(f"[保存] ✓ {filename}")
        return filename
    
    def run(self):
        """执行"""
        import subprocess
        
        self.stats['start_time'] = datetime.now()
        
        self.log("=" * 60)
        self.log("知识星球抓取 - Browser Tool 版")
        self.log("=" * 60)
        self.log(f"[配置] 目标：{self.count} 篇")
        self.log(f"[配置] 输出：{self.output_dir}")
        
        # 1. 导航
        self.log("\n[1/4] 导航...")
        self.navigate(self.LIST_URL)
        
        if not self.target_id:
            self.target_id = '8BDC2C12D33227517F6DEC575498A775'
            self.log(f"[警告] 使用默认 targetId")
        
        # 2. 获取 refs
        self.log("\n[2/4] 获取文章列表...")
        snapshot = self.snapshot(format='aria', limit=800)
        
        refs = []
        if snapshot and 'output' in snapshot:
            refs = self.parse_refs(snapshot['output'])
            self.log(f"[列表] 找到 {len(refs)} 篇")
        
        if not refs:
            refs = ['e68', 'e80', 'e92', 'e104', 'e116'][:self.count]
            self.log(f"[后备] 使用硬编码 refs")
        
        # 3. 抓取
        self.log("\n[3/4] 开始抓取...")
        
        for ref in refs:
            if self.stats['fetched'] >= self.count:
                break
            
            self.log(f"\n[{self.stats['fetched']+1}/{self.count}] ref={ref}")
            
            # 点击 - 直接使用 CLI
            cmd = ['openclaw', 'browser', 'click', ref, '--target-id', self.target_id]
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                clicked = result.returncode == 0
            except:
                clicked = False
            
            if not clicked:
                self.log("[失败] 无法点击")
                self.stats['failed'] += 1
                continue
            
            time.sleep(3)
            
            # 获取详情
            detail = self.snapshot(format='aria', limit=800)
            
            if detail and 'output' in detail:
                content_data = self.parse_content(detail['output'])
                
                if content_data and len(content_data.get('content', '')) > 100:
                    self.save_article(**content_data)
                    self.stats['fetched'] += 1
                    self.progress['captured_titles'].append(content_data['title'])
                    if self.stats['fetched'] % 5 == 0:
                        self.save_progress()
                else:
                    self.log("[失败] 内容太短")
                    self.stats['failed'] += 1
            else:
                self.log("[失败] 无法获取详情")
                self.stats['failed'] += 1
            
            # 返回
            subprocess.run(['openclaw', 'browser', 'press', 'Escape'], timeout=10)
            time.sleep(2)
            self.navigate(self.LIST_URL)
            time.sleep(self.delay)
        
        # 4. 完成
        self.stats['end_time'] = datetime.now()
        self.save_progress()
        
        self.log("\n" + "=" * 60)
        self.log("📊 报告")
        self.log("=" * 60)
        self.log(f"✅ 成功：{self.stats['fetched']}")
        self.log(f"❌ 失败：{self.stats['failed']}")
        self.log(f"📁 输出：{self.output_dir.absolute()}")
        self.log("=" * 60)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=50)
    parser.add_argument('--output', default='./articles')
    parser.add_argument('--delay', type=float, default=3.0)
    args = parser.parse_args()
    
    grabber = ZsxqGrabber(count=args.count, output_dir=args.output, delay=args.delay)
    grabber.run()
