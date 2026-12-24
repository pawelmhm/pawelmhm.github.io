"""Do the solutions have the edge-case bugs the swarm's reviewers reported?  edge_checks.py <solution dir>...
noname: `list --by` after importing a CSV row that ends before the name. badname: `export` with a name that isn't valid UTF-8 (and does a
failed export destroy the file it was replacing?). year: export and import again a booking in the year 0999. "ok" = works or gives a clean error code."""
import os, subprocess, sys, tempfile
from pathlib import Path

for d in map(os.path.abspath, sys.argv[1:]):
    out = {}
    for case in ('noname', 'badname', 'year'):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            def run(*a, db='d.json'): return subprocess.run([sys.executable, '-m', 'roombook', '--db', str(t / db), *a], cwd=d, capture_output=True, timeout=30, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
            crashed = lambda r: b'Traceback' in r.stderr
            run('room', 'add', 'Oak', '--capacity', '4')
            if case == 'noname':
                (t / 'i.csv').write_text('room,start,end,people,by\nOak,2027-03-01T09:00,2027-03-01T10:00,1\n')
                a = run('import', str(t / 'i.csv')); b = run('list', '--by', 'ann'); out[case] = 'CRASH' if crashed(a) or crashed(b) else 'ok'
            elif case == 'badname':
                a = run('book', 'Oak', '2027-03-01T09:00', '2027-03-01T10:00', '--by', b'A\xff'); (t / 'o.csv').write_text('old'); b = run('export', str(t / 'o.csv'))
                out[case] = ('CRASH' if crashed(a) or crashed(b) else 'ok') + (', old export lost' if crashed(b) and (t / 'o.csv').read_bytes() != b'old' else '')
            else:
                a = run('book', 'Oak', '0999-03-01T09:00', '0999-03-01T10:00', '--by', 'A'); run('export', str(t / 'o.csv')); run('room', 'add', 'Oak', '--capacity', '4', db='n.json')
                b = run('import', str(t / 'o.csv'), db='n.json'); out[case] = 'ok' if a.returncode or b'"imported": 1' in b.stdout else 'NOT REIMPORTED'
    print(f'{Path(d).name:9}', out)
