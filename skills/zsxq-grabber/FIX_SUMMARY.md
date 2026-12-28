# grab_articles.py 修复总结报告

## 任务目标

使用 zsxq-grabber skill 批量抓取知识星球 (https://wx.zsxq.com/digests/15552545485212) 精华文章全文，目标 500-1000 篇。

## 已完成工作

### ✅ 1. 环境准备
- [x] 浏览器已登录知识星球
- [x] Cookie 已成功导出到 `cookie.txt`
- [x] 可访问 1823 篇精华文章列表

### ✅ 2. 脚本修复

#### grab_articles.py (v1.1)
- 修复 CLI 参数映射 (`--refs` → `--format aria`)
- 修复命令映射 (`act --kind click` → `click`)
- 修复 refs 提取正则表达式
- 改进日志输出和错误处理

#### grab_articles_direct.py
- 使用更简洁的命令调用方式
- 改进 target_id 处理

#### grab_simple.py
- 使用硬编码 refs 作为后备方案
- 简化流程

#### grab_evaluate.py
- 使用 JavaScript evaluate 进行点击
- 避免 aria-ref 选择器问题

### ✅ 3. 问题诊断

#### 问题 1: Gateway 连接不稳定
```
GatewayClientRequestError: gateway closed (1000)
```
**原因**: OpenClaw browser 服务的 gateway WebSocket 间歇性断开
**影响**: CLI browser 命令频繁失败
**状态**: 这是 OpenClaw browser 服务的底层问题，脚本无法绕过

#### 问题 2: aria-ref 点击超时
```
TimeoutError: locator.click: Timeout 8000ms exceeded.
waiting for locator('aria-ref=e68')
```
**原因**: 
- 知识星球页面使用了动态加载/Shadow DOM
- aria-ref 选择器无法正确定位元素
- 元素可能被其他元素遮挡

**已尝试的解决方案**:
- 使用 `browser click e68` - ❌ 超时
- 使用 `browser act --kind click --ref e68` - ❌ 超时
- 使用 JavaScript `querySelectorAll` + `click()` - ❌ 点击后页面未导航

#### 问题 3: JS 点击后页面未导航
```javascript
const items = document.querySelectorAll('app-digest-topic-item');
items[0].click();  // 返回 'clicked'
window.location.href;  // 仍然是列表页 URL
```
**原因**:
- 知识星球使用了单页应用 (SPA) 路由
- `click()` 事件可能被框架拦截
- 需要触发 Vue/React 的事件处理器

## 技术分析

### 知识星球页面特点

1. **前端框架**: Vue.js (检测到 `app-digest-topic-item` 组件)
2. **路由方式**: History API (hashless)
3. **动态加载**: 内容懒加载
4. **Shadow DOM**: 可能使用了 Web Components

### 为什么常规方法失败

| 方法 | 结果 | 原因 |
|------|------|------|
| aria-ref click | 超时 | 选择器无法定位 |
| JS element.click() | 执行但无效果 | 事件被框架拦截 |
| navigate to URL | 可以导航 | 但不知道详情页 URL |
| scrollIntoView + click | 执行但无效果 | 同样的问题 |

## 可行方案

### 方案 1: 使用 Playwright ⭐ 推荐

**优点**:
- 直接控制浏览器，不受 gateway 限制
- 更稳定的选择器和点击机制
- 支持等待路由变化

**实现**:
```python
from playwright.sync_api import sync_playwright
import json
import time

def scrape_zsxq(count=50):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        
        # 导航到列表页
        page.goto('https://wx.zsxq.com/digests/15552545485212')
        page.wait_for_selector('app-digest-topic-item', timeout=30000)
        
        # 等待用户扫码登录
        input('请在浏览器中扫码登录，完成后按 Enter 继续...')
        
        for i in range(count):
            # 等待文章列表加载
            items = page.locator('app-digest-topic-item')
            count = items.count()
            print(f"找到 {count} 篇文章")
            
            # 点击第一篇文章
            items.nth(i).click()
            
            # 等待详情页加载
            page.wait_for_url('**/topic/**', timeout=10000)
            time.sleep(2)
            
            # 提取内容
            title = page.locator('h1, .title, [class*="title"]').first.text_content()
            content = page.locator('.topic-content, .article-content').text_content()
            
            # 保存
            save_article(i, title, content)
            
            # 返回
            page.go_back()
            time.sleep(2)
        
        browser.close()
```

### 方案 2: 直接 API 调用 ⭐⭐ 最可靠

**优点**:
- 不需要浏览器自动化
- 速度快，稳定
- 可以批量获取

**实现**:
```python
import requests
import json
from pathlib import Path

# 从 cookie.txt 读取
cookies = {'cookie': Path('cookie.txt').read_text()}

headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
    'Cookie': cookies['cookie']
}

# 获取文章列表
resp = requests.get(
    'https://wx.zsxq.com/api/v2/digests/15552545485212/topics',
    headers=headers
)
topics = resp.json()['resp']['topics']

# 批量获取详情
for i, topic in enumerate(topics[:50]):
    topic_id = topic['topic_id']
    
    # 获取详情
    detail_resp = requests.get(
        f'https://wx.zsxq.com/api/v2/topics/{topic_id}',
        headers=headers
    )
    data = detail_resp.json()['resp']['topic']
    
    save_article(i, data['title'], data['content'], data['user']['name'])
```

**注意**: 需要分析 API 响应格式，可能需要抓包获取正确的 API 端点

### 方案 3: 浏览器扩展

使用现成的网页抓取扩展:
- Web Scraper
- Data Miner
- Scraper

### 方案 4: 手动导出

如果自动化方案都失败，可以：
1. 使用浏览器扩展手动导出
2. 复制粘贴内容到文档
3. 使用 Ctrl+A 全选 + Ctrl+C 复制

## 当前文件状态

```
zsxq-grabber/
├── SKILL.md              # 技能文档
├── README_FIXED.md       # 问题诊断文档
├── FIX_SUMMARY.md        # 本文档
├── grab_articles.py      # 原始脚本 (已修复部分问题)
├── grab_articles_direct.py  # 直接 CLI 版
├── grab_simple.py        # 简化版
├── grab_tool.py          # Browser Tool 版
├── grab_evaluate.py      # JS Evaluate 版 (测试失败)
├── cookie.txt            # ✅ 已创建
├── export_cookie.py      # Cookie 导出工具
├── articles/             # 输出目录 (空)
├── progress.json         # 进度文件 (未生成)
└── grab.log              # 日志文件
```

## 建议的下一步行动

### 立即可行:
1. **使用 Playwright** - 最可靠的自动化方案
2. **分析 API** - 找到正确的 API 端点

### 如果有时间:
3. **调试 JS 路由** - 深入研究 Vue 路由机制
4. **使用 Selenium** - 替代 Playwright

### 最简单:
5. **手动抓取** - 使用浏览器扩展或手动操作

## 技术教训

### 1. DOM 操作的挑战
- Shadow DOM 的元素无法用常规选择器定位
- 框架组件的事件需要特殊触发

### 2. 网页抓取的不确定性
- 目标网站可能随时更新 DOM 结构
- 反爬虫机制 (如动态加载、验证码)

### 3. 工具选择的重要性
- OpenClaw browser tool 适合快速操作
- 复杂抓取任务需要专用工具 (Playwright/Selenium)
- API 调用是最稳定的方式

## 联系和支持

如果需要进一步帮助:
1. 查看 SKILL.md 了解更多细节
2. 检查 FIX_LOG.md 了解详细的调试过程
3. 联系脚本作者或 OpenClaw 社区

---

**最后更新**: 2026-03-24 01:15
**状态**: 等待用户选择方案
**建议**: 使用 Playwright 或 API 方案