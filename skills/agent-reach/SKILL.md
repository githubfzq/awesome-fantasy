# Agent-Reach Skill

通过 Agent-Reach CLI 和 mcporter 调用全网社交媒体渠道。

## 可用渠道

| 渠道 | 状态 | 工具前缀 |
|------|------|----------|
| Twitter/X | ✅ 可用 | `twitter_` |
| 小红书 | ✅ 可用 | `xiaohongshu_` |
| B 站 | ✅ 可用 | `bili_` |
| YouTube | ✅ 可用 | `youtube_` |
| 微信公众号 | ✅ 可用 | `wechat_` |
| Reddit | ⚠️ 需代理 | `reddit_` |
| 微博 | ❌ 未配置 | - |
| 抖音 | ❌ 未配置 | - |
| LinkedIn | ❌ 未配置 | - |

## 工具列表

### 通用工具

**`agent_reach_doctor()`** - 检查所有渠道状态
```bash
agent-reach doctor
```

**`agent_reach_search(keyword, channel?)`** - 全网搜索
```bash
# 搜索特定渠道
mcporter call xiaohongshu.search_feeds keyword:"AI 工具"
mcporter call exa.search(query="AI 工具")

# 通用搜索（使用 Jina Reader）
curl "https://r.jina.ai/https://twitter.com/search?q=AI 工具"
```

### 小红书工具

**`xhs_check_login()`** - 检查登录状态
```bash
mcporter call xiaohongshu.check_login_status()
```

**`xhs_list_feeds()`** - 获取首页内容
```bash
mcporter call xiaohongshu.list_feeds()
```

**`xhs_search(keyword)`** - 搜索笔记
```bash
mcporter call xiaohongshu.search_feeds keyword:"关键词"
```

**`xhs_get_detail(feed_id, xsec_token)`** - 获取笔记详情
```bash
mcporter call xiaohongshu.get_feed_detail feed_id:"xxx" xsec_token:"xxx"
```

**`xhs_publish(title, content, images[])`** - 发布图文
```bash
mcporter call xiaohongshu.publish_content \
  title:"标题" \
  content:"内容" \
  images:["/path/to/img.jpg"] \
  tags:["标签 1", "标签 2"]
```

**`xhs_like(feed_id, xsec_token)`** - 点赞
```bash
mcporter call xiaohongshu.like_feed feed_id:"xxx" xsec_token:"xxx"
```

**`xhs_comment(feed_id, xsec_token, content)`** - 评论
```bash
mcporter call xiaohongshu.post_comment_to_feed \
  feed_id:"xxx" \
  xsec_token:"xxx" \
  content:"评论内容"
```

### Twitter/X 工具

**`twitter_search(query)`** - 搜索推文
```bash
mcporter call twitter.search_tweets query:"AI 工具"
```

**`twitter_get_profile(username)`** - 获取用户信息
```bash
mcporter call twitter.get_profile username:"elonmusk"
```

### B 站工具

**`bili_get_video_info(bvid)`** - 获取视频信息
```bash
# 使用 Jina AI 读取
curl "https://r.jina.ai/https://www.bilibili.com/video/BV1xx411c7mD"
```

**`bili_get_subtitles(bvid)`** - 获取字幕
```bash
# 使用 Jina AI 读取
curl "https://r.jina.ai/https://www.bilibili.com/video/BV1xx411c7mD"
```

### YouTube 工具

**`youtube_get_transcript(video_id)`** - 获取字幕
```bash
# 使用 Jina AI 读取
curl "https://r.jina.ai/https://www.youtube.com/watch?v=VIDEO_ID"
```

## 配置位置

- **mcporter 配置**: `~/Public/Projects/agent-reach/config/mcporter.json`
- **小红书服务**: `http://raspberryfzq.local:18060/mcp`

## 故障排除

### 渠道不可用
```bash
# 检查状态
agent-reach doctor

# 重新配置
agent-reach configure
```

### 小红书连接失败
```bash
# 检查树莓派服务
ssh raspberry 'curl http://localhost:18060/health'

# 重启服务
ssh raspberry 'cd /home/fanzuquan/disk2/projects/xiaohongshu-mcp && ./xiaohongshu-mcp -headless=false -bin=/usr/bin/chromium &'
```

### 添加新渠道
```bash
# 1. 安装 MCP 服务器
pip install xxx-mcp-server

# 2. 添加到 mcporter 配置
mcporter config add xxx http://localhost:PORT/mcp

# 3. 验证
mcporter list xxx
```

## 使用示例

```bash
# 1. 检查所有渠道状态
agent-reach doctor

# 2. 搜索小红书内容
mcporter call xiaohongshu.search_feeds keyword:"AI 工具"

# 3. 获取笔记详情
mcporter call xiaohongshu.get_feed_detail feed_id:"xxx" xsec_token:"xxx"

# 4. 发布内容
mcporter call xiaohongshu.publish_content \
  title:"我的 AI 工作流" \
  content:"分享我的自动化心得" \
  images:["/path/to/image.jpg"] \
  tags:["AI", "效率工具"]
```
