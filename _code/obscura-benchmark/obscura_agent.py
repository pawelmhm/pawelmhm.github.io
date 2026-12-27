#!/usr/bin/env python3
"""Can Claude finish browsing tasks with Obscura's MCP server, against Playwright's MCP server with headless Chrome?

    OBSCURA=/path/to/obscura python3 obscura_agent.py <folder> [--runs 3] [--workers 2] [--model claude-sonnet-5-6]

Same prompt, same model, no other tools, a fresh `claude -p` each time, on practice sites made for scraping. Answers are compared with
known ones (checked by hand with curl). Appends to agent.jsonl; the summary goes to agent.md. Runs on the subscription; cost = API-price equivalent.
"""
import argparse, json, os, re, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

p = argparse.ArgumentParser(); p.add_argument('out'); p.add_argument('--runs', type=int, default=3); p.add_argument('--workers', type=int, default=2)
p.add_argument('--model', default='claude-sonnet-5-6'); a = p.parse_args(); out = Path(a.out)
MCP = {'obscura': {'command': os.environ['OBSCURA'], 'args': ['mcp']},
       'playwright': {'command': 'npx', 'args': ['-y', '@playwright/mcp@0.0.88', '--headless', '--isolated', '--browser', 'chrome']}}
TASKS = {
  'shop': ('Open https://books.toscrape.com/, go to the Travel category and find the cheapest book there. Reply with its price only.', r'23\.21'),
  'form': ('Open https://quotes.toscrape.com/search.aspx, choose the author "Albert Einstein" and the tag "music", press Search, and reply with the quote it shows.', r'(?i)if I were not a physicist'),
  'login': ('Open https://quotes.toscrape.com/login, log in with username "test" and password "test" (a practice site that accepts anything), and reply with the text of the link that replaced "Login" in the top right corner.', r'(?i)logout'),
}
def one(job):
    run, task, eng = job; prompt, want = TASKS[task]
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / 'mcp.json'; cfg.write_text(json.dumps({'mcpServers': {'browser': MCP[eng]}})); t = time.time()
        try:
            r = subprocess.run(['claude', '-p', 'Use the browser tools. ' + prompt, '--model', a.model, '--strict-mcp-config', '--mcp-config', str(cfg), '--tools', '', '--allowedTools', 'mcp__browser',
                                '--setting-sources', '', '--output-format', 'json', '--max-turns', '30'], cwd=d, capture_output=True, text=True, timeout=240)
            j = json.loads(r.stdout); j = j[-1] if isinstance(j, list) else j
            u = j.get('usage', {}); rec = dict(ok=bool(re.search(want, j.get('result') or '')), answer=(j.get('result') or j.get('subtype', ''))[:300], turns=j.get('num_turns'), usd=j.get('total_cost_usd'),
                tokens=sum(u.get(k, 0) for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens')))
        except Exception as e: rec = dict(ok=False, answer=f'{type(e).__name__}: {e}'[:300])
    rec = dict(run=run, task=task, engine=eng, seconds=round(time.time() - t, 1), **rec); print(json.dumps(rec), flush=True); return rec
jobs = [(r, t, e) for r in range(1, a.runs + 1) for t in TASKS for e in (list(MCP) if r % 2 else list(MCP)[::-1])]
with ThreadPoolExecutor(a.workers) as ex: rows = list(ex.map(one, jobs))
with open(out / 'agent.jsonl', 'a') as f: f.writelines(json.dumps(r) + '\n' for r in rows)
L = [f'Model {a.model}, {a.runs} runs of each task, medians.', '', '| task | browser | right answers | seconds | turns | tokens | cost |', '|---|---|--:|--:|--:|--:|--:|']
for t in TASKS:
    for e in MCP:
        g = [r for r in rows if r['task'] == t and r['engine'] == e]; m = lambda k: median([r[k] for r in g if r.get(k) is not None] or [0])
        L.append(f"| {t} | {e} | {sum(r['ok'] for r in g)}/{len(g)} | {m('seconds'):.0f} | {m('turns'):.0f} | {m('tokens'):,.0f} | ${m('usd'):.3f} |")
(out / 'agent.md').write_text('\n'.join(L) + '\n'); print('\n'.join(L))
