#!/usr/bin/env python3
"""Tables from obscura_bench.mjs results. Run: python3 obscura_summary.py results.jsonl > summary.md

Medians with lowest-highest. Real sites: each site's median over its runs first, then the median over sites that all
three browsers loaded in every run, so a browser can't look faster by failing on slow pages.
"""
import json, sys
from collections import defaultdict
from statistics import median

R = [json.loads(l) for l in open(sys.argv[1])]
E = ['obscura', 'headless-shell', 'chrome']
rng = lambda v, u='': f'{median(v):,.0f}{u} ({min(v):,.0f}-{max(v):,.0f})' if v else '-'
head = lambda first: print(f'| {first} | ' + ' | '.join(E) + ' |\n|---|' + '--:|' * len(E))
def pick(mode, **k): return [r for r in R if r['mode'] == mode and all(r.get(a) == b for a, b in k.items())]

print('## Cold start: new process per page, ms\n'); head('page')
for pg in ('static', 'js+fetch'):
    print(f'| {pg} | ' + ' | '.join(rng([r['ms'] for r in pick('cold', engine=e, page=pg) if r['ok']]) + f" ok {sum(r['ok'] for r in pick('cold', engine=e, page=pg))}/{len(pick('cold', engine=e, page=pg))}" for e in E) + ' |')
print('\n## Kept open, local pages, ms from goto to the content being there\n'); head('page')
print('| starting the browser | ' + ' | '.join(rng([r['start_ms'] for r in R if r.get('page') == '(start)' and r['engine'] == e]) for e in E) + ' |')
for pg in ('static', 'js+fetch'):
    for f in ('ready', 'load'):
        print(f'| {pg}, {f} | ' + ' | '.join(rng([r[f] for r in pick('warm', engine=e, page=pg) if r['ok'] and r[f] is not None]) for e in E) + ' |')
print('\n## Memory, MB (rounds where a page failed are left out of the five-page rows)\n'); head('state')
for f in ('idle_mb', 'five_pages_mb', 'processes', 'pages_ok'):
    print(f'| {f} | ' + ' | '.join(rng([r[f] for r in pick('memory', engine=e) if r['pages_ok'] == 5 or f in ('idle_mb', 'pages_ok')]) for e in E) + ' |')
S = defaultdict(lambda: defaultdict(list))
for r in pick('real'):
    if r['page'] != '(start)' and 'run' in r and 'ok' in r: S[r['page']][r['engine']].append(r)
print('\n## Real websites: ms until the content is there (median of runs; n/N = runs that got it)\n'); head('site')
for s, d in S.items():
    c = []
    for e in E:
        ok = [r['ready'] for r in d[e] if r['ok']]
        c.append((f'{median(ok):,.0f}' if ok else 'never') + (f' ({len(ok)}/{len(d[e])})' if len(ok) < len(d[e]) else ''))
    print(f'| {s} | ' + ' | '.join(c) + ' |')
full = [s for s, d in S.items() if all(d[e] and all(r['ok'] for r in d[e]) for e in E)]
med = {f: {e: [median([r[f] for r in S[s][e] if r[f] is not None] or [30000]) for s in full] for e in E} for f in ('ready', 'load')}
print(f'\n{len(S)} sites; all three browsers got the content every time on {len(full)}. On those:\n'); head('median over sites')
for f in ('ready', 'load'): print(f'| {f}, ms | ' + ' | '.join(f'{median(med[f][e]):,.0f}' for e in E) + ' |')
print('| sites with content in every run | ' + ' | '.join(f"{sum(bool(d[e]) and all(r['ok'] for r in d[e]) for d in S.values())}/{len(S)}" for e in E) + ' |')
for o in E[1:]:
    q = [a / b for a, b in zip(med['ready']['obscura'], med['ready'][o])]
    print(f'\nObscura time / {o} time per site: median {median(q):.2f}x, {min(q):.2f}-{max(q):.2f}; Obscura faster on {sum(x < 1 for x in q)} of {len(q)}.')
print('\n## Misses\n')
for s, d in S.items():
    for e in E:
        for r in d[e]:
            if not r['ok']: print(f"- {s}, {e}, run {r['run']}: status {r.get('status')}, load {r.get('load')}, {r.get('error', '')} saw: {r.get('saw')}")
