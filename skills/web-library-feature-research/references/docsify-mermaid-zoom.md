# docsify 站 mermaid 流程图手动缩放（零依赖方案）

给已跑起来的 docsify + mermaid 站点加「手动放大/缩小/平移」。触发场景：流程图渲染后字号太小看不清。

## 方案选择

- **首选零依赖自建**：CSS transform + 约 70 行原生 JS，对现有渲染链零侵入。
- 插件 `docsify-mermaid-zoom` 存在，但要求整套换 D3 + mermaid@10 ESM 渲染链；站点已用 mermaid@9 同步 renderer 时，为加缩放换整条链路不值得。
- 缩放层只依赖 `.markdown-section .mermaid > svg` 的存在，与 mermaid 版本/渲染方式无关（v9 同步 renderer、v10 异步均可）；只要在 SVG 插入 DOM 后跑一次 setup。

## 交互约定

- 悬停图表右上角浮出 −/＋/⟲ 工具栏（hover 显示，不占版面）。
- **Ctrl/⌘+滚轮缩放，以光标为锚点；普通滚轮不拦截，页面照常滚动**（拦截普通滚轮会让文档站滚动卡死）。
- 放大后按住左键拖拽平移；1x 未放大时不进入拖拽，不干扰正文文本选择。
- 双击在 1x/2x 间切换；缩放范围钳制（0.5x–5x）；scale 回到 1 时平移归零（避免遗留偏移）。

## 实现（已验证，可直接粘贴进 index.html）

CSS 放 `<style>`，JS 放 `<script>` 且必须在 `docsify.min.js` 之前（`$docsify.plugins` 的 concat 要赶在 docsify 执行前）：

```css
/* mermaid 流程图手动缩放：悬停图表右上角出现工具栏；
   Ctrl/⌘+滚轮以光标为中心缩放，按住左键拖动平移，双击在 1x 与 2x 间切换。
   普通滚轮不拦截，页面滚动不受影响。 */
.markdown-section .mermaid { position: relative; overflow: hidden; }
.markdown-section .mermaid > svg { transform-origin: 0 0; }
.markdown-section .mermaid.dragging { user-select: none; cursor: grabbing; }
.md-zoom-bar { position: absolute; top: 4px; right: 4px; display: flex; gap: 4px;
  opacity: 0; transition: opacity .15s; z-index: 6; }
.markdown-section .mermaid:hover .md-zoom-bar,
.md-zoom-bar:focus-within { opacity: 1; }
.md-zoom-bar button { min-width: 26px; height: 24px; padding: 0 6px; cursor: pointer;
  color: inherit; background: rgba(127,127,127,.18);
  border: 1px solid rgba(127,127,127,.45); border-radius: 4px;
  font-size: 14px; line-height: 1; }
.md-zoom-bar button:hover { background: rgba(127,127,127,.35); }
```

```js
// mermaid 流程图缩放：给每个 .mermaid 容器装工具栏并接管鼠标交互。
// 缩放用 CSS transform 实现，对 SVG 本身零改动；普通滚轮不拦截，
// 页面滚动不受影响，只有 Ctrl/⌘+滚轮才缩放。
;(function () {
  var MIN = 0.5, MAX = 5
  function setup(root) {
    root.querySelectorAll('.markdown-section .mermaid').forEach(function (box) {
      if (box.dataset.zoomReady) return
      var svg = box.querySelector(':scope > svg')
      if (!svg) return
      box.dataset.zoomReady = '1'
      var scale = 1, tx = 0, ty = 0

      var bar = document.createElement('div')
      bar.className = 'md-zoom-bar'
      function mkBtn(label, title, fn) {
        var b = document.createElement('button')
        b.type = 'button'; b.textContent = label; b.title = title
        b.addEventListener('click', function (e) { e.stopPropagation(); fn() })
        return b
      }
      function apply() {
        scale = Math.min(MAX, Math.max(MIN, scale))
        svg.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')'
      }
      // 锚点缩放数学：(lx,ly) 是光标相对容器的坐标，ns 是新 scale；
      // 保证光标下的内容点在缩放前后不动。
      function zoomAt(cx, cy, factor) {
        var r = box.getBoundingClientRect()
        var lx = cx - r.left, ly = cy - r.top
        var ns = Math.min(MAX, Math.max(MIN, scale * factor))
        tx = lx - (lx - tx) * (ns / scale)
        ty = ly - (ly - ty) * (ns / scale)
        scale = ns
        if (scale === 1) { tx = 0; ty = 0 }
        apply()
      }
      bar.appendChild(mkBtn('−', '缩小', function () {
        var r = box.getBoundingClientRect(); zoomAt(r.left + r.width / 2, r.top + r.height / 2, 1 / 1.25)
      }))
      bar.appendChild(mkBtn('＋', '放大', function () {
        var r = box.getBoundingClientRect(); zoomAt(r.left + r.width / 2, r.top + r.height / 2, 1.25)
      }))
      bar.appendChild(mkBtn('⟲', '重置为 100%', function () { scale = 1; tx = 0; ty = 0; apply() }))
      box.appendChild(bar)

      box.addEventListener('wheel', function (e) {
        if (!(e.ctrlKey || e.metaKey)) return
        e.preventDefault(); e.stopPropagation()
        zoomAt(e.clientX, e.clientY, e.deltaY < 0 ? 1.1 : 1 / 1.1)
      }, { passive: false })

      box.addEventListener('dblclick', function (e) {
        e.preventDefault(); e.stopPropagation()
        if (scale === 2) { scale = 1; tx = 0; ty = 0 } else zoomAt(e.clientX, e.clientY, 2 / scale)
        apply()
      })

      var drag = null
      box.addEventListener('mousedown', function (e) {
        if (e.button !== 0 || (scale === 1 && tx === 0 && ty === 0)) return
        drag = { x: e.clientX, y: e.clientY, tx: tx, ty: ty }
        box.classList.add('dragging'); e.preventDefault()
      })
      window.addEventListener('mousemove', function (e) {
        if (!drag) return
        tx = drag.tx + (e.clientX - drag.x); ty = drag.ty + (e.clientY - drag.y); apply()
      })
      window.addEventListener('mouseup', function () {
        if (!drag) return
        drag = null; box.classList.remove('dragging')
      })

      apply()
    })
  }
  window.$docsify.plugins = (window.$docsify.plugins || []).concat(function (hook) {
    hook.doneEach(function () { setup(document) })
  })
  if (document.readyState !== 'loading') setup(document)
  else document.addEventListener('DOMContentLoaded', function () { setup(document) })
})()
```

## 验收清单（浏览器实测，127.0.0.1 站点）

1. 加载带 mermaid 的页面：`.markdown-section .mermaid`、`> svg`、`.md-zoom-bar` 各 1 个，`window.Docsify.version` 正常，console 无错误。
2. 点 ＋ 按钮若干次：`svg.style.transform` 出现 `scale(1.25^n)`；⟲ 回 `translate(0px, 0px) scale(1)`。
3. Ctrl+滚轮：CDP `Input.dispatchMouseEvent type='mouseWheel', modifiers=2` → scale 变且 translate 随锚点移动。
4. 普通滚轮（modifiers=0）：transform 不变，页面 scrollTop 增加。
5. 双击：1x→2x（以点击点为锚），2x 再双击→1x。CDP 双击直接发 `clickCount=2` 的 pressed+released 对。
6. 拖拽：2x 状态下按下-移动-释放，translate 跟随位移。
7. SPA 往返：跳另一篇再返回，工具栏重新挂载（doneEach 重扫），无重复初始化。

## 本机实例

- daxllm docsify 站（`docsify serve daxllm -p 3002`，herdr pane 运行）已应用此方案；入口 `/home/reese/projects/project_docs/daxllm/index.html`。
- docsify serve 自带 livereload：改 index.html 后刷新页面即生效，服务无需重启；验收时新开导航避免缓存。