# Agent-Reach OpenClaw Skill

通过 Agent-Reach 调用全网社交媒体渠道的 OpenClaw 技能。

## 安装

技能已安装在：`~/.openclaw/skills/agent-reach/`

包含文件：
- `SKILL.md` - 技能文档和使用说明
- `agent-reach-tool.sh` - 命令行工具

## 使用方法

### 在 OpenClaw 对话中

直接使用命令调用：

```bash
# 检查小红书登录状态
~/.openclaw/skills/agent-reach/agent-reach-tool.sh xhs login

# 搜索小红书内容
~/.openclaw/skills/agent-reach/agent-reach-tool.sh xhs search "AI 工具"

# 检查所有渠道状态
~/.openclaw/skills/agent-reach/agent-reach-tool.sh doctor
```

### 快捷命令

为了方便使用，可以创建别名：

```bash
# 添加到 ~/.zshrc
alias ar-tool=~/.openclaw/skills/agent-reach/agent-reach-tool.sh
alias ar-xhs=~/.openclaw/skills/agent-reach/agent-reach-tool.sh xhs
alias ar-doctor=~/.openclaw/skills/agent-reach/agent-reach-tool.sh doctor
```

然后可以这样使用：
```bash
ar-tool xhs login
ar-xhs search "AI 工具"
ar-doctor
```

## 可用渠道

| 渠道 | 命令前缀 | 状态 |
|------|----------|------|
| 小红书 | `xhs` 或 `xiaohongshu` | ✅ 已配置 |
| Twitter/X | `twitter` 或 `x` | ✅ 已配置 |
| B 站 | `bili` 或 `bilibili` | ✅ 可用 |
| YouTube | `youtube` 或 `yt` | ✅ 可用 |
| 全局搜索 | `search` | ✅ 可用 |

## 命令参考

### 小红书 (xhs)

```bash
# 登录状态
ar-tool xhs login

# 获取首页内容
ar-tool xhs feeds

# 搜索
ar-tool xhs search "关键词"

# 获取笔记详情
ar-tool xhs detail <feed_id> <xsec_token>

# 发布图文
ar-tool xhs publish <title> <content> <images...>

# 点赞
ar-tool xhs like <feed_id> <xsec_token>

# 评论
ar-tool xhs comment <feed_id> <xsec_token> "评论内容"
```

### Twitter/X

```bash
# 搜索推文
ar-tool twitter search "关键词"

# 获取用户信息
ar-tool twitter profile <username>
```

### B 站

```bash
# 获取视频信息
ar-tool bili info <bvid>
```

### YouTube

```bash
# 获取字幕
ar-tool youtube transcript <video_id>

# 获取视频信息
ar-tool youtube info <video_id>
```

### 全局命令

```bash
# 检查所有渠道状态
ar-tool doctor

# 全局搜索
ar-tool search "关键词" [渠道]
```

## 配置

- **mcporter 配置**: `~/Public/Projects/agent-reach/config/mcporter.json`
- **小红书服务**: `http://raspberryfzq.local:18060/mcp`

## 故障排除

### 小红书服务未响应

```bash
# 检查树莓派服务
ssh raspberry 'curl http://localhost:18060/health'

# 重启服务
ssh raspberry 'cd /home/fanzuquan/disk2/projects/xiaohongshu-mcp && ./xiaohongshu-mcp -headless=false -bin=/usr/bin/chromium &'
```

### 渠道未配置

运行 `agent-reach doctor` 查看哪些渠道需要配置。

## 示例

```bash
# 1. 检查状态
ar-doctor

# 2. 搜索小红书 AI 相关内容
ar-xhs search "AI 工具"

# 3. 搜索 Twitter 上的 AI 讨论
ar-tool twitter search "AI tools"

# 4. 获取 B 站视频信息
ar-tool bili info BV1xx411c7mD

# 5. 获取 YouTube 视频字幕
ar-tool youtube transcript dQw4w9WgXcQ
```
