#!/usr/bin/env python3
"""Publishes the next waiting post to @mokiq.lt through Meta's official Instagram API. Runs in GitHub Actions; no computer needed.
IG_TOKEN comes from the repository secrets: a system user's key from the mokiq.lt business settings.
python3 post.py [--dry]"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request, datetime, pathlib
R = pathlib.Path(__file__).parent; API = 'https://graph.facebook.com/v26.0'; KEY = os.environ.get('IG_TOKEN', ''); DRY = '--dry' in sys.argv
MEDIA = f"https://cdn.jsdelivr.net/gh/{os.environ.get('GITHUB_REPOSITORY', 'AvioXlt/mokiq-social')}@{os.environ.get('GITHUB_SHA', 'main')}/media/"
log = R / 'posted.json'; done = json.loads(log.read_text()) if log.exists() else []
T = KEY
def call(path, method='POST', **k):
    q = urllib.parse.urlencode({**k, 'access_token': T}); u = path if path.startswith('http') else f'{API}/{path}'
    req = urllib.request.Request(u + ('?' + q if method == 'GET' else ''), data=q.encode() if method == 'POST' else None, method=method)
    try: return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e: raise SystemExit(f"Instagram said {e.code}: {e.read().decode()[:400].replace(T, '***')}")
def ready(i):
    for _ in range(40):
        s = call(i, 'GET', fields='status_code,status')
        if s.get('status_code') == 'FINISHED': return i
        if s.get('status_code') in ('ERROR', 'EXPIRED'): raise SystemExit(f'Media was refused: {s}')
        time.sleep(8)
    raise SystemExit('Media took too long')
# GitHub starts timed runs late or skips them, so it is woken every half hour and posts only if a slot is due.
import os, datetime as _d, zoneinfo as _z
SLOTS = ['10:07', '15:22', '19:42']
if os.environ.get('GITHUB_EVENT_NAME') == 'schedule':
    _n = _d.datetime.now(_z.ZoneInfo('Europe/Vilnius')); _l = json.loads((R / 'posted.json').read_text())
    _p = [_d.datetime.fromisoformat(str(x['at']).replace('Z', '+00:00')).astimezone(_n.tzinfo) for x in _l if x.get('at')]
    _due = [t for t in SLOTS if t <= _n.strftime('%H:%M')]
    if not _due or any(p.date() == _n.date() and p.strftime('%H:%M') >= _due[-1] for p in _p): print('nothing due'); sys.exit()
if (R / 'PAUSED').exists(): print('Paused: delete the PAUSED file to go on.'); sys.exit()
ids = {x['id'] for x in done}; wait = [p for p in sorted((R / 'queue').glob('*.json')) if p.stem not in ids]
if not wait: raise SystemExit('The queue is empty.')
P = json.loads(wait[0].read_text()); urls = [P['src']] if P.get('src') else [MEDIA + m for m in P['media']]
if DRY: print(P['id'], P['kind'], len(wait), 'waiting', urls[0], '\n' + P['caption']); sys.exit()
mine = [x for x in call('me/assigned_instagram_accounts', 'GET', fields='id,username').get('data', []) if x.get('username') == 'mokiq.lt']
if not mine: raise SystemExit('This key cannot see @mokiq.lt, not posting.')
u = mine[0]['id']
if P['kind'] == 'reel': c = call(f'{u}/media', media_type='REELS', video_url=urls[0], caption=P['caption'], share_to_feed='true')['id']
else: c = call(f'{u}/media', media_type='CAROUSEL', caption=P['caption'], children=','.join(ready(call(f'{u}/media', image_url=x, is_carousel_item='true')['id']) for x in urls))['id']
r = call(f'{u}/media_publish', creation_id=ready(c))
done.append({'id': P['id'], 'ig': r['id'], 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'kind': P['kind'], 'topic': P.get('topic')}); log.write_text(json.dumps(done, indent=0))
tt = {x['id'] for x in json.loads((R / 'tiktok.json').read_text())}
if P['id'] in tt or P['kind'] != 'reel': wait[0].unlink()  # TikTok still needs the others
[(R / 'media' / m).unlink(missing_ok=True) for m in P.get('media', [])]
print('posted', P['id'], 'left', len(wait) - 1)
