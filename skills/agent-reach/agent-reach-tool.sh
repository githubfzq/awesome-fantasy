#!/bin/bash
# Agent-Reach OpenClaw 工具调用脚本
# 用法：agent-reach-tool <channel> <action> [args...]

set -e

CHANNEL="${1:-}"
ACTION="${2:-}"
shift 2 2>/dev/null || true

MCPORTER_CONFIG="$HOME/Public/Projects/agent-reach/config/mcporter.json"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() { echo -e "${GREEN}[INFO]${NC} $*"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $*"; }
log_error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }

# 检查 mcporter 配置
check_config() {
    if [ ! -f "$MCPORTER_CONFIG" ]; then
        log_error "mcporter 配置文件不存在：$MCPORTER_CONFIG"
        exit 1
    fi
}

# 检查服务连接
check_service() {
    local channel="$1"
    if [ "$channel" = "xiaohongshu" ]; then
        if ! curl -s --connect-timeout 3 "http://raspberryfzq.local:18060/health" > /dev/null 2>&1; then
            log_error "小红书服务未运行或无法连接"
            log_info "请在树莓派上运行：cd ~/disk2/projects/xiaohongshu-mcp && ./xiaohongshu-mcp -headless=false -bin=/usr/bin/chromium &"
            exit 1
        fi
    fi
}

# 小红书相关命令
cmd_xiaohongshu() {
    check_config
    check_service xiaohongshu
    
    case "$ACTION" in
        login|status|check)
            log_info "检查小红书登录状态..."
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.check_login_status
            ;;
        feeds|list)
            log_info "获取首页 Feeds..."
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.list_feeds
            ;;
        search)
            local keyword="$*"
            if [ -z "$keyword" ]; then
                log_error "请提供搜索关键词"
                exit 1
            fi
            log_info "搜索：$keyword"
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.search_feeds keyword="$keyword"
            ;;
        detail)
            log_info "获取笔记详情：$*"
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.get_feed_detail "$@"
            ;;
        publish)
            log_info "发布内容：$*"
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.publish_content "$@"
            ;;
        like)
            log_info "点赞：$*"
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.like_feed "$@"
            ;;
        comment)
            log_info "评论：$*"
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.post_comment_to_feed "$@"
            ;;
        qrcode)
            log_info "获取登录二维码..."
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.get_login_qrcode
            ;;
        *)
            log_error "未知操作：$ACTION"
            echo "可用操作：login|status|check|feeds|list|search|detail|publish|like|comment|qrcode"
            exit 1
            ;;
    esac
}

# Twitter/X 相关命令
cmd_twitter() {
    check_config
    
    case "$ACTION" in
        search)
            local query="$*"
            log_info "搜索 Twitter：$query"
            cd ~/Public/Projects/agent-reach && mcporter call twitter.search_tweets "query:$query"
            ;;
        profile)
            local username="$1"
            log_info "获取用户信息：$username"
            cd ~/Public/Projects/agent-reach && mcporter call twitter.get_profile "username:$username"
            ;;
        *)
            log_error "未知操作：$ACTION"
            echo "可用操作：search|profile"
            exit 1
            ;;
    esac
}

# B 站相关命令
cmd_bili() {
    case "$ACTION" in
        info)
            log_info "获取 B 站视频信息：$*"
            curl -s "https://r.jina.ai/https://www.bilibili.com/video/$*"
            ;;
        *)
            log_error "未知操作：$ACTION"
            echo "可用操作：info <bvid>"
            exit 1
            ;;
    esac
}

# YouTube 相关命令
cmd_youtube() {
    case "$ACTION" in
        transcript)
            log_info "获取 YouTube 字幕：$*"
            curl -s "https://r.jina.ai/https://www.youtube.com/watch?v=$*"
            ;;
        info)
            log_info "获取 YouTube 视频信息：$*"
            curl -s "https://r.jina.ai/https://www.youtube.com/watch?v=$*"
            ;;
        *)
            log_error "未知操作：$ACTION"
            echo "可用操作：transcript|info <video_id>"
            exit 1
            ;;
    esac
}

# 通用命令
cmd_doctor() {
    log_info "检查 Agent-Reach 状态..."
    agent-reach doctor
}

cmd_search() {
    local keyword="$1"
    local channel="${2:-all}"
    
    log_info "搜索：$keyword (渠道：$channel)"
    
    case "$channel" in
        xiaohongshu|xhs)
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.search_feeds "keyword:$keyword"
            ;;
        twitter)
            cd ~/Public/Projects/agent-reach && mcporter call twitter.search_tweets "query:$keyword"
            ;;
        exa)
            cd ~/Public/Projects/agent-reach && mcporter call exa.search "query:$keyword"
            ;;
        all)
            log_info "搜索小红书..."
            cd ~/Public/Projects/agent-reach && mcporter call xiaohongshu.search_feeds "keyword:$keyword"
            log_info "搜索 Exa..."
            cd ~/Public/Projects/agent-reach && mcporter call exa.search "query:$keyword"
            ;;
        *)
            log_error "未知渠道：$channel"
            exit 1
            ;;
    esac
}

# 主逻辑
main() {
    case "$CHANNEL" in
        xiaohongshu|xhs|rednote)
            cmd_xiaohongshu "$@"
            ;;
        twitter|x)
            cmd_twitter "$@"
            ;;
        bili|bilibili)
            cmd_bili "$@"
            ;;
        youtube|yt)
            cmd_youtube "$@"
            ;;
        doctor|status)
            cmd_doctor
            ;;
        search)
            cmd_search "$@"
            ;;
        help|-h|--help)
            echo "Agent-Reach OpenClaw 工具"
            echo ""
            echo "用法：$0 <渠道> <操作> [参数...]"
            echo ""
            echo "可用渠道:"
            echo "  xiaohongshu, xhs, rednote  - 小红书"
            echo "  twitter, x                 - Twitter/X"
            echo "  bili, bilibili, b 站        - B 站"
            echo "  youtube, yt                - YouTube"
            echo "  doctor, status             - 检查状态"
            echo "  search                     - 搜索"
            echo ""
            echo "示例:"
            echo "  $0 xhs login               # 检查小红书登录状态"
            echo "  $0 xhs search AI 工具       # 搜索小红书内容"
            echo "  $0 twitter search AI       # 搜索 Twitter"
            echo "  $0 doctor                  # 检查所有渠道状态"
            ;;
        "")
            log_error "请指定渠道"
            echo "运行 '$0 help' 查看帮助"
            exit 1
            ;;
        *)
            log_error "未知渠道：$CHANNEL"
            echo "运行 '$0 help' 查看可用渠道"
            exit 1
            ;;
    esac
}

main "$@"
