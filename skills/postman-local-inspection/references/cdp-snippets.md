# Verified CDP snippets (Postman desktop, macOS)

Python 3.10 + aiohttp. Port from `~/Library/Application Support/Postman/DevToolsActivePort` (first line).

```python
async with aiohttp.ClientSession() as s:
    async with s.get(f'http://127.0.0.1:{port}/json') as r:
        targets = await r.json()
page = [t for t in targets if t['type'] == 'page'][0]
async with aiohttp.ClientSession() as s:
    async with s.ws_connect(page['webSocketDebuggerUrl'], max_msg_size=80_000_000) as ws:
        ...
```

## Read visible editor URL

```js
(() => {
  const es = [...document.querySelectorAll('.public-DraftEditor-content')].filter(e => e.offsetParent);
  if (!es.length) return null;
  return es[0].textContent.trim();
})()
```

## Locate + click a sidebar row (JS dispatch, with scroll fallback, returns owning collection)

```js
(async () => {
  const name = %s, nth = %d;                 // row text, occurrence index
  const colls = %s;                           // json list of collection names
  const sel = '[data-testid="sidebar-row-name"]';
  const find = () => {
    let count = 0;
    for (const e of document.querySelectorAll(sel)) {
      if (e.textContent.trim() === name) { if (count === nth) return e; count++; }
    }
    return null;
  };
  let el = find();
  if (!el) {
    const scroller = [...document.querySelectorAll('div')].find(e =>
      e.scrollHeight > e.clientHeight + 20 && e.clientHeight > 120 && e.getBoundingClientRect().x < 330);
    if (scroller) {
      const max = scroller.scrollHeight;
      for (let top = 0; top <= max && !el; top += Math.max(130, scroller.clientHeight * 0.5)) {
        scroller.scrollTop = top;
        await new Promise(r => setTimeout(r, 150));
        el = find();
      }
    }
  }
  if (!el) return null;
  const all = [...document.querySelectorAll(sel)];
  let coll = null;
  for (let i = all.indexOf(el); i >= 0; i--) {
    const t = all[i].textContent.trim();
    if (colls.includes(t)) { coll = t; break; }
  }
  const r = el.getBoundingClientRect();
  const o = {bubbles:true, cancelable:true, view:window, clientX:r.x+r.width/2, clientY:r.y+r.height/2};
  ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => {
    const Ev = t.startsWith('pointer') ? PointerEvent : MouseEvent;
    el.dispatchEvent(new Ev(t, o));
  });
  return {coll, n: document.querySelectorAll(sel).length};
})()
```

## Workbench-switch detection (replaces title check)

```python
before = await c.js(VISIBLE_EDITOR)
await c.js(CLICK_ROW % (...))
for _ in range(8):
    await asyncio.sleep(0.35)
    cur = await c.js(VISIBLE_EDITOR)
    if cur and cur != before:
        url = cur
        break
# url is None -> folder/collection row
```

## Focus editor + write URL (verified reliable)

```python
# 1) focus via JS click on the visible draft editor (dispatch pointer/mouse/click sequence)
# 2) CDP editing command select-all (NOT raw Meta+A; NOT execCommand('selectAll'))
await ws.send_json({'id': 10, 'method': 'Input.dispatchKeyEvent',
    'params': {'type': 'rawKeyDown', 'key': 'a', 'code': 'KeyA',
               'windowsVirtualKeyCode': 65, 'commands': ['selectAll']}})
await ws.send_json({'id': 11, 'method': 'Input.dispatchKeyEvent',
    'params': {'type': 'keyUp', 'key': 'a', 'code': 'KeyA', 'windowsVirtualKeyCode': 65}})
# 3) insert
await ws.send_json({'id': 12, 'method': 'Input.insertText', 'params': {'text': new_url}})
# 4) commit with Tab (rawKeyDown + keyUp, vk 9), wait ~0.8s, re-read editor and compare
```

Failure mode to watch for: `newurl + leftover` (old suffix kept) => selection was partial; record `old` for an exact repair-map rewrite next round.

## UI state diagnostics

```python
# screenshot -> save png -> inspect with vision
await ws.send_json({'id': 1, 'method': 'Page.captureScreenshot', 'params': {'format': 'png'}})
# recover from 'Something went wrong' error page
await ws.send_json({'id': 1, 'method': 'Page.reload', 'params': {}})
```
