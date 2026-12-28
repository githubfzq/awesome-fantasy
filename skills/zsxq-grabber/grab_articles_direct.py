#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识星球文章全文抓取脚本 - 直接调用版
通过 subprocess 调用 openclaw 命令，但使用更可靠的方式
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


class ZsxqGrabber:
    """知识星球抓取器 - 直接调用版"""
    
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
        self.processed_titles = set(self.progress.get('captured_titles', []))
        
        # 统计
        self.stats = {
            'fetched': 0,
            'failed': 0,
            'start_time': None,
            'end_time': None
        }
        
        # 当前 target_id
        self.target_id = None
    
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
    
    def run_cmd(self, args, timeout=60, check_output=True):
        """运行命令并返回输出"""
        cmd = ['openclaw'] + args
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            
            output = result.stdout.strip()
            stderr = result.stderr.strip()
            
            # 记录到日志
            if output:
                self.log(f"[OUT] {output[:300]}...")
            if stderr and 'Registered' not in stderr:
                self.log(f"[ERR] {stderr[:300]}...")
            
            # 检查是否成功
            if result.returncode != 0:
                if check_output:
                    self.log(f"[错误] 命令失败 (code={result.returncode})")
                return None
            
            # 尝试解析 JSON
            if output.startswith('{') or output.startswith('['):
                try:
                    return json.loads(output)
                except:
                    pass
            
            return {'output': output} if output else {}
            
        except subprocess.TimeoutExpired:
            self.log("[错误] 命令超时")
            return None
        except Exception as e:
            self.log(f"[错误] {str(e)}")
            return None
    
    def navigate(self, url):
        """导航到 URL"""
        self.log(f"[导航] {url}")
        result = self.run_cmd(['browser', 'navigate', url], timeout=120)
        time.sleep(5)
        
        if result:
            # 尝试提取 target_id
            output = result.get('output', '')
            if 'navigated to' in output:
                self.log("[成功] 导航完成")
        
        return result
    
    def snapshot(self, format='aria', limit=500):
        """获取快照"""
        self.log(f"[快照] format={format}, limit={limit}")
        result = self.run_cmd(['browser', 'snapshot', '--format', format, '--limit', str(limit)], timeout=60)
        return result
    
    def click(self, ref, target_id=None):
        """点击元素"""
        self.log(f"[点击] ref={ref}")
        cmd = ['browser', 'click', ref]
        if target_id:
            cmd.extend(['--target-id', target_id])
        result = self.run_cmd(cmd, timeout=30)
        return result is not None
    
    def press(self, key):
        """按键"""
        self.log(f"[按键] {key}")
        result = self.run_cmd(['browser', 'press', key], timeout=10)
        return result is not None
    
    def tabs(self):
        """获取标签页"""
        self.log("[标签页] 获取列表")
        result = self.run_cmd(['browser', 'tabs'], timeout=10)
        return result
    
    def close(self, target_id):
        """关闭标签页"""
        self.log(f"[关闭] {target_id[:16]}...")
        result = self.run_cmd(['browser', 'close', target_id], timeout=10)
        return result is not None
    
    def parse_refs_from_snapshot(self, snapshot_output):
        """从快照输出中解析文章 refs"""
        if not snapshot_output:
            return []
        
        # 查找所有 generic [ref=eXXX] [cursor=pointer]: 模式
        # 格式：- generic [ref=e68] [cursor=pointer]:
        pattern = r'generic \[ref=(e\d+)\] \[cursor=pointer\]:'
        matches = re.findall(pattern, snapshot_output)
        
        # 过滤：文章 ref 通常在 e60 以上
        refs = []
        for ref in matches:
            try:
                ref_num = int(ref[1:])
                if ref_num >= 60:
                    refs.append(ref)
            except:
                pass
        
        # 去重
        seen = set()
        unique_refs = []
        for ref in refs:
            if ref not in seen:
                seen.add(ref)
                unique_refs.append(ref)
        
        return unique_refs
    
    def parse_content_from_snapshot(self, snapshot_output):
        """从快照中解析文章内容"""
        if not snapshot_output:
            return None
        
        # 提取标题
        title = '无标题'
        
        # 尝试查找 heading
        heading_match = re.search(r'heading.*?\[ref=e\d+\]:\s*(.+?)(?=\n|$)', snapshot_output)
        if heading_match:
            title = heading_match.group(1).strip()[:100]
        else:
            # 查找较长的文本作为标题
            text_matches = re.findall(r'text:\s*(.+?)(?=\n\s*[a-z]+\[|$)', snapshot_output, re.DOTALL)
            for text in text_matches:
                text = text.strip()
                if 10 < len(text) < 200 and '赞' not in text[:5] and '评论' not in text[:5]:
                    title = text[:100]
                    break
        
        # 提取正文
        content_parts = []
        
        # paragraph 标签
        paragraphs = re.findall(r'paragraph \[ref=e\d+\]:\s*(.+?)(?=\n\s*[a-z]+\[|$)', snapshot_output, re.DOTALL)
        for p in paragraphs:
            p = p.strip()
            if len(p) > 50:
                content_parts.append(p)
        
        # 如果没有 paragraph，尝试 text
        if not content_parts:
            text_matches = re.findall(r'text:\s*(.+?)(?=\n\s*[a-z]+\[|$)', snapshot_output, re.DOTALL)
            for text in text_matches:
                text = text.strip()
                if len(text) > 100:
                    content_parts.append(text)
        
        content = '\n\n'.join(content_parts)
        
        # 提取作者和日期
        author = ''
        date = ''
        
        author_match = re.search(r'(作者 | 楼主 | 博主)[:：]?\s*(\S+)', snapshot_output)
        if author_match:
            author = author_match.group(2)[:50]
        
        date_match = re.search(r'(\d{4}/\d{2}/\d{2}|\d{4}-\d{2}-\d{2})', snapshot_output)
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
        safe_title = title[:30]
        safe_title = re.sub(r'[^\w\s\u4e00-\u9fff_-]', '', safe_title)
        safe_title = safe_title.replace(' ', '_').strip('_')
        
        if not safe_title:
            safe_title = 'untitled'
        
        filename = f"{self.stats['fetched']+1:03d}-{date or 'nodate'}_{safe_title}.md"
        filepath = self.output_dir / filename
        
        md_content = f"""# {title}

**作者**: {author or '未知'}
**日期**: {date or '未知'}
**抓取时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

{content}

---

*本文由 zsxq-grabber 自动抓取*
"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(md_content)
        
        self.log(f"[保存] ✓ {filename}")
        return filename
    
    def run(self):
        """执行抓取"""
        self.stats['start_time'] = datetime.now()
        
        self.log("=" * 60)
        self.log("知识星球全文抓取 - 直接调用版")
        self.log("=" * 60)
        self.log(f"[配置] 目标：{self.count} 篇")
        self.log(f"[配置] 输出：{self.output_dir}")
        self.log(f"[配置] 延迟：{self.delay} 秒")
        
        # 1. 导航
        self.log("\n[1/4] 导航到知识星球...")
        self.navigate(self.LIST_URL)
        
        # 获取 target_id
        tabs_result = self.tabs()
        if tabs_result and 'output' in tabs_result:
            try:
                # 尝试解析 JSON
                output = tabs_result['output']
                json_match = re.search(r'(\[.*?\])', output, re.DOTALL)
                if json_match:
                    tabs = json.loads(json_match.group(1))
                    if tabs and isinstance(tabs[0], dict):
                        self.target_id = tabs[0].get('id', '')
                        self.log(f"[成功] targetId: {self.target_id[:16]}...")
            except Exception as e:
                self.log(f"[警告] 无法解析 target_id: {e}")
        
        if not self.target_id:
            self.target_id = '8BDC2C12D33227517F6DEC575498A775'
            self.log(f"[警告] 使用默认 target_id: {self.target_id[:16]}...")
        
        # 2. 获取文章 refs
        self.log("\n[2/4] 获取文章列表...")
        snapshot_result = self.snapshot(format='aria', limit=800)
        
        if not snapshot_result or 'output' not in snapshot_result:
            self.log("[错误] 无法获取快照")
            return
        
        refs = self.parse_refs_from_snapshot(snapshot_result['output'])
        self.log(f"[列表] 找到 {len(refs)} 篇文章")
        
        if not refs:
            self.log("[错误] 未找到任何文章")
            # 使用硬编码的 refs 作为后备
            refs = ['e68', 'e80', 'e92', 'e104', 'e116', 'e128', 'e140', 'e152', 'e164', 'e176'][:self.count]
            self.log(f"[后备] 使用硬编码 refs: {refs}")
        
        # 3. 开始抓取
        self.log("\n[3/4] 开始抓取...")
        
        for i, ref in enumerate(refs):
            if self.stats['fetched'] >= self.count:
                break
            
            self.log(f"\n[{self.stats['fetched']+1}/{self.count}] ref={ref}")
            
            # 点击
            if not self.click(ref, self.target_id):
                self.log("[失败] 无法点击")
                self.stats['failed'] += 1
                continue
            
            # 等待加载
            time.sleep(3)
            
            # 获取详情快照
            detail_snapshot = self.snapshot(format='aria', limit=800)
            
            if detail_snapshot and 'output' in detail_snapshot:
                content_data = self.parse_content_from_snapshot(detail_snapshot['output'])
                
                if content_data and len(content_data.get('content', '')) > 100:
                    self.save_article(
                        title=content_data['title'],
                        content=content_data['content'],
                        author=content_data['author'],
                        date=content_data['date']
                    )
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
            self.log("[返回] 回到列表...")
            self.press('Escape')
            time.sleep(2)
            self.navigate(self.LIST_URL)
            time.sleep(3)
            
            # 延迟
            time.sleep(self.delay)
        
        # 4. 完成
        self.stats['end_time'] = datetime.now()
        self.save_progress()
        self.print_report()
    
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


def main():
    parser = argparse.ArgumentParser(description='知识星球文章抓取工具')
    parser.add_argument('--count', type=int, default=50, help='抓取数量')
    parser.add_argument('--output', default='./articles', help='输出目录')
    parser.add_argument('--delay', type=float, default=3.0, help='延迟秒数')
    
    args = parser.parse_args()
    
    grabber = ZsxqGrabber(count=args.count, output_dir=args.output, delay=args.delay)
    grabber.run()


if __name__ == '__main__':
    main()
