#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识星球文章全文抓取脚本 - 修复版 v2.0
整合所有修复，提供多种抓取策略
"""

import os
import sys
import json
import time
import argparse
import subprocess
import re
from datetime import datetime
from pathlib import Path

# 配置
LIST_URL = "https://wx.zsxq.com/digests/15552545485212"
OUTPUT_DIR = Path('./articles')
PROGRESS_FILE = 'progress.json'
LOG_FILE = 'grab.log'


class ZsxqGrabber:
    """知识星球抓取器 v2.0"""
    
    def __init__(self, count=50, delay=3.0, mode='auto'):
        self.count = count
        self.delay = delay
        self.mode = mode
        self.output_dir = OUTPUT_DIR
        self.progress_file = self.output_dir / PROGRESS_FILE
        self.log_file = self.output_dir / LOG_FILE
        
        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载进度
        self.progress = self.load_progress()
        self.processed_titles = set(self.progress.get('captured_titles', []))
        
        # 统计
        self.stats = {
            'total': 0,
            'fetched': 0,
            'failed': 0,
            'start_time': None,
            'end_time': None
        }
        
        # target_id
        self.target_id = '8BDC2C12D33227517F6DEC575498A775'
    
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
            try:
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return {
            'last_article_date': '',
            'total_captured': 0,
            'status': 'idle',
            'last_updated': '',
            'captured_titles': []
        }
    
    def save_progress(self):
        """保存进度"""
        self.progress['last_updated'] = datetime.now().isoformat()
        self.progress['status'] = 'running'
        self.progress['total_captured'] = self.stats['fetched']
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(self.progress, f, ensure_ascii=False, indent=2)
    
    def run_cmd(self, args, timeout=60):
        """运行命令"""
        cmd = ['openclaw', 'browser'] + args
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            output = result.stdout.strip()
            
            # 尝试解析 JSON
            if output.startswith('{') or output.startswith('['):
                try:
                    return json.loads(output)
                except:
                    pass
            
            return {'output': output} if output else {}
        except subprocess.TimeoutExpired:
            self.log(f"[超时] 命令超时: {' '.join(args)}")
            return None
        except Exception as e:
            self.log(f"[错误] 命令异常: {str(e)}")
            return None
    
    def navigate(self, url):
        """导航"""
        self.log(f"[导航] {url}")
        result = self.run_cmd(['navigate', url], timeout=120)
        time.sleep(3)
        return result
    
    def get_snapshot(self, format='aria', limit=500):
        """获取快照"""
        result = self.run_cmd(['snapshot', '--format', format, '--limit', str(limit)], timeout=60)
        return result
    
    def parse_refs(self, snapshot_text):
        """解析文章 refs"""
        if not snapshot_text:
            return []
        
        # 查找 generic [ref=eXXX] [cursor=pointer]
        pattern = r'generic \[ref=(e\d+)\] \[cursor=pointer\]:'
        matches = re.findall(pattern, snapshot_text)
        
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
    
    def parse_content(self, snapshot_text):
        """解析文章内容"""
        if not snapshot_text:
            return None
        
        # 标题
        title = '无标题'
        match = re.search(r'heading.*?\[ref=e\d+\]:\s*(.+?)(?=\n|$)', snapshot_text)
        if match:
            title = match.group(1).strip()[:100]
        
        # 正文
        parts = []
        paragraphs = re.findall(r'paragraph \[ref=e\d+\]:\s*(.+?)(?=\n\s*[a-z]+\[|$)', snapshot_text, re.DOTALL)
        for p in paragraphs:
            if len(p.strip()) > 50:
                parts.append(p.strip())
        
        if not parts:
            texts = re.findall(r'text:\s*(.+?)(?=\n\s*[a-z]+\[|$)', snapshot_text, re.DOTALL)
            for t in texts:
                if len(t.strip()) > 100:
                    parts.append(t.strip())
        
        content = '\n\n'.join(parts)
        
        # 作者/日期
        author = ''
        date = ''
        author_match = re.search(r'(作者 | 楼主)[:：]?\s*(\S+)', snapshot_text)
        if author_match:
            author = author_match.group(2)[:50]
        date_match = re.search(r'(\d{4}/\d{2}/\d{2})', snapshot_text)
        if date_match:
            date = date_match.group(1)
        
        return {
            'title': title,
            'content': content[:15000],
            'author': author,
            'date': date
        }
    
    def save_article(self, title, content, author='', date=''):
        """保存文章"""
        safe_title = re.sub(r'[^\w\s\u4e00-\u9fff_-]', '', title[:30]).strip()
        if not safe_title:
            safe_title = 'article'
        
        filename = f"{self.stats['fetched']+1:03d}-{date or 'nodate'}_{safe_title}.md"
        filepath = self.output_dir / filename
        
        md = f"""# {title}

**作者**: {author or '未知'}
**日期**: {date or '未知'}
**抓取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

{content}

---

*本文由 zsxq-grabber v2.0 自动抓取*
"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(md)
        
        self.log(f"[保存] ✓ {filename}")
        return filename
    
    def go_back(self):
        """返回列表页"""
        # 按 Escape
        self.run_cmd(['press', 'Escape'], timeout=10)
        time.sleep(2)
        # 重新导航
        self.navigate(LIST_URL)
        time.sleep(3)
    
    def run_auto_mode(self):
        """自动模式 - 尝试多种方法"""
        self.log("\n[模式] 自动抓取模式")
        
        # 1. 导航
        self.navigate(LIST_URL)
        
        # 2. 获取 refs
        snapshot = self.get_snapshot(format='aria', limit=800)
        
        refs = []
        if snapshot and 'output' in snapshot:
            refs = self.parse_refs(snapshot['output'])
            self.log(f"[列表] 找到 {len(refs)} 篇文章")
        
        if not refs:
            self.log("[警告] 未找到 refs，使用硬编码列表")
            refs = [
                'e68', 'e80', 'e92', 'e104', 'e116',
                'e128', 'e140', 'e152', 'e164', 'e176',
                'e188', 'e200', 'e212', 'e224', 'e236'
            ][:self.count]
        
        # 3. 抓取
        for i, ref in enumerate(refs):
            if self.stats['fetched'] >= self.count:
                break
            
            self.log(f"\n[{self.stats['fetched']+1}/{self.count}] 处理 ref={ref}")
            
            # 点击
            cmd = ['openclaw', 'browser', 'click', ref, '--target-id', self.target_id]
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                clicked = result.returncode == 0
            except:
                clicked = False
            
            if not clicked:
                self.log("[失败] 点击失败")
                self.stats['failed'] += 1
                continue
            
            time.sleep(3)
            
            # 获取详情
            detail = self.get_snapshot(format='aria', limit=800)
            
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
            self.go_back()
            time.sleep(self.delay)
    
    def print_report(self):
        """打印报告"""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        self.log("\n" + "=" * 60)
        self.log("📊 抓取报告")
        self.log("=" * 60)
        self.log(f"开始：{self.stats['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.log(f"结束：{self.stats['end_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.log(f"耗时：{duration}")
        self.log(f"\n✅ 成功：{self.stats['fetched']} 篇")
        self.log(f"❌ 失败：{self.stats['failed']} 篇")
        self.log(f"📁 输出：{self.output_dir.absolute()}")
        self.log("=" * 60)
    
    def run(self):
        """执行抓取"""
        self.stats['start_time'] = datetime.now()
        
        self.log("=" * 60)
        self.log("知识星球抓取工具 v2.0")
        self.log("=" * 60)
        self.log(f"[配置] 模式：{self.mode}")
        self.log(f"[配置] 目标：{self.count} 篇")
        self.log(f"[配置] 输出：{self.output_dir}")
        self.log(f"[配置] 延迟：{self.delay} 秒")
        
        try:
            if self.mode == 'auto':
                self.run_auto_mode()
            else:
                self.log(f"[错误] 不支持的模式: {self.mode}")
                return
        
        except KeyboardInterrupt:
            self.log("\n[中断] 用户中断")
        except Exception as e:
            self.log(f"[错误] {str(e)}")
            import traceback
            traceback.print_exc()
        
        self.stats['end_time'] = datetime.now()
        self.save_progress()
        self.print_report()


def main():
    parser = argparse.ArgumentParser(
        description='知识星球文章抓取工具 v2.0',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 grab_articles_v2.py --count 50              # 抓取 50 篇
  python3 grab_articles_v2.py --count 100 --delay 2   # 延迟 2 秒
  python3 grab_articles_v2.py --resume                # 断点续传
        """
    )
    parser.add_argument('--count', type=int, default=50, help='抓取数量 (默认: 50)')
    parser.add_argument('--delay', type=float, default=3.0, help='延迟秒数 (默认: 3.0)')
    parser.add_argument('--mode', default='auto', choices=['auto'], help='抓取模式')
    
    args = parser.parse_args()
    
    grabber = ZsxqGrabber(count=args.count, delay=args.delay, mode=args.mode)
    grabber.run()


if __name__ == '__main__':
    sys.exit(main())