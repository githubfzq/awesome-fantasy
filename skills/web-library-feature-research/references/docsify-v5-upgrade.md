# docsify v4 → v5 站点升级与验收

## 改法（入口 index.html）

```html
<!-- 主题：core 必须在前，附加样式在后 -->
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/docsify@5/dist/themes/core.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/docsify@5/dist/themes/addons/vue.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/docsify@5/dist/themes/addons/core-dark.min.css" media="(prefers-color-scheme: dark)">
<!-- 脚本 -->
<script src="https://cdn.jsdelivr.net/npm/docsify@5/dist/docsify.min.js"></script>
```

其它路径变化：插件 `/lib/plugins/` → `/dist/plugins/`（`zoom-image` 改名 `zoom`），自定义插件若用 `window.Docsify.dom.toggleClass` 改用原生 `element.classList`。

## CLI 与页面库是两件事

`docsify-cli` 只负责静态服务；页面用的库版本由 index.html 的 CDN URL 决定。CLI 已是 5.x 而页面还引用 `@4` 是常见状态——「升级服务」通常指改页面 URL，不是装 CLI。

## 验收清单（在真实站点上逐项读值）

| 项 | 判定 |
|---|---|
| 版本 | `window.Docsify.version` 为 5.x |
| 侧栏 | `document.querySelectorAll('.sidebar-nav li').length` 与改前一致 |
| 代码块 | `.markdown-section pre` 数量正常，`pre` 上带 `class="language-xxx"`（高亮生效） |
| mermaid | `.mermaid svg` 数量等于页面里的 mermaid 图数 |
| frontmatter | 页面首屏文本里不出现 `type: feat` 之类原始字段，且插件 `hook.beforeEach` 剥离仍生效 |
| 暗色 | CDP 模拟 `prefers-color-scheme: dark` 后背景 `rgb(31, 36, 40)`、正文 `rgb(221, 221, 221)` |
| 控制台 | 无 error（空白页多半是脚本没加载，见下） |

## 正文宽度（升到 v5 后必查）

v5 核心主题用 `--content-max-width` 限宽，默认 `72ch`；vue 附加样式把它改成 `85ch`。`ch` 按字符数算，实测正文只有约 622px 宽，在 1600px 视口里两侧各留约 350px 空白——用户常误判成「渲染坏了」。

对比一下：v4 的 vue 主题用的是 `.markdown-section{max-width:80%}`，所以升级前看着正常。

修法是在所有主题样式表之后加一段 `<style>` 覆盖变量，不要改具体选择器：

```html
<style>
  :root { --content-max-width: 1200px; }
</style>
```

窄屏由核心主题的 `max-width: calc(100% - var(--content-margin-inline) * 2)` 自动收缩，不会横向溢出。实测：1600px 视口正文 622px → 1200px；900px 视口正文 530px，`scrollWidth == innerWidth`。

## 坑

- **协议相对 CDN URL 会让页面空白。** 本地站点走 `http://`，`//cdn.jsdelivr.net/...` 会降级成 http 请求并被网络重置，结果是 `#app` 为空、控制台报 `mermaid is not defined` / `Cannot read properties of undefined (reading 'plugins')`。写显式 `https://`。
- **空白页先查「脚本是否真的执行」，不要先查样式。** 用 `typeof window.Docsify` 判断脚本有没有跑；再用提前注入的 `window.addEventListener('error')` 收集器拿首条异常，比逐个怀疑配置快。
- **mermaid 自带浅色主题**，docsify 暗色样式不改它；暗色下连线对比偏低，需要单独给 mermaid 设 `theme: 'dark'` 并在偏好变化时重绘。
