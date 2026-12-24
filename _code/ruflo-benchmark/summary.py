"""Read trial.sh results:  summary.py <result dir>...   |   summary.py --room <results dir> (exit 1 if the 5-hour window is over 80% used)
Cost is Claude Code's own list-price figure, helpers included. "5h" and "week" are the change in plan usage between the first and last
reading in the run (whole percents, rounded, and anything else you do with Claude at the time counts too). "elsewhere" = tokens in
sessions other than the main one, such as background workers."""
import collections, glob, json, os, re, statistics as st, sys, time
from pathlib import Path


def events(p): return [json.loads(l) for l in open(p) if l.startswith('{')]
def windows(ev): return [e['rate_limit_info']['unifiedWindows'] for e in ev if e.get('type') == 'rate_limit_event' and 'unifiedWindows' in e.get('rate_limit_info', {})]


if sys.argv[1] == '--room':
    last = max(glob.glob(sys.argv[2] + '/[0-9]*/stream.jsonl'), key=os.path.getmtime, default=None)
    w = windows(events(last)) if last else []
    if w and w[-1]['five_hour']['resetsAt'] > time.time() and w[-1]['five_hour']['utilization'] > .8: print('5-hour window over 80% used: stopped, run the round again after it resets'); sys.exit(1)
    sys.exit(0)
rows = []
for d in map(Path, sys.argv[1:]):
    if d.name.endswith('.tmp'): continue
    ev = events(d / 'stream.jsonl'); r = next((e for e in ev if e.get('type') == 'result'), {}); w = windows(ev); init = next((e for e in ev if e.get('subtype') == 'init'), {})
    use = {m: sum(u.get(k, 0) for k in ('inputTokens', 'outputTokens', 'cacheReadInputTokens', 'cacheCreationInputTokens')) for m, u in (r.get('modelUsage') or {}).items()}
    calls = [b for e in ev if e.get('type') == 'assistant' for b in e['message']['content'] if b.get('type') == 'tool_use']
    helpers = [f"{b['input'].get('subagent_type', '?')}:{b['input'].get('model', '-')}" for b in calls if b['name'] in ('Agent', 'Task')]
    delta = lambda k: round(100 * (w[-1][k]['utilization'] - w[0][k]['utilization'])) if w and w[-1][k]['resetsAt'] == w[0][k]['resetsAt'] else None
    main, other = r.get('session_id'), 0
    for f in (d / 'sessions').rglob('*.jsonl'):
        seen = set()
        for l in open(f):
            try: e = json.loads(l)
            except ValueError: continue
            m = e.get('message') or {}
            if e.get('sessionId') not in (None, main) and isinstance(m, dict) and m.get('usage') and m.get('id') not in seen:
                seen.add(m.get('id')); other += sum(v for k, v in m['usage'].items() if k in ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'))
    score = re.search(r'SCORE (\S+) (\S+)', (d / 'hidden.txt').read_text()); own = re.search(r'Ran (\d+)', (d / 'own.txt').read_text())
    row = dict(run=d.name, arm=d.name.split('-')[1], cost=r.get('total_cost_usd') or 0, tokens=sum(use.values()), models={k: v for k, v in use.items()}, h5=delta('five_hour'), week=delta('seven_day'),
               minutes=(int((d / 'end').read_text()) - int((d / 'start').read_text())) / 60, tickets=score[1] if score else '?', tests=score[2] if score else '?', own=own[1] if own else '?', helpers=len(helpers),
               ruflo_calls=sum(b['name'].startswith('mcp__') for b in calls), denied=len(r.get('permission_denials') or []), end=r.get('subtype', 'no result'), elsewhere=other, plugins=len(init.get('plugins', [])), agents=len(init.get('agents', [])))
    rows.append(row)
    print(f"{row['run']:9} ${row['cost']:.2f} {row['tokens']:>10,} tok  5h {row['h5']}  week {row['week']}  {row['minutes']:.1f} min  tickets {row['tickets']}  tests {row['tests']}  own {row['own']}  helpers {row['helpers']} {dict(collections.Counter(helpers))}"
          f"  mcp calls {row['ruflo_calls']}  denied {row['denied']}  {row['end']}  elsewhere {other:,}  plugins {row['plugins']} agents {row['agents']}\n          {row['models']}")
if len(rows) > 3:
    print('\nmedian per arm (range)')
    for a in ('plain', 'ruflo', 'swarm'):
        c = [r for r in rows if r['arm'] == a]
        if c: print(f"{a:6} n={len(c)} ${st.median(r['cost'] for r in c):.2f} ({min(r['cost'] for r in c):.2f}-{max(r['cost'] for r in c):.2f})  {st.median(r['tokens'] for r in c):,.0f} tok  {st.median(r['minutes'] for r in c):.1f} min  tickets {[r['tickets'] for r in c]}  5h {[r['h5'] for r in c]}")
