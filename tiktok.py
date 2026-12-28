#!/usr/bin/env python3
"""Hands the next videos to Buffer, which publishes them on TikTok @mokiq.lt. Runs once a day in GitHub Actions; no computer needed.
BUFFER_KEY comes from the repository secrets (scopes: posts, account, assets:read, assets:write).
python3 tiktok.py          fills Buffer up to 10 waiting posts, 1 a day
python3 tiktok.py --one    publishes one video right now (for a test)
python3 tiktok.py --dry    shows the plan, sends nothing"""
import base64, datetime as D, json, os, pathlib, sys, urllib.error, urllib.request, zoneinfo
# 1 a day since 2026-12-28: at 10 a day most posts got 1-5 views, before that every post got 278 or more (mokiq TikTok analysis in the vault)
R = pathlib.Path(__file__).parent; KEY = os.environ.get('BUFFER_KEY', ''); VNO = zoneinfo.ZoneInfo('Europe/Vilnius')
TIMES = ['19:12']; DAYS = 7; ROOM = 7; ONE = '--one' in sys.argv; DRY = '--dry' in sys.argv  # Buffer's free plan holds 10 waiting posts
log = R / 'tiktok.json'; done = json.loads(log.read_text()) if log.exists() else []
def http(url, data, head):
    req = urllib.request.Request(url, data=data, headers={'Authorization': 'Bearer ' + KEY, 'User-Agent': 'mokiq-social', **head})
    try: return json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e: raise SystemExit(f"Buffer said {e.code}: {e.read().decode()[:400].replace(KEY or '-', '***')}")
def gql(q, **v):
    r = http('https://api.buffer.com', json.dumps({'query': q, 'variables': v}).encode(), {'Content-Type': 'application/json'})
    if r.get('errors'): raise SystemExit(f"Buffer refused: {json.dumps(r['errors'])[:500]}")
    return r['data']
def upload(P, org):
    f = pathlib.Path(P['id'] + '.mp4'); b = urllib.request.urlopen(P['src'], timeout=120).read() if P.get('src') else (R / 'media' / P['media'][0]).read_bytes(); m = lambda s: base64.b64encode(s.encode()).decode()
    a = http('https://uploads.buffer.com/uploads', b, {'Tus-Resumable': '1.0.0', 'Content-Type': 'application/offset+octet-stream', 'Upload-Metadata': f'filename {m(f.name)},organizationId {m(org)}', 'Upload-Length': str(len(b))})
    return a['id']
def caption(P): return P['caption'].replace('Daugiau tokių užduočių rasi mokiq.lt, nuoroda profilyje.', 'Daugiau tokių užduočių: mokiq.lt')
if (R / 'PAUSED').exists() or (R / 'PAUSED_TIKTOK').exists(): print('Paused: delete the PAUSED file to go on.'); sys.exit()
now = D.datetime.now(D.timezone.utc); used = {x['id'] for x in done}; taken = {x['at'] for x in done}
wait = [P for P in (json.loads(p.read_text()) for p in sorted((R / 'queue').glob('*.json'))) if P['kind'] == 'reel' and P['id'] not in used]
slots = [None] if ONE else [s for d in range(DAYS) for t in TIMES for s in [D.datetime.combine((now.astimezone(VNO) + D.timedelta(d)).date(), D.time.fromisoformat(t), VNO).astimezone(D.timezone.utc)] if s > now + D.timedelta(minutes=20)]
plan = [(s and s.isoformat(timespec='seconds').replace('+00:00', 'Z'), P) for s, P in zip([s for s in slots if s is None or s.isoformat(timespec='seconds').replace('+00:00', 'Z') not in taken], wait)]
if not ONE: plan = plan[:max(0, ROOM - sum(x['at'] > now.isoformat(timespec='seconds').replace('+00:00', 'Z') for x in done))]
if DRY:
    for s, P in plan: print(s or 'now', P['id'], caption(P).split('\n')[0])
    print(len(wait), 'videos waiting'); sys.exit()
if not wait: raise SystemExit('No videos left for TikTok.')
ch = [(o['id'], c) for o in gql('query { account { organizations { id } } }')['account']['organizations'] for c in gql('query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id name service isQueuePaused } }', o=o['id'])['channels'] if c['service'] == 'tiktok' and c['name'].lstrip('@') == 'mokiq.lt']
if len(ch) != 1: raise SystemExit('Buffer does not have exactly one TikTok channel called mokiq.lt, not posting.')
org, c = ch[0]
bad = gql('query($o: OrganizationId!, $c: [ChannelId!]) { posts(input: {organizationId: $o, filter: {channelIds: $c, status: [error]}}) { edges { node { id dueAt error { message } } } } }', o=org, c=[c['id']])['posts']['edges'] or []
M = 'mutation($i: CreatePostInput!) { createPost(input: $i) { ... on PostActionSuccess { post { id status dueAt } } ... on MutationError { message } } }'
for s, P in plan:
    i = {'text': caption(P), 'channelId': c['id'], 'schedulingType': 'automatic', 'mode': 'customScheduled' if s else 'shareNow', 'needsApproval': False,
         'assets': [{'video': {'id': upload(P, org), 'metadata': {'thumbnailOffset': 1500}}}], 'metadata': {'tiktok': {'isBrandOrganic': bool(P.get('promo'))}}}  # Rapol, 2026-12-23: label off; set promo only for posts that advertise mokiq itself
    if s: i['dueAt'] = s
    r = gql(M, i=i)['createPost']
    if not r.get('post'): raise SystemExit(f"Buffer did not take {P['id']}: {r.get('message')}")
    done.append({'id': P['id'], 'buffer': r['post']['id'], 'at': s or now.isoformat(timespec='seconds').replace('+00:00', 'Z')}); log.write_text(json.dumps(done, indent=0)); print('given to Buffer', P['id'], s or 'now')
new = [e['node'] for e in bad if (e['node'].get('dueAt') or '') > (now - D.timedelta(days=2)).isoformat()]
if new: raise SystemExit('TikTok refused earlier posts: ' + json.dumps(new, ensure_ascii=False)[:500])
