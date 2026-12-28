# 知识星球抓取工具 (zsq-grabber)

使用 OpenClaw browser 工具批量抓取知识星球文章全文。

## 快速开始

### 1. 确保已登录知识星球

在 Chrome 中访问并登录：
```
https://wx.zsxq.com/digests/15552545485212
```

### 2. 导出 Cookie

```bash
cd /Users/fanzuquan/Public/Projects/clawd/skills/zsxq-grabber
python3 export_cookie.py
```

### 3. 开始抓取

```bash
# 抓取最近 50 篇
python3 grab_articles.py --count 50

# 抓取所有文章
python3 grab_articles.py --count 2000

# 继续之前的抓取
python3 grab_articles.py --resume
```

## 输出

- **文章目录**: `./articles/`
- **进度文件**: `./progress.json`
- **日志文件**: `./grab.log`

## 文章格式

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

## 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--count` | 抓取文章数量 | 50 |
| `--from-date` | 起始日期 | 无限制 |
| `--to-date` | 结束日期 | 无限制 |
| `--output` | 输出目录 | ./articles |
| `--resume` | 断点续传 | False |
| `--delay` | 延迟 (秒) | 3.0 |

## 故障排查

### Cookie 失效
重新运行 `python3 export_cookie.py`

### 抓取失败
检查日志文件 `grab.log`

## 更多信息

详见 `SKILL.md`
