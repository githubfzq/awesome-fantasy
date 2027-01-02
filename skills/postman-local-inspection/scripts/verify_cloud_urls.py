#!/usr/bin/env python3
"""
Verify every request/example URL in the workspace collections via the cloud
API (authoritative - the local IndexedDB is only a cache).

Fetches items CONCURRENTLY (12 workers). Serial fetching of ~476 items
exceeds a 5 min timeout, so concurrency is required.

Usage:
  /Users/fanzuquan/miniconda3/bin/python3 verify_cloud_urls.py
"""
import asyncio, json, re, sys

PROXY = 'https://bifrost-https-v4.gw.postman.com/ws/proxy'
CDP_PORT_FILE = '/Users/fanzuquan/Library/Application Support/Postman/DevToolsActivePort'
OUT = '/Users/fanzuquan/.hermes/cache/scratch/cloud_verify.json'
KNOWN_VARS = {'checkboxUrl', 'fileForwarderUrl', 'docParserUrl', 'idpStudioUrl',
              'idp2BaseUrl', 'layoutUrl', 'ocrUrl'}


async def read_credentials():
    import aiohttp
    port = open(CDP_PORT_FILE).read().split('\n')[0].strip()
    async with aiohttp.ClientSession() as s:
        async with s.get(f'http://127.0.0.1:{port}/json') as r:
            targets = await r.json()
    page = [t for t in targets if t['type'] == 'page'][0]
    expr = r'''
      (async () => {
        const db = await new Promise((res,rej)=>{
          const q=indexedDB.open('postman-app');
          q.onsuccess=()=>res(q.result); q.onerror=()=>rej(q.error);});
        const tx=db.transaction('users','readonly');
        const os=tx.objectStore('users');
        const vals=await new Promise((res)=>{const rq=os.getAll();rq.onsuccess=()=>res(rq.result);rq.onerror=()=>res([]);});
        const u=vals[0]; if(!u||!u.auth) return JSON.stringify({err:'no-user'});
        const tok=u.auth.access_token;
        const team=(u.organizations&&u.organizations[0]&&u.organizations[0].id)||'';
        const ws=(await indexedDB.databases()).map(d=>d.name).filter(n=>n.includes('-Cloud-'))[0];
        const workspaceId=ws?(ws.split('-')[1]):'';
        const proxy='https://bifrost-https-v4.gw.postman.com/ws/proxy';
        const H={'content-type':'application/json','x-access-token':tok,
                 'x-entity-team-id':team,'x-app-version':'12.42.3','x-entity-type':'collection'};
        const res=await fetch(proxy,{method:'POST',headers:H,body:JSON.stringify({
          service:'collection',method:'GET',path:'/v3/collections/?workspace='+workspaceId})});
        const j=await res.json();
        const data=j.data;
        const list=Array.isArray(data)?data:(data&&Array.isArray(data.collections)?data.collections:[]);
        return JSON.stringify({tok, team, workspaceId, colls:list.map(c=>({id:c.id,name:c.name}))});
      })()
    '''
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(page['webSocketDebuggerUrl'], max_msg_size=80_000_000) as ws:
            await ws.send_json({'id': 1, 'method': 'Runtime.evaluate',
                                'params': {'expression': expr, 'returnByValue': True,
                                           'awaitPromise': True}})
            while True:
                m = await ws.receive()
                raw = m.data if hasattr(m, 'data') else m
                obj = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
                if obj.get('id') == 1:
                    break
    res = obj.get('result', {})
    if res.get('exceptionDetails'):
        raise RuntimeError(json.dumps(res['exceptionDetails'])[:300])
    return json.loads(res['result']['result']['value'])


async def main():
    import aiohttp
    creds = await read_credentials()
    if creds.get('err'):
        print('credential read failed:', creds); return
    sem = asyncio.Semaphore(12)

    async with aiohttp.ClientSession() as sess:
        async def call(method, path, et=None):
            h = {'content-type': 'application/json', 'x-access-token': creds['tok'],
                 'x-entity-team-id': creds['team'], 'x-app-version': '12.42.3'}
            if et:
                h['x-entity-type'] = et
            async with sess.post(PROXY, headers=h,
                                 json={'service': 'collection', 'method': method, 'path': path},
                                 timeout=aiohttp.ClientTimeout(total=40)) as r:
                t = await r.text()
                try:
                    return r.status, json.loads(t)
                except Exception:
                    return r.status, t

        plan = []
        for c in creds['colls']:
            seen = set()

            async def walk(pid, cname):
                st, j = await call('GET', f'/v3/collections/{pid}/items/', 'collection')
                kids = (j.get('data') or []) if st == 200 and isinstance(j, dict) else []
                for ch in kids:
                    iid, kind = ch.get('id'), ch.get('$kind')
                    if not iid or iid in seen:
                        continue
                    seen.add(iid)
                    if kind == 'collection':
                        await walk(iid, cname)
                    elif kind in ('http-request', 'http-example'):
                        plan.append((c['id'], cname, iid, kind))

            await walk(c['id'], c['name'])

        async def fetch(item):
            cid, cname, iid, kind = item
            async with sem:
                st, j = await call('GET', f'/v3/collections/{cid}/items/{iid}', kind)
            if st == 200 and isinstance(j, dict) and j.get('data'):
                d = j['data']
                return {'coll': cname, 'kind': kind, 'id': iid,
                        'name': d.get('name'), 'url': d.get('url') or ''}
            return {'coll': cname, 'kind': kind, 'id': iid, 'name': None,
                    'url': None, 'err': st}

        print('items to verify:', len(plan), flush=True)
        rows = []
        B = 60
        for i in range(0, len(plan), B):
            rows.extend(await asyncio.gather(*[fetch(x) for x in plan[i:i + B]]))
            print('  verified', len(rows), flush=True)
            json.dump(rows, open(OUT, 'w'), ensure_ascii=False, indent=1)

    bad = []
    for r in rows:
        u = r.get('url') or ''
        if not u:
            continue
        m = re.match(r'^\{\{(\w+)\}\}', u)
        if ('{{baseUrl}}' in u or '{{None}}' in u or u.count('{{') > 1
                or u.count('/api/v1/') > 1 or u.count('?') > 1
                or (m and m.group(1) not in KNOWN_VARS)):
            bad.append(r)
    print('TOTAL:', len(rows), '| STILL BAD:', len(bad))
    for b in bad[:30]:
        print('  ', b['coll'][:20], '|', str(b['name'])[:30], '|', b['url'][:90])
    print('report:', OUT)


asyncio.run(main())
