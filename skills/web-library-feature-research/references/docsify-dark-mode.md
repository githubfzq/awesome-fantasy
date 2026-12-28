# docsify 暗黑模式（调研结论）

## 版本边界

| 版本 | 官方暗色方式 | 说明 |
|---|---|---|
| v5 | `dist/themes/core.min.css` + `dist/themes/addons/core-dark.min.css` | 附加样式必须排在 core 之后；加 `media="(prefers-color-scheme: dark)"` 即跟随系统 |
| v5 | `dist/themes/addons/vue.min.css` | v4 的 vue 观感以附加样式形式保留，可与 core-dark 叠加 |
| v4 | `lib/themes/dark.css` | 整包深色主题，替换 vue.css，没有亮暗开关 |
| v4 | `lib/themes/vue.css` + 自写 `@media (prefers-color-scheme: dark)` 覆盖 | 不改版本，但要逐项覆盖 |

脚本路径：v4 `//cdn.jsdelivr.net/npm/docsify@4`，v5 `//cdn.jsdelivr.net/npm/docsify@5/dist/docsify.min.js`。
v4→v5 其它变化：主题路径 `/lib/themes/` → `/dist/themes/`，插件目录 `/lib/plugins/` → `/dist/plugins/`，`zoom-image` 插件改名为 `zoom`。

## 手动切换插件（v4 验证过，2019 年后未更新）

- `docsify-dark-mode`：`dist/style.min.css` + `dist/index.min.js`，配置 `window.$docsify.darkMode.{dark,light}`，选择存 localStorage；页面会插入 `.container_toggle` 按钮。
- `docsify-dark-switch`：多主题切换，需给每个主题 `<link>` 设不同 `title`。
- `docsify-simple-dark-mode`：多套预设主题（catppuccin 等），用 `window.$docsify.addWidgets.useSwitchMode` 配置。

## v5 手动开关

官方文档站用 `link[data-sheet]` + 一小段脚本切换样式表 `disabled` 属性；自家站可照抄这个机制做三态（浅色/深色/跟随系统）。

## 实测数值（本机浏览器实测）

- v5 core + core-dark（模拟 dark）：`html` 背景 `rgb(31, 36, 40)`，正文文字 `rgb(221, 221, 221)`，侧栏同为 `rgb(31, 36, 40)`。
- v4 + 自写 CSS 覆盖（模拟 dark）：`body` 背景 `rgb(30, 33, 40)`，文字 `rgb(221, 221, 221)`。
- v4 + `docsify-dark-mode` 点击开关后：背景 `rgb(28, 32, 34)`（插件默认 `#1c2022`）。

## 本机 daxllm 文档站现状

入口 `/home/reese/projects/project_docs/daxllm/index.html`，跑在 `docsify serve daxllm -p 3002`（herdr pane w1:p2D）。
已升到 v5：`docsify@5/dist/themes/core.min.css` + `addons/vue.min.css` + `addons/core-dark.min.css`（`media="(prefers-color-scheme: dark)"`）+ `docsify@5/dist/docsify.min.js`，CDN 链接用显式 `https://`。另加 `:root{--content-max-width:1200px}` 放宽正文宽度（见 v5-upgrade 参考）。实测 `window.Docsify.version = 5.1.0`，侧栏 204 条，代码块高亮与 mermaid SVG 正常，frontmatter 剥离仍生效。

遗留：mermaid 仍是自带浅色主题，暗色下连线对比偏低；如需彻底暗色要单独给 mermaid 设 `theme: 'dark'` 并在偏好变化时重绘。
