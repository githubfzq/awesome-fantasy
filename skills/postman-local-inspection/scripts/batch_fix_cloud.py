#!/usr/bin/env python3
"""
Batch-fix Postman collection request URLs via Postman's own cloud API
(bifrost proxy + JSON Patch). Replaces GUI row-by-row editing.

Why this path: GUI cannot reach http-example nodes, and editing a
'Successful Response' row actually edits the PARENT request, which
duplicates/corrupts URLs. The API can address every item by id.

Usage:
  /Users/fanzuquan/miniconda3/bin/python3 batch_fix_cloud.py \
      --map var_map.json [--dry-run] [--verify]

var_map.json format:
  {"IDP Studio 数据标注平台接口": "idpStudioUrl",
   "idp2 API": "idp2BaseUrl", ...}

With no --map, falls back to PATH_OVERRIDE rules only.

Requires the Postman app running with a CDP port (see SKILL.md).
"""
import argparse, asyncio, json, os, re, sys

PROXY = 'https://bifrost-https-v4.gw.postman.com/ws/proxy'
CDP_PORT_FILE = '/Users/fanzuquan/Library/Application Support/Postman/DevToolsActivePort'
OUT = '/Users/fanzuquan/.hermes/cache/scratch/batch_fix_result.json'

# path fragment -> variable name (checked before the collection default)
PATH_OVERRIDE = [
    ('/api/v1/docparser', 'idp2BaseUrl'),
    ('/api/v1/idp2/', 'idp2BaseUrl'),
    ('/api/v1/benchmark/', 'idp2BaseUrl'),
    ('/api/v1/devops/', 'idp2BaseUrl'),
    ('/api/v1/tool/', 'idp2BaseUrl'),
    ('/api/v1/text-parser/', 'idp2BaseUrl'),
    ('/general_ocr', 'ocrUrl'),
    ('/checkbox_detector', 'checkboxUrl'),
    ('/testbed', 'checkboxUrl'),
    ('/upload-file', 'fileForwarderUrl'),
    ('/file_forwarder', 'fileForwarderUrl'),
    ('/infer_return_dict', 'layoutUrl'),
    ('/comidity_classify', 'layoutUrl'),
    ('/infer_parser', 'docParserUrl'),
    ('/png2markdown', 'docParserUrl'),
    ('/one_data_ai', 'docParserUrl'),
    ('/document_parser', 'docParserUrl'),
    ('/new_parser', 'docParserUrl'),
    ('/convert_to_pdf', 'docParserUrl'),
    ('/convert/', 'docParserUrl'),
    ('/file2html', 'docParserUrl'),
    ('/disk-usage', 'docParserUrl'),
    ('/fill-shm', 'docParserUrl'),
    ('/api/v1/', 'idpStudioUrl'),
    ('/api/open/', 'idpStudioUrl'),
]
KNOWN_VARS = {'checkboxUrl', 'fileForwarderUrl', 'docParserUrl', 'idpStudioUrl',
              'idp2BaseUrl', 'layoutUrl', 'ocrUrl'}


# ---------- CDP: read token + collection list from the running app ----------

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
        const ws=(await indexedDB.databases()).map(d=>d.name)
          .filter(n=>n.includes('-Cloud-'))[0];
        const workspaceId=ws?(ws.split('-')[1]):'';
        const proxy='https://bifrost-https-v4.gw.postman.com/ws/proxy';
        const H={'content-type':'application/json','x-access-token':tok,
                 'x-entity-team-id':team,'x-app-version':'12.42.3','x-entity-type':'collection'};
        const res=await fetch(proxy,{method:'POST',headers:H,body:JSON.stringify({
          service:'collection',method:'GET',path:'/v3/collections/?workspace='+workspaceId})});
        const j=await res.json();
        const data=j.data;
        const list=Array.isArray(data)?data:(data&&Array.isArray(data.collections)?data.collections:[]);
        return JSON.stringify({tok, team, workspaceId, status:res.status,
          colls:list.map(c=>({id:c.id,name:c.name}))});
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


# ---------- cloud API client ----------

class API:
    def __init__(self, tok, team):
        self.tok = tok; self.team = team; self.sess = None

    async def start(self):
        import aiohttp
        self.sess = aiohttp.ClientSession()

    async def close(self):
        await self.sess.close()

    async def call(self, method, path, et=None, body=None):
        h = {'content-type': 'application/json', 'x-access-token': self.tok,
             'x-entity-team-id': self.team, 'x-app-version': '12.42.3'}
        if et:
            h['x-entity-type'] = et
        payload = {'service': 'collection', 'method': method, 'path': path}
        if body is not None:
            payload['body'] = body
        async with self.sess.post(PROXY, headers=h, json=payload,
                                  timeout=aiohttp.ClientTimeout(total=40)) as r:
            txt = await r.text()
            try:
                return r.status, json.loads(txt)
            except Exception:
                return r.status, txt

    async def children(self, cid):
        st, j = await self.call('GET', f'/v3/collections/{cid}/items/', 'collection')
        return (j.get('data') or []) if st == 200 and isinstance(j, dict) else []

    async def item(self, cid, iid, et):
        st, j = await self.call('GET', f'/v3/collections/{cid}/items/{iid}', et)
        return j.get('data') if st == 200 and isinstance(j, dict) else None

    async def patch_url(self, cid, iid, et, newurl):
        body = [{'op': 'replace', 'path': '/url', 'value': newurl}]
        return await self.call('PATCH', f'/v3/collections/{cid}/items/{iid}', et, body)


# ---------- url helpers ----------

def clean_path(u):
    """Strip leading {{var}} and cut appended garbage tails."""
    p = re.sub(r'^\{\{\w+\}\}', '', u)
    changed = True
    while changed:
        changed = False
        for frag in ['/api/v1/', '/api/open/', '/api/v1/docparser', '/api/v1/idp2',
                     '/api/v1/tool', '/api/v1/benchmark', '/api/v1/devops', '/api/v1/text-parser']:
            i = p.find(frag)
            if i >= 0:
                j = p.find(frag, i + len(frag))
                if j > i:
                    p = p[:j]; changed = True
        if p.count('?') > 1:
            p = p[:p.find('?', p.find('?') + 1)]; changed = True
        if '{{' in p:
            p = p[:p.find('{{')]; changed = True
    return p


def target_for(url, coll_var):
    p = clean_path(url)
    var = None
    for frag, v in PATH_OVERRIDE:
        if frag in p:
            var = v; break
    if not var:
        var = coll_var
    if not var:
        return None
    return '{{%s}}%s' % (var, p)


def is_bad(url):
    """Polluted or legacy-placeholder URL."""
    if not url:
        return False
    if '{{baseUrl}}' in url or '{{None}}' in url:
        return True
    if url.count('{{') > 1:
        return True
    for frag in ['/api/v1/', '/api/open/', '/api/v1/docparser']:
        if url.count(frag) > 1:
            return True
    if url.count('?') > 1:
        return True
    m = re.match(r'^\{\{(\w+)\}\}', url)
    if m and m.group(1) not in KNOWN_VARS:
        return True
    return False


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', help='JSON file: collection name -> variable name')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--out', default=OUT)
    args = ap.parse_args()

    collmap = {}
    if args.map:
        collmap = json.load(open(args.map))

    creds = await read_credentials()
    if creds.get('err'):
        print('credential read failed:', creds); return
    print('workspace:', creds['workspaceId'], '| collections:', len(creds['colls']))

    api = API(creds['tok'], creds['team'])
    await api.start()
    log = {'fixed': [], 'skipped': [], 'errors': [], 'collections': []}

    for c in creds['colls']:
        cid, cname = c['id'], c['name']
        coll_var = collmap.get(cname)
        seen, reqs = set(), []

        async def walk(pid):
            for ch in await api.children(pid):
                iid, kind = ch.get('id'), ch.get('$kind')
                if not iid or iid in seen:
                    continue
                seen.add(iid)
                if kind == 'collection':
                    await walk(iid)
                elif kind in ('http-request', 'http-example'):
                    reqs.append((iid, kind))

        await walk(cid)
        cfix = 0
        for iid, kind in reqs:
            item = await api.item(cid, iid, kind)
            if not item:
                log['errors'].append({'id': iid, 'why': 'get-item-failed'})
                continue
            url = item.get('url') or ''
            if not is_bad(url):
                continue
            target = target_for(url, coll_var)
            if not target:
                log['skipped'].append({'id': iid, 'name': item.get('name'),
                                       'url': url[:120], 'why': 'no-target'})
                continue
            if args.dry_run:
                log['fixed'].append({'coll': cname, 'id': iid, 'kind': kind,
                                     'name': item.get('name'), 'old': url[:140],
                                     'new': target, 'dry': True})
                cfix += 1
                continue
            st, resp = await api.patch_url(cid, iid, kind, target)
            if st == 200:
                cfix += 1
                log['fixed'].append({'coll': cname, 'id': iid, 'kind': kind,
                                     'name': item.get('name'), 'old': url[:140],
                                     'new': target})
            else:
                log['errors'].append({'id': iid, 'name': item.get('name'),
                                      'status': st, 'resp': str(resp)[:160]})
            if len(log['fixed']) % 10 == 0:
                json.dump(log, open(args.out, 'w'), ensure_ascii=False, indent=1)
        log['collections'].append({'name': cname, 'items': len(reqs), 'fixed': cfix})
        print(f'{cname}: {len(reqs)} items, {cfix} fixed', flush=True)
        json.dump(log, open(args.out, 'w'), ensure_ascii=False, indent=1)

    await api.close()
    print(json.dumps({'fixed': len(log['fixed']), 'skipped': len(log['skipped']),
                      'errors': len(log['errors'])}, ensure_ascii=False))
    for e in log['errors'][:10]:
        print('ERR', json.dumps(e, ensure_ascii=False)[:200])
    for s in log['skipped'][:10]:
        print('SKIP', json.dumps(s, ensure_ascii=False)[:200])


asyncio.run(main())
