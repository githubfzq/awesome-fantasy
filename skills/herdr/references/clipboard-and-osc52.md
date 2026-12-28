# Herdr 与剪贴板 / OSC 52（含官方配置项与源码机制）

适用问题：「Herdr 里怎么把文本复制到系统剪贴板」「pane 里的 nvim 复制后本机剪贴板还是空的」
「Herdr 有没有 clipboard 相关配置」「OSC 52 在 Herdr 里是怎么转发的」「怎么验证复制真的到了客户端」。

## 1. 官方文档里与剪贴板相关的配置项（v0.9.5）

权威来源：`https://herdr.dev/llms.txt` → 指向
`docs/next/website/src/data/config-reference.json`（全 211 个键）。筛 `clip|copy|paste|select|osc` 后，
剪贴板相关只有下面几个，**没有**任何控制 OSC 52 文本转发的开关：

| 键 | 默认 | 含义 |
|---|---|---|
| `ui.copy_on_select` | `true` | 鼠标拖选/双击选中即自动复制到剪贴板（Herdr 自己的选择） |
| `ui.toast.clipboard.enabled` | `true` | 鼠标复制后弹 copied 提示 |
| `ui.toast.clipboard.position` | `"bottom-center"` | 提示位置 |
| `keys.copy_mode` | `"prefix+["` | 键盘复制模式：`v`/Space 起选，`y`/Enter 复制，`q`/Esc 退出 |
| `keys.remote_image_paste` | `"ctrl+v"` | 远端会话的**图片**剪贴板粘贴（仅图片） |

散文说明在 `herdr.dev/llms-full.txt`（Copy mode 段、Connecting machines 段、配置段）。
**结论口径**：Herdr 对 pane 内程序的 OSC 52 文本复制是无条件支持的，不需要配置；
配置项管的是 Herdr 自己的「鼠标选中即复制 / 复制模式 / 复制提示 / 图片粘贴」。

## 2. OSC 52 在 Herdr 里的转发机制（v0.9.5 源码）

- 服务端用 vendored **ghostty-vt** 模拟每个 pane 的终端（`crates/ghostty-vt`）。
  pane 内进程写出的 OSC 52 **写入**序列被截获（`clipboard_write` 回调 →
  `src/pane.rs` 发 `AppEvent::ClipboardWrite` → 协议 `ServerMessage::Clipboard`）。
- 客户端 `src/client/clipboard_forwarding.rs::forward_clipboard` →
  `src/selection.rs::write_osc52_bytes`：
  - 客户端处于 SSH / WSL / VS Code 环境（`SSH_CONNECTION`/`SSH_TTY`/`VSCODE_IPC_HOOK_CLI`/WSL）
    → 把 OSC 52 写到**客户端自己的 stdout**，交给外层终端落剪贴板；
  - 否则 → 调本机原生工具（Linux `wl-copy`/`xclip`/`xsel`，macOS `pbcopy`）。
- **OSC 52 读查询永远不会被应答**（ghostty-vt 单测 `clipboard_queries_never_disclose_contents`
  明确断言查询不返回内容、也不产生回复）。所以 pane 内程序能**写**剪贴板，不能靠 OSC 52 **读**回来；
  粘贴走外层终端自己的粘贴键。

## 3. pane 里的 nvim 复制到客户端剪贴板

前提：nvim 侧必须真的走 OSC 52 provider。AstroNvim 默认 `clipboard=unnamedplus`，
而 nvim 的 OSC 52 自动兜底只在 `'clipboard'` 为空时启用 ⇒ 必须显式指定 provider。

放 `~/.config/astronvim/init.lua` **最顶部**（lazy 之前；provider 初始化早于 lazy setup）：

```lua
vim.g.clipboard = "osc52"          -- nvim >= 0.11 支持字符串形式
-- provider 若已加载，赋值不生效，需按 nvim FAQ 重载：
if exists("g:loaded_clipboard_provider") then
  vim.cmd("unlet g:loaded_clipboard_provider")
  vim.cmd("runtime autoload/provider/clipboard.vim")
end
```

`vim.g.clipboard` 是**字符串**形式时只有 nvim ≥ 0.11 认；老版本（如 `/opt/nvim-linux64/bin/nvim`
0.10.3）会报 `clipboard: invalid g:clipboard`。跨版本通用的 dict 形式：

```lua
local o = require("vim.ui.clipboard.osc52")
vim.g.clipboard = {
  name = "osc52",
  copy  = { ["+"] = o.copy("+"), ["*"] = o.copy("*") },
  paste = { ["+"] = o.paste("+"), ["*"] = o.paste("*") },
  cache_enabled = 0,
}
```

**先确认 pane 里到底是哪个 nvim**：`command -v nvim; nvim --version | head -1` 在 pane 里跑一次。
版本不够时 nvim 启动阶段直接 abort（`AstroNvim requires Neovim >= 0.11.0`），
根本没进到 provider 逻辑 ⇒ 此时「没看到 OSC 52」不能推断成「provider 没生效」。

**pane 的 PATH 与交互 shell 可能不同，要分别确认**：`/etc/profile.d/nvim.sh` 把
`/opt/nvim-linux64/bin` **追加**到 PATH 末尾，而 `/etc/fish/conf.d/nvim.fish` 用
`fish_add_path` **前置**它 ⇒ 同一台机器上，bash 里 `nvim` 可能是新版、
fish（herdr pane 的默认 shell）里 `nvim` 却是旧版。两个 shell 各跑一次
`command -v nvim` 再下结论；「交互 shell 里能用」不等于「pane 里能用」。

**别拿启动期 `-c` 命令的复制结果当证据**：AstroNvim 的 `clipboard=unnamedplus` 由 astrocore
用 `vim.schedule` **延后**设置，而 `nvim -c 'normal! gg yy'` 跑在它之前 ⇒ yank 不走
provider copy ⇒ 客户端收不到 OSC 52。验证复制要等 TUI 就绪后发真实按键
（`herdr pane send-keys` 逐键发 `g` `g` `y` `y`）。

## 4. 实测判据（怎么证明复制真的到了客户端）

在**客户端** stdout 上找 OSC 52 写入序列，解 base64 等于源文本 ⇒ 链路通。

**两个终止符都要接受**（写正则时用 `(?:BEL|ST)`）：
- pane 内 nvim 自己发出的用 **ST** 结尾：`ESC ]52;c;<base64> ESC \\`
- herdr 客户端转发给外层终端的那条用 **BEL** 结尾
  （`src/selection.rs::osc52_sequence` → `format!("\x1b]52;c;{encoded}\x07")`；
  源码注释说明「有些终端仍只认 BEL 结尾的 OSC 52」）。

只按 ST 收尾去匹配会漏掉真正到达客户端的那条。可用的正则：
`(rb"\x1b\]52;c;([A-Za-z0-9+/=]+)(?:\x07|\x1b\\)")`。

几个容易误判的点：
- pane 屏幕里**看不到**这段字节是正常的——服务端 ghostty-vt 已经把它消费掉并转成
  `ServerMessage::Clipboard`；看到的是客户端 stdout，不是 pane 内容。
- `ESC]52;p;?` 是粘贴查询，不是复制；只看 `52;c;`。
- **匹配必须带 ESC 前缀。** 只搜裸字符串 `52;c;` 会被「命令原文被 shell 回显」命中，
  得出「复制成功」的假阳性——尤其当控制命令本身含 `52;c;` 字面量时。
  用带 `\x1b]` 前缀的正则，或直接判断 `b"\x1b]52;c;" in captured`。
  同样的道理适用于反向判据：断言「pane 屏幕上没有这段字节」也要用带 ESC 的匹配，
  否则会误判成「还在 pane 里没被消费」。
- **控制用例要构造干净序列**：若控制命令本身含 `52;c;` 字面量，
  回显就会污染判据；用 `chr(27)`/`base64` 之类拼出来，命令文本里不留标记。

可复用的探测脚本见 `scripts/probe_herdr_clipboard.py`（隔离会话 + 客户端 stdout 抓取 + 解 base64）。

## 5. 隔离复现办法（不要动用户正在用的会话）

- 嵌套 herdr 默认被拒：`error: nested herdr is disabled by default`。
  用独立配置目录 + `experimental.allow_nested = true`，并显式 `--session <name>`：
  ```bash
  XDG_CONFIG_HOME=/tmp/herdrtest herdr --session clipprobe
  ```
  实验完 `pkill -f 'herdr --session <name>'` 并删掉临时配置目录。
- 客户端必须挂在**真 TTY** 上，否则报
  `cannot attach without a usable terminal: terminal reported a zero-sized grid`；
  `script -qec` 也不够，要用 pty + `ioctl(TIOCSWINSZ)` 设窗口大小后再 attach，
  这样才能从客户端 fd 上抓到原始输出字节。
- 客户端环境下 `SSH_CONNECTION` 等变量会影响客户端走 OSC 52 还是原生工具，
  结论里要写明当时的环境。
- **隔离会话的 `XDG_CONFIG_HOME` 会被 pane 继承**，于是 pane 里的 nvim 读不到真实用户配置
  （表现为 provider 为 nil、`PROV=` 空、复制无 OSC 52）。
  在 pane 命令里显式补回：`XDG_CONFIG_HOME=<真实配置目录> NVIM_APPNAME=astronvim nvim ...`。
- **`herdr pane send-keys` 一次只收一个键名**：`gg`/`yy` 这类多字符串返回
  `{"error":{"code":"invalid_key"}}`。要发组合键就逐个发（`g`、`g`、`y`、`y`），每个之间留间隔。
- 会话刚起来时 `herdr pane split --current` 可能返回 `pane_not_found`；
  稳妥做法是 `herdr pane list` 取 `result.panes[0].pane_id`，再 `pane run` / `pane send-keys`。
- 抓包时先跑一条**控制用例**（pane 内直接发一条干净 OSC 52），确认「客户端 stdout 能收到」，
  再测 nvim；控制用例不过就别怪 nvim。

## 6. 官方文档调研入口

- `https://herdr.dev/llms.txt` —— stable 文档索引（列出全部页面与 config-reference.json 的直链）。
- `https://herdr.dev/llms-full.txt` —— 全部散文（Copy mode、Connecting machines、Windows support 等）。
- `https://herdr.dev/llms-preview.txt` —— preview 通道，只在用 preview 时取。
- 源码：`github.com/herdrdev/herdr`，tag 与本机版本一致（如 `v0.9.5`）；
  文档直链形如
  `raw.githubusercontent.com/herdrdev/herdr/v0.9.5/docs/next/website/src/data/config-reference.json`。
  直连 raw 域名若被重置，改用镜像前缀（如 `https://gh-proxy.com/https://raw.githubusercontent.com/...`），
  并用 `gh-proxy.com/https://api.github.com/repos/<owner>/<repo>/git/trees/<tag>?recursive=1`
  列出仓库文件路径。
