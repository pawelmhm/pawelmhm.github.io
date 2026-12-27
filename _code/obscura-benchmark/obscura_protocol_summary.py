#!/usr/bin/env python3
"""Is HTTP/2 the reason? Medians per site from `obscura_bench.mjs real --engines ... --protocols`, over sites every engine loaded.

    python3 obscura_protocol_summary.py <results.jsonl> --out <file.md>

First engine in the file is the baseline for the ratios. Failed visits are dropped and counted.
"""
import argparse, json, statistics as st
from collections import defaultdict
p = argparse.ArgumentParser(); p.add_argument('file'); p.add_argument('--out', required=True); a = p.parse_args()
D, bad, proto, E = defaultdict(list), defaultdict(int), defaultdict(lambda: defaultdict(int)), []
for l in open(a.file):
    r = json.loads(l); e = r['engine']
    if e not in E: E.append(e)
    if r.get('page') == '(start)' or r.get('dropped'): continue
    if not r.get('ok'): bad[e] += 1; continue
    D[e, r['page']].append(r)
    for k, v in json.loads(r.get('protocols') or '{}').items(): proto[e][k] += v
pages = [x for x in dict.fromkeys(k[1] for k in D) if all(D.get((e, x)) for e in E)]
o = [f'# Load times by HTTP version, {len(pages)} sites every engine loaded', '']
for f, name in (('ready', 'Content ready'), ('load', 'Load event')):
    M = {(e, x): st.median(v) for e in E for x in pages if (v := [r[f] for r in D[e, x] if r.get(f)])}
    ps = [x for x in pages if all((e, x) in M for e in E)]
    o += [f'## {name}, ms (median of visits)', '', '| Site | ' + ' | '.join(E) + ' |', '|---|' + '--:|' * len(E)] + [f'| {x} | ' + ' | '.join(f'{M[e, x]:.0f}' for e in E) + ' |' for x in ps]
    o += ['| **median of sites** | ' + ' | '.join(f'**{st.median(M[e, x] for x in ps):.0f}**' for e in E) + ' |', '']
    for e in E[1:]: q = [M[e, x] / M[E[0], x] for x in ps]; o.append(f'- {e} / {E[0]}: median ratio {st.median(q):.2f}, slower on {sum(v > 1 for v in q)} of {len(q)} sites')
    o.append('')
o += ['Failed visits: ' + ', '.join(f'{e} {bad[e]}' for e in E), '', 'Requests by protocol: ' + '; '.join(f'{e} {dict(proto[e])}' for e in E)]
open(a.out, 'w').write('\n'.join(o) + '\n'); print('\n'.join(o))
