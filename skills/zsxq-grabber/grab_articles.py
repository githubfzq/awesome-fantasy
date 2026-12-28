#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识星球文章全文抓取脚本
使用 OpenClaw browser CLI 批量抓取文章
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
    """知识星球抓取器"""
    
    def __init__(self, args):
        self.count = args.count
        self.from_date = args.from_date
        self.to_date = args.to_date
        self.output_dir = Path(args.output)
        self.resume = args.resume
        self.cookie_file = Path(args.cookie)
        self.delay = args.delay
        self.profile = args.profile
        self.list_url = "https://wx.zsxq.com/digests/15552545485212"
        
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
            'total': 0,
            'fetched': 0,
            'skipped': 0,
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
    
    def run_browser_cmd(self, cmd_args, timeout=60):
        """执行 browser CLI 命令"""
        cmd = ['openclaw', 'browser'] + cmd_args
        
        try:
            self.log(f"[CMD] {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            
            # 输出到日志
            if result.stdout:
                self.log(f"[STDOUT] {result.stdout[:500]}")
            if result.stderr:
                self.log(f"[STDERR] {result.stderr[:500]}")
            
            if result.returncode == 0:
                output = result.stdout.strip()
                # 尝试解析 JSON
                if output.startswith('{') or output.startswith('['):
                    try:
                        return json.loads(output)
                    except:
                        pass
                return {'output': output} if output else {}
            else:
                self.log(f"[错误] 命令失败 (code={result.returncode})")
                return None
        except subprocess.TimeoutExpired:
            self.log("[错误] 命令超时")
            return None
        except Exception as e:
            self.log(f"[错误] {str(e)}")
            return None
    
    def start_browser(self):
        """启动浏览器"""
        self.log("[浏览器] 启动...")
        result = self.run_browser_cmd(['start'])
        time.sleep(3)
        return result
    
    def navigate(self, url):
        """导航到 URL"""
        self.log(f"[导航] {url}")
        result = self.run_browser_cmd(['navigate', url], timeout=120)
        time.sleep(5)
        
        # 从输出中提取 target_id
        if result and 'output' in result:
            match = re.search(r'navigated to (\S+)', result['output'])
            if match:
                self.log(f"[成功] 导航完成")
        
        return result
    
    def get_snapshot(self, format='aria', limit=500):
        """获取页面快照"""
        self.log(f"[快照] 获取 (format={format})...")
        result = self.run_browser_cmd(['snapshot', '--format', format, '--limit', str(limit)], timeout=60)
        return result
    
    def click(self, ref):
        """点击元素"""
        self.log(f"[点击] ref={ref}")
        cmd = ['click', ref]
        if self.target_id:
            cmd.extend(['--target-id', self.target_id])
        result = self.run_browser_cmd(cmd, timeout=30)
        return result is not None
    
    def press_key(self, key):
        """按键"""
        self.log(f"[按键] {key}")
        result = self.run_browser_cmd(['press', key], timeout=10)
        return result is not None
    
    def get_tabs(self):
        """获取标签页列表"""
        self.log("[标签页] 获取列表...")
        result = self.run_browser_cmd(['tabs'], timeout=10)
        return result
    
    def close_tab(self, target_id):
        """关闭标签页"""
        self.log(f"[关闭] target_id={target_id[:16]}...")
        result = self.run_browser_cmd(['close', target_id], timeout=10)
        return result is not None
    
    def get_article_refs(self):
        """获取文章列表的 ref"""
        snapshot = self.get_snapshot(format='aria', limit=800)
        
        if not snapshot or 'output' not in snapshot:
            self.log("[错误] 无法获取快照")
            return []
        
        output = snapshot['output']
        
        # 查找文章项的 ref (格式：generic [ref=eXXX] [cursor=pointer])
        pattern = r'generic \[ref=(e\d+)\] \[cursor=pointer\]:'
        matches = re.findall(pattern, output)
        
        # 过滤：文章 ref 通常在 e60 以上
        refs = []
        for ref in matches:
            ref_num = int(ref[1:])
            if ref_num >= 60:
                refs.append(ref)
        
        # 去重（保持顺序）
        seen = set()
        unique_refs = []
        for ref in refs:
            if ref not in seen:
                seen.add(ref)
                unique_refs.append(ref)
        
        self.log(f"[列表] 找到 {len(unique_refs)} 篇文章")
        return unique_refs[:self.count]
    
    def extract_article_content(self):
        """提取当前页面的文章内容"""
        time.sleep(3)  # 等待加载
        
        snapshot = self.get_snapshot(format='aria', limit=800)
        
        if not snapshot or 'output' not in snapshot:
            return None
        
        output = snapshot['output']
        
        # 检查是否在详情页（详情页通常有"返回"按钮和文章标题）
        if '返回' not in output:
            self.log("[警告] 可能不在文章详情页")
        
        # 提取标题 - 尝试多种模式
        title = '无标题'
        
        # 模式 1: heading 标签
        title_match = re.search(r'heading.*?\[ref=e\d+\]:\s*(.+?)(?=\n|$)', output)
        if title_match:
            title = title_match.group(1).strip()[:100]
        else:
            # 模式 2: 查找第一段较长的文本
            text_matches = re.findall(r'text:\s*(.+?)(?=\n\s*[a-z]+\[|$)', output, re.DOTALL)
            for text in text_matches:
                text = text.strip()
                if 10 < len(text) < 200 and not text.startswith('赞') and not text.startswith('评论'):
                    title = text[:100]
                    break
        
        # 提取正文
        content_parts = []
        
        # 模式 1: paragraph 标签
        paragraphs = re.findall(r'paragraph \[ref=e\d+\]:\s*(.+?)(?=\n\s*[a-z]+\[|$)', output, re.DOTALL)
        for p in paragraphs:
            p = p.strip()
            if len(p) > 50:
                content_parts.append(p)
        
        # 模式 2: text 标签（如果没有 paragraph）
        if not content_parts:
            text_matches = re.findall(r'text:\s*(.+?)(?=\n\s*[a-z]+\[|$)', output, re.DOTALL)
            for text in text_matches:
                text = text.strip()
                if len(text) > 100:
                    content_parts.append(text)
        
        content = '\n\n'.join(content_parts)
        
        # 提取作者和日期（如果有）
        author = ''
        date = ''
        
        author_match = re.search(r'(作者|楼主|博主)[:：]?\s*(\S+)', output)
        if author_match:
            author = author_match.group(2)[:50]
        
        date_match = re.search(r'(\d{4}/\d{2}/\d{2}|\d{4}-\d{2}-\d{2})', output)
        if date_match:
            date = date_match.group(1)
        
        return {
            'title': title,
            'content': content[:15000],
            'author': author,
            'date': date
        }
    
    def go_back_to_list(self):
        """返回列表页"""
        self.log("[返回] 回到列表页...")
        
        # 方法 1: 按 Escape
        self.press_key('Escape')
        time.sleep(2)
        
        # 方法 2: 重新导航（最可靠）
        self.navigate(self.list_url)
        time.sleep(3)
    
    def close_extra_tabs(self):
        """关闭多余标签页"""
        self.log("[清理] 检查标签页...")
        
        tabs_result = self.get_tabs()
        if not tabs_result:
            return
        
        # 解析标签页列表
        output = tabs_result.get('output', '')
        
        # 尝试从输出中提取 tab IDs
        # 格式通常是 JSON 数组或列表
        try:
            # 尝试查找 JSON 数组
            json_match = re.search(r'(\[.*?\])', output, re.DOTALL)
            if json_match:
                tabs = json.loads(json_match.group(1))
                if len(tabs) > 1:
                    # 关闭除第一个外的所有标签页
                    for tab in tabs[1:]:
                        tab_id = tab.get('id', '') if isinstance(tab, dict) else tab
                        if tab_id:
                            self.close_tab(tab_id)
                            time.sleep(0.5)
                    self.log(f"[清理] 关闭了 {len(tabs)-1} 个标签页")
        except Exception as e:
            self.log(f"[清理] 解析失败：{e}")
        
        # 重新导航到列表页
        self.navigate(self.list_url)
        time.sleep(3)
    
    def save_article(self, title, content, author='', date=''):
        """保存文章到文件"""
        # 生成安全文件名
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
        """执行抓取流程"""
        self.stats['start_time'] = datetime.now()
        
        self.log("=" * 60)
        self.log("知识星球全文抓取 - zsxq-grabber v1.1")
        self.log("=" * 60)
        self.log(f"[配置] 目标：{self.count} 篇")
        self.log(f"[配置] 输出：{self.output_dir}")
        self.log(f"[配置] 延迟：{self.delay} 秒")
        self.log(f"[配置] URL: {self.list_url}")
        
        # 1. 启动浏览器
        self.log("\n[步骤 1/5] 启动浏览器...")
        self.start_browser()
        
        # 2. 导航到列表页
        self.log("\n[步骤 2/5] 导航到知识星球...")
        self.navigate(self.list_url)
        
        # 获取 target_id（从 tabs 命令）
        tabs_result = self.get_tabs()
        if tabs_result and 'output' in tabs_result:
            try:
                json_match = re.search(r'(\[.*?\])', tabs_result['output'], re.DOTALL)
                if json_match:
                    tabs = json.loads(json_match.group(1))
                    if tabs and isinstance(tabs[0], dict):
                        self.target_id = tabs[0].get('id', '')
                        self.log(f"[成功] targetId: {self.target_id[:16]}...")
            except Exception as e:
                self.log(f"[警告] 无法解析 target_id: {e}")
        
        if not self.target_id:
            self.log("[警告] 使用默认 target_id")
            self.target_id = '8BDC2C12D33227517F6DEC575498A775'
        
        # 3. 获取文章列表
        self.log("\n[步骤 3/5] 获取文章列表...")
        refs = self.get_article_refs()
        
        if not refs:
            self.log("[错误] 未找到任何文章")
            return
        
        # 4. 开始抓取
        self.log("\n[步骤 4/5] 开始抓取文章...")
        
        for i, ref in enumerate(refs):
            if self.stats['fetched'] >= self.count:
                break
            
            self.log(f"\n[{self.stats['fetched']+1}/{self.count}] 处理 ref={ref}...")
            
            # 点击文章
            if not self.click(ref):
                self.log(f"[失败] 无法点击 ref={ref}")
                self.stats['failed'] += 1
                continue
            
            # 提取内容
            content_data = self.extract_article_content()
            
            if content_data and len(content_data.get('content', '')) > 100:
                # 保存文章
                self.save_article(
                    title=content_data.get('title', '无标题'),
                    content=content_data.get('content', ''),
                    author=content_data.get('author', ''),
                    date=content_data.get('date', '')
                )
                self.stats['fetched'] += 1
                
                # 更新进度
                self.progress['captured_titles'].append(content_data.get('title', ''))
                if self.stats['fetched'] % 5 == 0:
                    self.save_progress()
            else:
                self.log(f"[失败] 内容太短或无法提取")
                self.stats['failed'] += 1
            
            # 返回列表页
            self.go_back_to_list()
            
            # 延迟
            time.sleep(self.delay)
            
            # 每 10 篇清理一次标签页
            if self.stats['fetched'] > 0 and self.stats['fetched'] % 10 == 0:
                self.close_extra_tabs()
        
        # 5. 完成
        self.stats['end_time'] = datetime.now()
        self.save_progress()
        self.print_report()
    
    def print_report(self):
        """打印最终报告"""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        self.log("\n" + "=" * 60)
        self.log("📊 抓取报告")
        self.log("=" * 60)
        self.log(f"开始时间：{self.stats['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.log(f"结束时间：{self.stats['end_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.log(f"总耗时：{duration}")
        self.log(f"\n✅ 成功：{self.stats['fetched']} 篇")
        self.log(f"❌ 失败：{self.stats['failed']} 篇")
        self.log(f"📁 输出目录：{self.output_dir.absolute()}")
        self.log(f"📄 进度文件：{self.progress_file.absolute()}")
        self.log("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description='知识星球文章全文抓取工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 grab_articles.py --count 50              # 抓取 50 篇
  python3 grab_articles.py --count 100 --delay 2   # 抓取 100 篇，延迟 2 秒
  python3 grab_articles.py --resume                # 从上次中断处继续
        """
    )
    parser.add_argument('--count', type=int, default=50, help='抓取文章数量 (默认：50)')
    parser.add_argument('--from-date', dest='from_date', help='起始日期 (YYYY-MM-DD)')
    parser.add_argument('--to-date', dest='to_date', help='结束日期 (YYYY-MM-DD)')
    parser.add_argument('--output', default='./articles', help='输出目录 (默认：./articles)')
    parser.add_argument('--resume', action='store_true', help='从上次中断处继续')
    parser.add_argument('--cookie', default='./cookie.txt', help='Cookie 文件路径')
    parser.add_argument('--delay', type=float, default=3.0, help='每篇文章延迟秒数 (默认：3.0)')
    parser.add_argument('--profile', default='openclaw', help='Browser profile (默认：openclaw)')
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("知识星球抓取工具 v1.1")
    print("=" * 60)
    
    try:
        grabber = ZsxqGrabber(args)
        grabber.run()
        return 0
    except KeyboardInterrupt:
        print("\n[中断] 用户中断抓取")
        grabber.save_progress()
        return 1
    except Exception as e:
        print(f"\n[错误] {str(e)}")
        import traceback
        traceback.print_exc()
        return 2


if __name__ == '__main__':
    sys.exit(main())
