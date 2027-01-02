#!/usr/bin/env python3
"""
Fill Postman environment variable values via CDP.

Postman v12: each environment is its own workbench tab with its own variable
table. Value cells are Draft.js rich-text editors.

  python3 fill_env_values.py '{"vars": {"ocrUrl": "http://127.0.0.1:38020"}}'
  python3 fill_env_values.py '{"envs": ["beta"], "vars": {...}}'

Requires Postman running with a CDP port; the port is read from
~/Library/Application Support/Postman/DevToolsActivePort.
"""
import asyncio
import json
import os
import sys

import aiohttp

BASE = os.path.expanduser('~/Library/Application Support/Postman')
ENV_NAMES = ['beta', 'dev', 'feiliks', 'saas', 'zhongyuanhai', 'zhongyuanhai-dev', 'Globals']


class CDP:
    def __init__(self, ws):
        self.ws = ws
        self._id = 0

    async def send(self, method, params=None, timeout=25):
        self._id += 1
        mid = self._id
        await self.ws.send_json({'id': mid, 'method': method, 'params': params or {}})
        while True:
            m = await asyncio.wait_for(self.ws.receive(), timeout=timeout)
            raw = m.data if hasattr(m, 'data') else m
            obj = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
            if obj.get('id') == mid:
                return obj

    async def js(self, expr, await_promise=True):
        r = await self.send('Runtime.evaluate', {
            'expression': expr, 'returnByValue': True, 'awaitPromise': await_promise})
        res = r.get('result', {})
        if res.get('exceptionDetails'):
            raise RuntimeError(json.dumps(res['exceptionDetails'])[:300])
        return res.get('result', {}).get('value')

    async def type_text(self, text):
        await self.send('Input.insertText', {'text': text})
        await asyncio.sleep(0.2)

    async def key(self, k, vk=0):
        for t in ('keyDown', 'keyUp'):
            await self.send('Input.dispatchKeyEvent', {
                'type': t, 'key': k, 'code': k,
                'windowsVirtualKeyCode': vk, 'nativeVirtualKeyCode': vk})
            await asyncio.sleep(0.06)


# Click a sidebar env row. Opens that env's own workbench tab (and its table).
SIDEBAR_ENV = r'''
(async () => {
  const name = %s;
  const names = %s;
  const find = () => [...document.querySelectorAll('span')].filter(x =>
    x.children.length === 0 && names.includes(x.textContent.trim()) &&
    x.getBoundingClientRect().x < 120 && x.getBoundingClientRect().width > 0);
  let els = find();
  if (!els.length) {
    const p = document.querySelector('[data-testid="sidebar-panel-environment"]');
    if (!p) return 'no-panel';
    p.click();
    await new Promise(r => setTimeout(r, 1200));
    els = find();
  }
  const e = els.find(x => x.textContent.trim() === name);
  if (!e) return 'env-not-found';
  const r = e.getBoundingClientRect();
  const o = {bubbles:true, cancelable:true, view:window, clientX:r.x+r.width/2, clientY:r.y+r.height/2};
  ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => {
    const Ev = t.startsWith('pointer') ? PointerEvent : MouseEvent;
    e.dispatchEvent(new Ev(t, o));
  });
  await new Promise(r => setTimeout(r, 1800));
  return 'clicked';
})()
'''

# Which env tabs are open, and the variables visible in the active table.
ACTIVE_STATE = r'''
(() => {
  const crumbs=[...document.querySelectorAll('[data-testid="environment-workbench-header-breadcrumb-item__label"]')]
    .map(c=>c.textContent.trim());
  const tables=[...document.querySelectorAll('table')]
    .filter(t => t.querySelector('td[data-column-id="key"]') && t.offsetParent);
  const vars={};
  if (tables.length) {
    [...tables[0].querySelectorAll('tr')].filter(tr => tr.querySelector('td[data-column-id="key"]'))
      .forEach(tr => {
        const k=tr.querySelector('td[data-column-id="key"]').textContent.trim();
        const v=tr.querySelector('td[data-column-id="sessionValue"] .editable-cell');
        if(k) vars[k] = v ? v.textContent.trim() : '';
      });
  }
  return {crumbs, vars};
})()
'''

# Click a value cell and select ONLY that cell's editor content.
CLICK_SELECT = r'''
(async () => {
  const key = %s;
  const e = [...document.querySelectorAll('span')].find(x => x.textContent.trim() === key);
  if (!e) return {err:'no-key'};
  const tr = e.closest('tr');
  const cell = tr.querySelector('td[data-column-id="sessionValue"] .editable-cell');
  if (!cell) return {err:'no-cell'};
  const r = cell.getBoundingClientRect();
  const o = {bubbles:true, cancelable:true, view:window, clientX:r.x+r.width/2, clientY:r.y+r.height/2};
  ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t => {
    const Ev = t.startsWith('pointer') ? PointerEvent : MouseEvent;
    cell.dispatchEvent(new Ev(t, o));
  });
  await new Promise(r => setTimeout(r, 600));
  const a = document.activeElement;
  if (!a || !a.classList.contains('public-DraftEditor-content')) {
    return {err:'not-draft', active: a ? String(a.className).slice(0,50) : 'none'};
  }
  const sel = window.getSelection();
  const range = document.createRange();
  range.selectNodeContents(a);
  sel.removeAllRanges();
  sel.addRange(range);
  return {ok:true, len: sel.toString().length};
})()
'''

CELL_TXT = r'''
(() => {
  const key = %s;
  const e = [...document.querySelectorAll('span')].find(x => x.textContent.trim() === key);
  if (!e) return {err:'no-key'};
  const cell = e.closest('tr').querySelector('td[data-column-id="sessionValue"] .editable-cell');
  return {txt: cell ? cell.textContent.trim() : ''};
})()
'''


async def main():
    spec = json.loads(sys.argv[1])
    variables = spec['vars']
    envs = spec.get('envs', ENV_NAMES)

    port = open(os.path.join(BASE, 'DevToolsActivePort')).read().split('\n')[0].strip()
    async with aiohttp.ClientSession() as s:
        async with s.get(f'http://127.0.0.1:{port}/json') as r:
            targets = await r.json()
    page = [t for t in targets if t['type'] == 'page'][0]

    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(page['webSocketDebuggerUrl'], max_msg_size=80_000_000) as ws:
            c = CDP(ws)
            for env in envs:
                st = await c.js(SIDEBAR_ENV % (json.dumps(env), json.dumps(ENV_NAMES)))
                if st != 'clicked':
                    print(f'[{env}] SIDEBAR CLICK FAIL: {st}')
                    continue
                state = await c.js(ACTIVE_STATE)
                if env not in state.get('crumbs', []):
                    print(f'[{env}] WARN not in open tabs: {state.get("crumbs")}')
                for var, val in variables.items():
                    if not val:
                        continue
                    info = await c.js(CLICK_SELECT % json.dumps(var))
                    if not info.get('ok'):
                        print(f'[{env}] {var}: {info}')
                        continue
                    await c.type_text(val)
                    await asyncio.sleep(0.2)
                    await c.key('Tab', 9)
                    await asyncio.sleep(0.7)
                    chk = await c.js(CELL_TXT % json.dumps(var))
                    got = chk.get('txt', '')
                    ok = got == val
                    print(f'[{env}] {var:22s} = {val}  {"OK" if ok else "MISMATCH(" + got[:60] + ")"}')


asyncio.run(main())
