#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知识星球文章全文抓取脚本 - 简化版
直接使用 browser tool，避免 CLI 封装问题
"""

import sys
import json
import time
import argparse
import re
from datetime import datetime
from pathlib import Path


class ZsxqGrabber:
    """知识星球抓取器 - 简化版"""
    
    def __init__(self, args):
        self.count = args.count
        self.output_dir = Path(args.output)
        self.delay = args.delay
        self.profile = args.profile
        
        # 进度文件
        self.progress_file = self.output_dir / 'progress.json'
        self.log_file = self.output_dir / 'grab.log'
        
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
        
        # Browser tool 会话
        self.target_id = None
        self.refs = []  # 存储文章 refs
    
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
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(self.progress, f, ensure_ascii=False, indent=2)
    
    def browser_action(self, action, **kwargs):
        """
        执行 browser 动作
        使用 subprocess 调用 openclaw browser CLI
        """
        import subprocess
        
        cmd = ['openclaw', 'browser', action]
        
        # 添加 profile
        if self.profile:
            cmd.extend(['--browser-profile', self.profile])
        
        # 添加其他参数
        if action == 'navigate' and 'url' in kwargs:
            cmd.append(kwargs.pop('url'))
        elif action == 'click' and 'ref' in kwargs:
            cmd.extend([kwargs.pop('ref')])
        elif action == 'press' and 'key' in kwargs:
            cmd.append(kwargs.pop('key'))
        elif action == 'snapshot':
            if 'refs' in kwargs:
                cmd.extend(['--format', kwargs.pop('refs')])
            if 'limit' in kwargs:
                cmd.extend(['--limit', str(kwargs.pop('limit'))])
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode == 0:
                output = result.stdout.strip()
                if output.startswith('{') or output.startswith('['):
                    try:
                        return json.loads(output)
                    except:
                        pass
                return {'output': output} if output else {}
            else:
                self.log(f"[浏览器错误] {result.stderr[:200]}")
                return None
        except subprocess.TimeoutExpired:
            self.log("[浏览器错误] 命令超时")
            return None
        except Exception as e:
            self.log(f"[浏览器错误] {str(e)}")
            return None
    
    def get_target_id(self):
        """获取当前 tab 的 targetId"""
        import subprocess
        import re
        
        cmd = ['openclaw', 'browser', 'tabs']
        if self.profile:
            cmd.extend(['--browser-profile', self.profile])
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode == 0:
                output = result.stdout.strip()
                # 从文本中提取：找到包含 zsxq.com/digests 的行，然后提取 id
                lines = output.split('\n')
                for i, line in enumerate(lines):
                    if 'zsxq.com/digests' in line or '知识星球' in line:
                        # 下一行应该包含 id
                        if i + 2 < len(lines):
                            id_line = lines[i + 2]
                            match = re.search(r'id:\s*([A-F0-9]{32})', id_line)
                            if match:
                                return match.group(1)
                
                # 备用方案：提取第一个 32 位 hex id
                matches = re.findall(r'id:\s*([A-F0-9]{32})', output)
                if matches:
                    return matches[0]
            return ''
        except Exception as e:
            self.log(f"[获取 targetId 错误] {str(e)}")
            return ''
    
    def start_browser(self):
        """启动浏览器并导航到列表页"""
        self.log("[启动] 启动浏览器...")
        
        # 启动浏览器
        result = self.browser_action('start')
        if not result:
            self.log("[错误] 浏览器启动失败")
            return False
        
        time.sleep(3)
        
        # 导航到列表页
        list_url = "https://wx.zsxq.com/digests/15552545485212"
        self.log(f"[导航] 访问：{list_url}")
        
        result = self.browser_action('navigate', url=list_url)
        if not result:
            self.log("[错误] 导航失败")
            return False
        
        # 等待页面加载
        time.sleep(5)
        
        # 获取 targetId
        self.target_id = self.get_target_id()
        if not self.target_id:
            self.log("[错误] 未获取到 targetId")
            return False
        
        self.log(f"[成功] 页面加载完成 (targetId: {self.target_id[:16]}...)")
        
        # 等待页面稳定
        time.sleep(3)
        
        return True
    
    def get_article_refs(self):
        """获取文章列表的 ref"""
        self.log("[列表] 获取文章列表...")
        
        # 使用 snapshot 获取页面结构 (AI format 包含 refs)
        result = self.browser_action('snapshot')  # 默认是 AI format
        
        if not result or 'output' not in result:
            self.log("[错误] 无法获取快照")
            return []
        
        output = result['output']
        
        # 提取文章 ref
        # 查找 cursor=pointer 且有内容的元素（文章卡片）
        refs = []
        
        import re
        # 查找所有带 cursor=pointer 的 generic 元素
        pattern = r'generic \[ref=(e\d+)\] \[cursor=pointer\]'
        matches = re.findall(pattern, output)
        
        # 过滤：跳过太小的 ref（导航元素）和太大的 ref（内部元素）
        # 从之前的快照看，文章 ref 在 e68-e425 范围
        for ref in matches:
            try:
                num = int(ref[1:])  # e68 -> 68
                # 文章卡片通常在 e60-e500 之间
                if 60 <= num <= 500:
                    refs.append(ref)
            except:
                pass
        
        # 限制数量
        self.refs = refs[:self.count]
        
        self.log(f"[列表] 找到 {len(self.refs)} 篇文章 (refs: {self.refs[:5]}...)")
        return self.refs
    
    def click_article(self, ref):
        """点击文章"""
        self.log(f"[点击] ref={ref}")
        
        # 使用 click 命令
        result = self.browser_action('click', ref=ref)
        
        if result:
            # 等待页面加载
            time.sleep(5)
            return True
        
        return False
    
    def extract_content(self):
        """提取文章内容"""
        self.log("[提取] 获取正文...")
        
        # 获取当前页面快照 (AI format)
        result = self.browser_action('snapshot')
        
        if not result or 'output' not in result:
            return None
        
        output = result['output']
        
        import re
        
        # 检查是否在文章页面（文章页面会有 "返回" 按钮和具体内容）
        # 列表页会有 "精华主题" 等字样
        if '精华主题' in output or '搜索精华主题' in output:
            self.log("[错误] 仍在列表页，未进入文章")
            return None
        
        # 提取标题 - 尝试多种方式
        title = '无标题'
        
        # 方法 1: 查找第一个 heading
        title_match = re.search(r'heading.*?\[ref=e\d+\]:\s*(.+?)(?=\n|$)', output)
        if title_match:
            title = title_match.group(1).strip()
        else:
            # 方法 2: 查找 large text at the beginning
            lines = output.split('\n')
            for line in lines[:50]:  # 在前 50 行查找
                if 'text:' in line and len(line.strip()) > 20 and len(line.strip()) < 200:
                    # 跳过太短或包含 ref 的行
                    if '[ref=' not in line and 'generic' not in line:
                        title = line.split('text:')[-1].strip()
                        break
        
        # 提取正文
        content_parts = []
        
        # 查找所有 text 元素（排除太短的）
        texts = re.findall(r'text:\s*(.+?)(?=\n\s*(?:text:|generic|heading|paragraph|$))', output, re.DOTALL)
        for text in texts:
            text = text.strip()
            # 过滤掉包含 ref 标记的（这些是 UI 元素）
            if '[ref=' in text or len(text) < 30:
                continue
            # 过滤掉明显的 UI 文本
            if text in ['赞', '评论', '分享', '收藏', '返回', '管理后台', '榜单']:
                continue
            content_parts.append(text)
        
        content = '\n\n'.join(content_parts)
        
        # 如果没有提取到内容，尝试获取所有较长的文本
        if not content:
            all_text = re.findall(r'text:\s*(.+?)(?=\n)', output)
            long_texts = [t.strip() for t in all_text if len(t.strip()) > 50 and '[ref=' not in t]
            content = '\n'.join(long_texts)
        
        if content and len(content) > 100:
            self.log(f"[提取] ✓ {len(content)} 字")
            return {'title': title, 'content': content[:15000]}
        
        self.log("[提取] 未获取到内容")
        return None
    
    def go_back(self):
        """返回列表页"""
        self.log("[返回] 回到列表页...")
        
        # 方法 1: 按 Escape
        self.browser_action('press', key='Escape')
        time.sleep(2)
        
        # 方法 2: 重新导航（最可靠）
        list_url = "https://wx.zsxq.com/digests/15552545485212"
        result = self.browser_action('navigate', url=list_url)
        
        if result:
            time.sleep(5)  # 等待页面完全加载
            # 重新获取 targetId
            self.target_id = self.get_target_id()
            self.log("[返回] ✓")
            return True
        
        return False
    
    def save_article(self, title, content, index):
        """保存文章"""
        # 生成安全文件名
        safe_title = title[:30].replace('/', '_').replace('\\', '_').replace(':', '_')
        safe_title = ''.join(c for c in safe_title if c.isalnum() or c in ' _-')
        
        # 获取日期（从标题或当前日期）
        import re
        date_match = re.search(r'(\d{4}/\d{2}/\d{2})', content[:500])
        date = date_match.group(1).replace('/', '-') if date_match else datetime.now().strftime('%Y-%m-%d')
        
        filename = f"{index:03d}-{date}_{safe_title}.md"
        filepath = self.output_dir / filename
        
        md_content = f"""# {title}

**作者**: 未知
**日期**: {date}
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
        self.log("知识星球全文抓取 - 简化版")
        self.log("=" * 60)
        self.log(f"[配置] 目标数量：{self.count} 篇")
        self.log(f"[配置] 输出目录：{self.output_dir}")
        self.log(f"[配置] 延迟：{self.delay} 秒")
        
        # 启动浏览器
        if not self.start_browser():
            return
        
        # 获取文章 refs
        refs = self.get_article_refs()
        
        if not refs:
            self.log("[错误] 未找到文章")
            return
        
        # 开始抓取
        self.log("\n[抓取] 开始获取全文...")
        
        fetched_count = 0
        while fetched_count < self.count and len(self.refs) > 0:
            # 每次从列表页获取最新的 refs
            if fetched_count > 0:
                self.refs = self.get_article_refs()
                if not self.refs:
                    self.log("[错误] 无法重新获取文章列表")
                    break
            
            for i, ref in enumerate(self.refs):
                if fetched_count >= self.count:
                    break
                
                self.log(f"\n[{fetched_count+1}/{self.count}] 处理文章...")
                
                # 点击文章
                if not self.click_article(ref):
                    self.log(f"[失败] 无法点击 ref={ref}")
                    self.stats['failed'] += 1
                    continue
                
                # 提取内容
                content_data = self.extract_content()
                
                if content_data and content_data.get('content') and len(content_data['content']) > 100:
                    # 检查是否已处理
                    if content_data['title'] in self.processed_titles:
                        self.log(f"[跳过] 已处理：{content_data['title'][:30]}...")
                        self.stats['skipped'] += 1
                    else:
                        # 保存文章
                        self.save_article(
                            title=content_data['title'],
                            content=content_data['content'],
                            index=fetched_count + 1
                        )
                        fetched_count += 1
                        self.stats['fetched'] += 1
                        
                        # 更新进度
                        self.processed_titles.add(content_data['title'])
                        self.progress['captured_titles'].append(content_data['title'])
                        
                        # 每 5 篇保存一次
                        if fetched_count % 5 == 0:
                            self.save_progress()
                else:
                    self.log(f"[失败] 未获取到有效内容")
                    self.stats['failed'] += 1
                
                # 返回
                self.go_back()
                time.sleep(self.delay)
        
        self.stats['end_time'] = datetime.now()
        self.save_progress()
        self.print_report()
    
    def print_report(self):
        """打印报告"""
        duration = self.stats['end_time'] - self.stats['start_time']
        
        self.log("\n" + "=" * 60)
        self.log("抓取报告")
        self.log("=" * 60)
        self.log(f"开始：{self.stats['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.log(f"结束：{self.stats['end_time'].strftime('%Y-%m-%d %H:%M:%S')}")
        self.log(f"耗时：{duration}")
        self.log(f"\n成功：{self.stats['fetched']} 篇")
        self.log(f"跳过：{self.stats['skipped']} 篇")
        self.log(f"失败：{self.stats['failed']} 篇")
        self.log(f"总计：{len(self.refs)} 篇")
        self.log("=" * 60)


def main():
    parser = argparse.ArgumentParser(description='知识星球文章全文抓取工具（简化版）')
    parser.add_argument('--count', type=int, default=20, help='抓取文章数量')
    parser.add_argument('--output', default='./articles', help='输出目录')
    parser.add_argument('--delay', type=float, default=3.0, help='每篇文章延迟 (秒)')
    parser.add_argument('--profile', default='openclaw', help='Browser profile')
    
    args = parser.parse_args()
    
    try:
        grabber = ZsxqGrabber(args)
        grabber.run()
        return 0
    except KeyboardInterrupt:
        print("\n[中断] 用户中断")
        return 1
    except Exception as e:
        print(f"\n[错误] {str(e)}")
        import traceback
        traceback.print_exc()
        return 2


if __name__ == '__main__':
    sys.exit(main())
