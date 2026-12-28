---
name: zsxq-grabber
description: 知识星球文章全文批量抓取工具，支持登录状态保持、批量抓取、进度保存
metadata: {"clawhub":{"emoji":"🪐","requires":{"commands":["openclaw"]},"homepage":"https://github.com/clawd/skills"}}
---

# 知识星球抓取 Skill (zsxq-grabber)

使用 OpenClaw browser 工具批量抓取知识星球文章全文。

## 核心能力

- ✅ 使用 openclaw browser 工具操作已登录的浏览器
- ✅ 批量抓取文章全文（标题、作者、日期、正文）
- ✅ 自动保存进度，支持中断恢复
- ✅ 输出 Markdown 格式文章
- ✅ 支持 cookie 导出和复用
- ✅ **自动清理标签页** - 每 10 篇自动关闭多余页面，避免积累
- ✅ **智能返回机制** - Escape + Back + Navigate 三重保障

## 前置条件

1. **已登录知识星球**
   - 在 Chrome 中访问 https://wx.zsxq.com/digests/15552545485212
   - 确保已扫码登录并能看到文章列表

2. **OpenClaw 已安装**
   ```bash
   openclaw --version
   ```

## 使用方法

### 方法 1: 使用封装的脚本（推荐）

```bash
cd /Users/fanzuquan/Public/Projects/clawd/skills/zsxq-grabber

# 1. 导出当前登录的 cookie
python3 export_cookie.py

# 2. 运行抓取脚本
python3 grab_articles.py --count 50
```

### 方法 2: 直接在 OpenClaw 中使用

```python
# 启动浏览器
browser(action="start", profile="openclaw")

# 导航到知识星球
browser(action="navigate", url="https://wx.zsxq.com/digests/15552545485212")

# 获取页面快照
snapshot = browser(action="snapshot", profile="openclaw", refs="aria")

# 从快照中识别文章 ref，然后点击
browser(action="act", kind="click", ref="eXXX", targetId="...")

# 等待加载后获取内容
time.sleep(3)
content_snapshot = browser(action="snapshot", profile="openclaw", refs="aria")

# 提取正文并保存
```

### 方法 3: 使用命令行工具

```bash
# 抓取最近 20 篇
python3 grab_articles.py --count 20 --output ./articles

# 抓取指定日期范围
python3 grab_articles.py --from 2026-03-01 --to 2026-03-23

# 继续之前的抓取（断点续传）
python3 grab_articles.py --resume
```

## 配置说明

### grab_articles.py 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--count` | 抓取文章数量 | 50 |
| `--from` | 起始日期 (YYYY-MM-DD) | 无限制 |
| `--to` | 结束日期 (YYYY-MM-DD) | 无限制 |
| `--output` | 输出目录 | ./articles |
| `--resume` | 从上次中断处继续 | False |
| `--cookie` | Cookie 文件路径 | ./cookie.txt |
| `--delay` | 每篇文章延迟 (秒) | 3 |

### cookie.txt 格式

```
sensorsdata2015jssdkcross=xxx; zsxq_access_token=xxx_AAA; ...
```

从浏览器复制完整 Cookie 字符串即可。

## 输出格式

### 文章文件 (Markdown)

```markdown
# 文章标题

**作者**: 作者名
**日期**: 2026/03/23
**抓取时间**: 2026-03-24 00:30:00

---

文章正文内容...

---

*本文由 zsxq-grabber 自动抓取*
```

### 进度文件 (progress.json)

```json
{
  "last_article_date": "2026-03-23",
  "total_captured": 1206,
  "status": "completed",
  "last_updated": "2026-03-24T00:30:00",
  "captured_titles": ["标题 1", "标题 2", ...]
}
```

## 完整示例

### 示例 1: 抓取最近 50 篇

```bash
cd /Users/fanzuquan/Public/Projects/clawd/skills/zsxq-grabber

# 确保已登录
openclaw browser navigate "https://wx.zsxq.com/digests/15552545485212"

# 导出 cookie
python3 export_cookie.py

# 开始抓取
python3 grab_articles.py --count 50
```

### 示例 2: 批量抓取全部精华文章

```bash
# 抓取所有文章（直到 2025-01-01）
python3 grab_articles.py --count 2000 --from 2025-01-01
```

### 示例 3: 断点续传

```bash
# 如果中途断开，可以从中断处继续
python3 grab_articles.py --resume
```

## 故障排查

### 问题 1: 无法获取文章列表

**症状**: 抓取脚本显示 0 篇文章

**解决**:
1. 确认浏览器已登录知识星球
2. 检查 cookie.txt 是否有效
3. 重新导出 cookie: `python3 export_cookie.py`

### 问题 2: 点击文章后无法返回

**症状**: 卡在详情页，无法继续抓取

**解决**:
1. 脚本会自动按 Escape 返回
2. 如果失败，使用 `--manual-return` 参数手动处理
3. 或重新导航到列表页

### 问题 3: Cookie 失效

**症状**: 页面返回登录界面

**解决**:
1. 在 Chrome 中重新登录
2. 重新导出 cookie
3. 确保在 cookie 有效期内使用

## 高级用法

### 自定义选择器

如果知识星球更新 DOM 结构，修改 `grab_articles.py` 中的选择器：

```python
# 文章列表项选择器
ARTICLE_SELECTORS = [
    'app-digest-topic-item',
    'digest-topic-item',
    '[class*="topic-item"]',
    '[class*="digest-item"]'
]

# 正文内容选择器
CONTENT_SELECTORS = [
    '.topic-content',
    '.article-content',
    '.content',
    '.RichText'
]
```

### 使用 Playwright 替代

如果 browser 工具不稳定，可以使用 Playwright:

```bash
pip install playwright
playwright install
python3 grab_with_playwright.py
```

## 性能优化

- **批量抓取**: 每次运行抓取 50-100 篇
- **延迟控制**: `--delay 2` 减少等待时间
- **并发限制**: 单线程避免被封
- **进度保存**: 每 10 篇保存一次进度
- **标签页清理**: 每 10 篇自动关闭多余标签页，保持浏览器整洁
- **内存管理**: 自动清理避免浏览器卡顿

## 标签页管理

**为什么需要清理标签页？**

每次点击文章都会打开新页面，如果不清理：
- 浏览器会积累大量标签页
- 占用大量内存
- 可能导致浏览器卡顿或崩溃
- 影响后续抓取效率

**自动清理机制**：

```python
# 每 10 篇文章自动清理
if fetched % 10 == 0:
    close_all_tabs()  # 关闭多余标签页
    navigate(list_url)  # 重新导航到列表页
```

**手动清理**：

```bash
# 如果中途停止，可以手动关闭所有标签页
openclaw browser close --profile openclaw
```

## 文件结构

```
zsxq-grabber/
├── SKILL.md              # 本文件
├── grab_articles.py      # 主抓取脚本
├── export_cookie.py      # Cookie 导出工具
├── cookie.txt            # 登录凭证（需手动创建）
├── progress.json         # 抓取进度
├── articles/             # 输出目录
│   ├── 001-2026-03-23_标题.md
│   └── ...
└── README.md             # 使用说明
```

## 更新日志

### v1.0.0 (2026-03-24)
- ✅ 初始版本
- ✅ 支持 openclaw browser 工具
- ✅ 批量抓取文章全文
- ✅ 进度保存和断点续传
- ✅ Markdown 格式输出

## 贡献者

- 技能创建：Fanboo (AI Assistant)
- 测试支持：祖权

## 许可证

MIT License

## 支持

遇到问题？
1. 查看故障排查章节
2. 检查日志文件 `grab.log`
3. 联系 @范祖权

---

**祝抓取顺利！** 🚀
