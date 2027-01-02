#!/usr/bin/env python3
"""Audit every visible sidebar row's request URL via CDP.

Usage:
    /Users/fanzuquan/miniconda3/bin/python3 audit_collection_urls.py [out.json]

Sweeps the Collections sidebar (expanding/scrolling as needed), clicks each row
with JS dispatchEvent, waits for the visible Draft.js editor text to change,
then records {row, occ, coll, url}. Rows whose URL contains {{baseUrl}},
{{None}} or a duplicated path are reported as bad.

Run it before a bulk rewrite (baseline) and after (verification).
"""
import asyncio
import json
import sys

import aiohttp

BASE = '/Users/fanzuquan/Library/Application Support/Postman'
COLLS = ['checkbox detector', 'file forwarder', 'file parser API',
         'IDP Studio 数据标注平台接口', 'idp2 API', 'layoutlm server API', 'ocr serve API']

CLICK_ROW = r'''
(async () => {
  const name = %s, nth = %d, colls = %s;
  const sel = '[data-testid="sidebar-row-name"]';
  const find = () => { let c=0; for (const e of document.querySelectorAll(sel)) { if (e.textContent.trim()===name) { if (c===nth) return e; c++; } } return null; };
  let el = find();
  if (!el) {
    const sc = [...document.querySelectorAll('div')].find(e => e.scrollHeight>e.clientHeight+20 && e.clientHeight>120 && e.getBoundingClientRect().x<330);
    if (sc) { for (let t=0; t<=sc.scrollHeight && !el; t+=Math.max(130, sc.clientHeight*0.5)) { sc.scrollTop=t; await new Promise(r=>setTimeout(r,140)); el=find(); } }
  }
  if (!el) return null;
  const all=[...document.querySelectorAll(sel)]; const idx=all.indexOf(el);
  let coll=null; for (let i=idx;i>=0;i--){ const t=all[i].textContent.trim(); if (colls.includes(t)) { coll=t; break; } }
  const r=el.getBoundingClientRect();
  const o={bubbles:true,cancelable:true,view:window,clientX:r.x+r.width/2,clientY:r.y+r.height/2};
  ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(t=>{ const Ev=t.startsWith('pointer')?PointerEvent:MouseEvent; el.dispatchEvent(new Ev(t,o)); });
  return {coll};
})()
'''

VISIBLE_EDITOR = r'''
(() => { const es=[...document.querySelectorAll('.public-DraftEditor-content')].filter(e=>e.offsetParent);
  if (!es.length) return null; return es[0].textContent.trim(); })()
'''

ROWS = r'''(() => JSON.stringify([...document.querySelectorAll('[data-testid="sidebar-row-name"]')].map(e=>e.textContent.trim())))()'''

SCROLL = r'''
(async () => {
  const sc=[...document.querySelectorAll('div')].find(e=>e.scrollHeight>e.clientHeight+20 && e.clientHeight>120 && e.getBoundingClientRect().x<330);
  if(!sc) return false;
  const b=sc.scrollTop; sc.scrollTop=b+sc.clientHeight*0.6;
  if(sc.scrollTop===b){ sc.scrollTop=0; return true; }
  return true;
})()
'''


class CDP:
    def __init__(self, ws):
        self.ws = ws
        self._id = 0

    async def send(self, method, params=None, timeout=40):
        self._id += 1
        mid = self._id
        await self.ws.send_json({'id': mid, 'method': method, 'params': params or {}})
        while True:
            m = await asyncio.wait_for(self.ws.receive(), timeout=timeout)
            raw = m.data if hasattr(m, 'data') else m
            obj = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
            if obj.get('id') == mid:
                return obj

    async def js(self, expr, ap=True):
        r = await self.send('Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': ap})
        res = r.get('result', {})
        if res.get('exceptionDetails'):
            raise RuntimeError(json.dumps(res['exceptionDetails'])[:200])
        return res.get('result', {}).get('value')


def is_bad(url):
    return ('{{baseUrl}}' in url or '{{None}}' in url or url.count('{{') > 1
            or url.count('/api/v1/') > 1)


async def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else '/Users/fanzuquan/.hermes/cache/scratch/audit_all.json'
    port = open(BASE + '/DevToolsActivePort').read().split('\n')[0].strip()
    async with aiohttp.ClientSession() as s:
        async with s.get(f'http://127.0.0.1:{port}/json') as r:
            targets = await r.json()
    page = [t for t in targets if t['type'] == 'page'][0]
    results = []
    processed = set()
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(page['webSocketDebuggerUrl'], max_msg_size=80_000_000) as ws:
            c = CDP(ws)
            for _sweep in range(40):
                rows = json.loads(await c.js(ROWS))
                seen = {}
                todo = []
                for nm in rows:
                    if not nm or len(nm) > 60:
                        continue
                    occ = seen.get(nm, 0)
                    seen[nm] = occ + 1
                    if (nm, occ) not in processed:
                        todo.append((nm, occ))
                if not todo:
                    moved = await c.js(SCROLL)
                    if not moved:
                        break
                    continue
                progressed = False
                for (nm, occ) in todo:
                    before = await c.js(VISIBLE_EDITOR)
                    info = await c.js(CLICK_ROW % (json.dumps(nm, ensure_ascii=False), occ,
                                                  json.dumps(COLLS, ensure_ascii=False)))
                    if not info:
                        continue
                    progressed = True
                    url = None
                    for _ in range(8):
                        await asyncio.sleep(0.3)
                        cur = await c.js(VISIBLE_EDITOR)
                        cur = cur if isinstance(cur, str) else ''
                        if cur and (before is None or cur != before):
                            url = cur
                            break
                    processed.add((nm, occ))
                    results.append({'row': nm, 'occ': occ, 'coll': info.get('coll'), 'url': url})
                with open(out_path, 'w') as f:
                    json.dump(results, f, ensure_ascii=False)
                if not progressed:
                    break
    with open(out_path, 'w') as f:
        json.dump(results, f, ensure_ascii=False)
    bad = [r for r in results if r['url'] and is_bad(r['url'])]
    print(json.dumps({'total': len(results), 'with_url': sum(1 for r in results if r['url']),
                      'bad': len(bad)}, ensure_ascii=False))
    for b in bad[:40]:
        print(json.dumps(b, ensure_ascii=False)[:200])


asyncio.run(main())
