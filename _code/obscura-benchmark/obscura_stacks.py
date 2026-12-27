#!/usr/bin/env python3
"""What Obscura was busy with: reads the stacks obscura_replay.mjs profile saves (macOS `sample`), prints the functions the time went to.

    python3 obscura_stacks.py <site.sample.txt> [--top 45] [--under FUNCTION: only stacks through it] [--callers FUNCTION] [--children FUNCTION]

"total" = samples with the function anywhere in the stack (1 sample = 1 ms of one thread), so parents include their children. Waiting threads are left out.
"""
import argparse, re, subprocess
from collections import Counter
a = argparse.ArgumentParser(description=__doc__); a.add_argument('file'); a.add_argument('--top', type=int, default=45); a.add_argument('--under'); a.add_argument('--callers'); a.add_argument('--children', help='time by what this function calls directly'); a.add_argument('--match', default='obscura|taffy|cosmic|swash|v8::internal::(Heap::Collect|Compiler::Comp|Execution|Json|MarkCompact)'); a = a.parse_args()
WAIT = ('cvwait', 'semwait', 'ulock_wait', 'kevent', 'mach_msg', '__select', 'workq_kernreturn', '__accept', 'semaphore_wait', '__recvfrom', 'swtch_pri')
rows = []
for l in open(a.file, errors='replace'):
    if l.startswith(('Binary Images', 'Total number')): break
    m = re.match(r'^([ +!:|]*)(\d+) (.+?)  \(in ([^)]+)\)', l)
    if m: rows.append((len(m[1]), int(m[2]), m[3]))
    elif re.match(r'^\s+\d+ Thread_', l): rows.append((0, int(re.search(r'\d+', l)[0]), 'THREAD ' + l.strip().split(None, 1)[1][:60]))
names = sorted({r[2] for r in rows}); out = subprocess.run(['c++filt'], input='\n'.join(names), capture_output=True, text=True).stdout.split('\n')
def short(n):
    n = re.sub(r'\[[0-9a-f]{8,}\]', '', n); n = re.sub(r'::\{closure#\d+\}|\{shim[^}]*\}', '', n)
    m = re.match(r'^<(.+) as (.+?)>::(\w+)', n)
    return n[:150]
D = dict(zip(names, map(short, out))); rows = [(d, c, D[n]) for d, c, n in rows]
kids = [0] * len(rows); st = []; paths = []
for i, (d, c, n) in enumerate(rows):
    while st and rows[st[-1]][0] >= d: st.pop()
    if st: kids[st[-1]] += c
    st.append(i); paths.append(tuple(st))
inc, own, call, kid, thr, busy = Counter(), Counter(), Counter(), Counter(), Counter(), 0
for i, (d, c, n) in enumerate(rows):
    s = c - kids[i]; f = [rows[j][2] for j in paths[i]]
    if s <= 0 or n.startswith('THREAD') or any(w in n for w in WAIT) or (a.under and not any(a.under in x for x in f)): continue
    busy += s; own[n] += s; thr[f[0]] += s
    for x in set(f): inc[x] += s
    if a.children:
        k = next((k for k, x in enumerate(f) if a.children in x), None)
        if k is not None: kid[f[k + 1] if k + 1 < len(f) else '(itself, and code inlined into it)'] += s
    if a.callers:
        k = next((k for k, x in enumerate(f) if a.callers in x), None)
        if k is not None: call[' < '.join([x[:70] for x in reversed(f[:k]) if re.search('obscura', x)][:5])] += s
print(f'busy {busy} ms'); print('threads:', '; '.join(f'{v} {n[7:55]}' for n, v in thr.most_common(6)))
if a.children:
    for n, v in kid.most_common(a.top): print(f'{v:6} {100*v/sum(kid.values()):4.0f}%  {n}')
elif a.callers:
    for n, v in call.most_common(a.top): print(f'{v:6} {n}')
else:
    print('-- total'); [print(f'{v:6} {100*v/busy:4.0f}%  {n}') for n, v in [x for x in inc.most_common() if re.search(a.match, x[0])][:a.top]]
    print('-- own'); [print(f'{v:6} {100*v/busy:4.0f}%  {n}') for n, v in own.most_common(18)]
