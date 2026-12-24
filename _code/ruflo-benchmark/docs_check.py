"""What did Ruflo's model routing do in our recorded runs, and what did its install add?  docs_check.py <raw/trial-backlog/run dir>...
For every helper: the model Ruflo's router (agent_spawn) picked, the model Claude passed when it really started the helper, and the models that
answered inside it. Then the agents, commands, skills and tools Claude Code reported at start."""
import json, sys
from pathlib import Path

for d in map(Path, sys.argv[1:]):
    calls, router, helpers, answered, init = {}, {}, {}, {}, {}
    for line in open(d / 'stream.jsonl'):
        if not line.startswith('{'): continue
        e = json.loads(line)
        if e.get('subtype') == 'init' and not init: init = e
        parent, msg = e.get('parent_tool_use_id'), e.get('message') or {}
        if e['type'] == 'assistant' and parent: answered.setdefault(parent, set()).add(msg.get('model'))
        for b in msg.get('content') or [] if isinstance(msg.get('content'), list) else []:
            if b['type'] == 'tool_use':
                calls[b['id']] = b
                if b['name'] in ('Agent', 'Task'): helpers[b['id']] = b['input']
            elif b['type'] == 'tool_result' and calls.get(b['tool_use_id'], {}).get('name', '').endswith('agent_spawn'):
                r = json.loads(b['content'][0]['text'] if isinstance(b['content'], list) else b['content'])
                router[r.get('name')] = (r.get('model'), r.get('modelRoutedBy'))
    print(d.name, {k: len(init.get(k, [])) for k in ('agents', 'slash_commands', 'skills', 'tools')})
    for i, h in helpers.items():
        print(f"   {h.get('name') or h.get('description')}: ruflo={router.get(h.get('name'), 'not asked')} passed={h.get('model', '(none)')} answered={sorted(map(str, answered.get(i, [])))}")
