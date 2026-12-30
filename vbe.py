#!/usr/bin/env python3
"""Publishes the VBE question reels to @mokiq.lt on Instagram, all that are waiting in vbe.json, one after another. Started by hand (workflow "vbe").
Rapol, 2026-12-30: post these at once, on TikTok (through Buffer) and Instagram. PAUSED still stops the old timed queue."""
import json, os, pathlib, time, urllib.error, urllib.parse, urllib.request, datetime
R = pathlib.Path(__file__).parent; API = 'https://graph.facebook.com/v26.0'; T = os.environ['IG_TOKEN']; J = R / 'vbe.json'; Q = json.loads(J.read_text())
def call(path, method='POST', **k):
    q = urllib.parse.urlencode({**k, 'access_token': T}); u = f'{API}/{path}'
    req = urllib.request.Request(u + ('?' + q if method == 'GET' else ''), data=q.encode() if method == 'POST' else None, method=method)
    try: return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e: raise RuntimeError(f"Instagram said {e.code}: {e.read().decode()[:400].replace(T, '***')}")
mine = [x for x in call('me/assigned_instagram_accounts', 'GET', fields='id,username').get('data', []) if x.get('username') == 'mokiq.lt']
if not mine: raise SystemExit('This key cannot see @mokiq.lt, not posting.')
u = mine[0]['id']; print('limit', call(f'{u}/content_publishing_limit', 'GET', fields='config,quota_usage')); bad = 0
for P in Q:
    if P.get('ig'): continue
    try:
        c = call(f'{u}/media', media_type='REELS', video_url=P['src'], caption=P['caption'], share_to_feed='true', thumb_offset='300', is_ai_generated='true')['id']
        for _ in range(60):
            s = call(c, 'GET', fields='status_code,status')
            if s.get('status_code') == 'FINISHED': break
            if s.get('status_code') in ('ERROR', 'EXPIRED'): raise RuntimeError(f'Media was refused: {s}')
            time.sleep(6)
        else: raise RuntimeError('Media took too long')
        P['ig'] = call(f'{u}/media_publish', creation_id=c)['id']; P['at'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'); J.write_text(json.dumps(Q, ensure_ascii=False, indent=0)); print('posted', P['id'], P['ig'], flush=True)
    except RuntimeError as e:
        bad += 1; print('FAILED', P['id'], e, flush=True)
        if bad > 2: break
raise SystemExit(bad)
