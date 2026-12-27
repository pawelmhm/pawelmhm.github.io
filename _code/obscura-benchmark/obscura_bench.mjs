// Obscura against Chrome: cold start, both kept open, real websites, memory.
//
//   mkdir lab && cd lab && npm init -y && npm i playwright-core
//   OBSCURA=/path/to/obscura CHROME=/path/to/chrome SHELL_BIN=/path/to/chrome-headless-shell LAB=$PWD \
//     node obscura_bench.mjs cold|warm|real|once|memory --out results.jsonl [--runs 3] [--only name,name]
//       [--engines obscura,chrome,headless-shell,headless-shell-h1,obscura2] [--protocols: count HTTP versions used per page] [--pause 3: seconds between visits; without it, long runs came with packet loss on a home router]
//
// cold:   a new process per page, `obscura fetch --dump html` against `chrome --headless --dump-dom` (the README's kind of test).
// warm:   each browser stays open and the same Playwright code (connectOverCDP) loads local pages, a new context per load.
// real:   the same, on real websites. `ready` = ms until the content we came for is on the page (SITES), polled every 25 ms (2 ms in warm).
//         `load` = when the browser reports the load event
// once:   ten real websites, a new process per page through the command line (start, load, dump the page, exit).
// memory: footprint of all of a browser's processes, idle and with 5 real pages open (macOS `footprint`; Linux PSS).
// Engines take turns, and the order rotates every round. Nothing hides that the browser is automated; no block is worked around.
import { spawn, execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { appendFileSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import http from 'node:http'
import { tmpdir } from 'node:os'
const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')

const [mode, ...rest] = process.argv.slice(2)
const opt = (n, d) => rest.includes('--' + n) ? rest[rest.indexOf('--' + n) + 1] : d
const RUNS = +opt('runs', 3), OUT = opt('out', 'results.jsonl'), ONLY = opt('only', '').split(',').filter(Boolean)
const sleep = ms => new Promise(r => setTimeout(r, ms))
const log = r => { appendFileSync(OUT, JSON.stringify({ mode, at: new Date().toISOString(), ...r }) + '\n'); console.log(Object.values(r).join('\t')) }
const profile = () => mkdtempSync(tmpdir() + '/obench-')
const chromeArgs = (dir, port) => ['--headless', '--disable-gpu', ...(process.platform === 'linux' ? ['--no-sandbox', '--disable-dev-shm-usage'] : []), '--no-first-run', '--password-store=basic', '--use-mock-keychain', `--user-data-dir=${dir}`, ...(port ? [`--remote-debugging-port=${port}`, 'about:blank'] : [])]
const ENGINES = {
  obscura: { bin: process.env.OBSCURA, serve: (d, p) => ['serve', '--port', p, '--allow-private-network'], fetch: (d, u) => ['fetch', u, '--allow-private-network', '--quiet', '--dump', 'html'] },
  chrome: { bin: process.env.CHROME, serve: chromeArgs, fetch: (d, u) => [...chromeArgs(d), '--virtual-time-budget=1000', '--dump-dom', u] },
  'headless-shell': { bin: process.env.SHELL_BIN, serve: chromeArgs, fetch: (d, u) => [...chromeArgs(d), '--virtual-time-budget=1000', '--dump-dom', u] },
}
// extra engines, only when named in --engines: the headless shell held to HTTP/1.1, and a second Obscura build (OBSCURA2)
ENGINES['headless-shell-h1'] = { ...ENGINES['headless-shell'], serve: (d, p) => ['--disable-http2', '--disable-quic', ...chromeArgs(d, p)] }
ENGINES.obscura2 = { ...ENGINES.obscura, bin: process.env.OBSCURA2 }
const text = s => `document.body && document.body.innerText.includes(${JSON.stringify(s)})`
const count = (sel, n) => `document.querySelectorAll(${JSON.stringify(sel)}).length >= ${n}`
const SITES = {
  wikipedia: ['https://en.wikipedia.org/wiki/Web_scraping', count('#mw-content-text p', 10)],
  hackernews: ['https://news.ycombinator.com/', count('.athing', 30)],
  lobsters: ['https://lobste.rs/', count('.story', 20)],
  bbc: ['https://www.bbc.com/news', count('h2', 15)],
  guardian: ['https://www.theguardian.com/international', count('h3', 20)],
  arstechnica: ['https://arstechnica.com/', count('h2', 10)],
  npr: ['https://www.npr.org/', `document.body && document.body.innerText.length > 5000`],
  github: ['https://github.com/torvalds/linux', text('MAINTAINERS')],
  'github-trending': ['https://github.com/trending', count('article h2', 5)],
  pypi: ['https://pypi.org/project/requests/', text('pip install requests')],
  npm: ['https://www.npmjs.com/package/react', text('Weekly Downloads')],
  crates: ['https://crates.io/crates/serde', text('cargo add serde')],
  mdn: ['https://developer.mozilla.org/en-US/docs/Web/HTML', text('HyperText Markup Language')],
  'python-docs': ['https://docs.python.org/3/library/asyncio.html', text('async/await')],
  'react-dev': ['https://react.dev/', text('The library for web and native user interfaces')],
  vue: ['https://vuejs.org/', text('Framework')],
  svelte: ['https://svelte.dev/', text('web development')],
  angular: ['https://angular.dev/', text('Angular')],
  'books-shop': ['https://books.toscrape.com/', count('.product_pod', 20)],
  'quotes-js': ['https://quotes.toscrape.com/js/', count('.quote', 10)],
  'hn-search': ['https://hn.algolia.com/?q=browser', count('.Story', 10)],
  coinmarketcap: ['https://coinmarketcap.com/', count('table tbody tr', 10)],
  ikea: ['https://www.ikea.com/us/en/', count('h2', 5)],
  stackoverflow: ['https://stackoverflow.com/questions/2861/options-for-html-scraping', text('Beautiful Soup')],
}
const JSPAGE = `<!doctype html><title>JS page</title><ul id=l></ul><script>fetch('/data.json').then(r=>r.json()).then(d=>{for(const x of d){const li=document.createElement('li');li.textContent=x;l.append(li)}})</script>`
const LOCAL = { static: ['/static.html', text('Plain page')], 'js+fetch': ['/js.html', count('li', 100)] }
const server = http.createServer((q, s) => {
  if (q.url === '/data.json') return s.setHeader('content-type', 'application/json'), s.end(JSON.stringify([...Array(100).keys()].map(i => 'item ' + i)))
  s.setHeader('content-type', 'text/html'); s.end(q.url === '/js.html' ? JSPAGE : '<!doctype html><title>Static</title><h1>Hello</h1><p>Plain page.</p>')
})
let port = 9400
async function start(name) {
  const e = ENGINES[name], dir = profile(), p = String(port++), t = performance.now()
  const proc = spawn(e.bin, e.serve(dir, p), { stdio: 'ignore' })
  for (;;) { try { if ((await fetch(`http://127.0.0.1:${p}/json/version`)).ok) break } catch {} if (performance.now() - t > 20000) throw Error(name + ' did not start'); await sleep(5) }
  const startMs = performance.now() - t
  const browser = await chromium.connectOverCDP(`http://127.0.0.1:${p}`)
  return { name, proc, browser, startMs, stop: async () => { await browser.close().catch(() => {}); proc.kill(); await sleep(300); rmSync(dir, { recursive: true, force: true, maxRetries: 5 }) } }
}
async function load(b, url, check, keep) {
  const ctx = await b.browser.newContext(), page = await ctx.newPage(), t = performance.now(), r = { ready: null, load: null, ok: false }
  const nav = page.goto(url, { waitUntil: 'load', timeout: 30000 }).then(x => { r.load = Math.round(performance.now() - t); r.status = x?.status() }).catch(e => { r.error = e.message.split('\n')[0].slice(0, 120) })
  while (performance.now() - t < 30000) {
    const ok = await Promise.race([page.evaluate(check).catch(() => false), sleep(5000)])
    if (ok) { r.ready = Math.round(performance.now() - t); r.ok = true; break }
    if (r.error || (r.load && performance.now() - t > r.load + 8000)) break   // 8 s after load: it isn't coming
    await sleep(mode === 'warm' ? 2 : 25)
  }
  if (!r.ok) r.saw = await Promise.race([page.evaluate(`document.title + ' | ' + (document.body ? document.body.innerText.length : 0) + ' chars'`).catch(e => 'evaluate failed'), sleep(3000)])
  await Promise.race([nav, sleep(12000)])
  if (rest.includes('--protocols')) r.protocols = await Promise.race([page.evaluate(`JSON.stringify([...performance.getEntriesByType('navigation'), ...performance.getEntriesByType('resource')].reduce((o, e) => (o[e.nextHopProtocol || '?'] = (o[e.nextHopProtocol || '?'] || 0) + 1, o), {}))`).catch(() => null), sleep(3000)])
  if (keep) return { r, ctx }
  await Promise.race([ctx.close().catch(() => {}), sleep(3000)]); return { r }
}
const tree = pid => { const rows = execFileSync('ps', ['-axo', 'pid=,ppid=']).toString().trim().split('\n').map(l => l.trim().split(/\s+/).map(Number)); const out = [pid]; for (let i = 0; i < out.length; i++) for (const [p, q] of rows) if (q === out[i]) out.push(p); return out }
const footprint = pid => tree(pid).reduce((sum, p) => { try { if (process.platform === 'linux') return sum + readFileSync(`/proc/${p}/smaps_rollup`, 'utf8').match(/^Pss:\s+(\d+)/m)[1] / 1024; const m = execFileSync('footprint', [String(p)], { stdio: ['ignore', 'pipe', 'ignore'] }).toString().match(/Footprint:\s+([\d.]+)\s+(KB|MB|GB)/); return sum + (m ? m[1] * { KB: 1 / 1024, MB: 1, GB: 1024 }[m[2]] : 0) } catch { return sum } }, 0)

await new Promise(r => server.listen(8911, '127.0.0.1', r))
const names = opt('engines', 'obscura,chrome,headless-shell').split(','), order = i => names.map((_, k) => names[(k + i) % names.length])
if (mode === 'cold') {
  for (let run = 0; run <= RUNS; run++) for (const n of order(run)) for (const [page, [path]] of Object.entries(LOCAL)) {
    const e = ENGINES[n], dir = profile(), t = performance.now()
    const out = await new Promise(res => { let o = ''; const p = spawn(e.bin, e.fetch(dir, 'http://127.0.0.1:8911' + path), { stdio: ['ignore', 'pipe', 'ignore'] }); p.stdout.on('data', d => o += d); p.on('close', () => res(o)); setTimeout(() => p.kill('SIGKILL'), 30000).unref() })
    if (run) log({ engine: n, page, run, ms: Math.round(performance.now() - t), ok: page === 'static' ? out.includes('Plain page') : (out.match(/<li>/g) || []).length === 100 })
    rmSync(dir, { recursive: true, force: true, maxRetries: 5 })   // run 0 is a warm-up, not logged
  }
} else if (mode === 'once') {
  const T = { wikipedia: 'Techniques', hackernews: 'athing', lobsters: 'story', pypi: 'pip install requests', mdn: 'HyperText Markup Language', 'python-docs': 'async/await', 'react-dev': 'native user interfaces', guardian: 'theguardian', 'books-shop': 'product_pod', github: 'MAINTAINERS' }
  const list = Object.keys(T)
  for (let run = 1; run <= RUNS; run++) for (let k = 0; k < list.length; k++) for (const n of order(k + run)) {
    const page = list[(k + names.indexOf(n) * 3) % list.length], e = ENGINES[n], dir = profile(), t = performance.now()
    const out = await new Promise(res => { let o = ''; const p = spawn(e.bin, e.fetch(dir, SITES[page][0]), { stdio: ['ignore', 'pipe', 'ignore'] }); p.stdout.on('data', d => o += d); p.on('close', () => res(o)); setTimeout(() => p.kill('SIGKILL'), 30000).unref() })
    log({ engine: n, page, run, ms: Math.round(performance.now() - t), ok: out.includes(T[page]) }); rmSync(dir, { recursive: true, force: true, maxRetries: 5 })
  }
} else if (mode === 'memory') {
  for (let run = 1; run <= RUNS; run++) for (const n of order(run)) {
    const b = await start(n); await sleep(1500); const idle = footprint(b.proc.pid); const five = ['wikipedia', 'github', 'guardian', 'mdn', 'react-dev']; let ok = 0
    for (const s of five) ok += (await load(b, ...SITES[s], true)).r.ok
    await sleep(1500); log({ engine: n, run, idle_mb: Math.round(idle), five_pages_mb: Math.round(footprint(b.proc.pid)), processes: tree(b.proc.pid).length, pages_ok: ok }); await b.stop()
  }
} else {
  const pages = Object.entries(mode === 'warm' ? Object.fromEntries(Object.entries(LOCAL).map(([k, [p, c]]) => [k, ['http://127.0.0.1:8911' + p, c]])) : SITES).filter(([k]) => !ONLY.length || ONLY.includes(k))
  const bs = {}; for (const n of names) { bs[n] = await start(n); log({ engine: n, page: '(start)', run: 0, start_ms: Math.round(bs[n].startMs) }); await load(bs[n], 'http://127.0.0.1:8911/static.html', LOCAL.static[1]) }
  let i = 0
  // each engine is a third of the list ahead of the next one, so no site gets three visits in a row
  for (let run = 1; run <= RUNS; run++) for (let k = 0; k < pages.length; k++) for (const n of order(i++)) {
    const [page, [url, check]] = pages[(k + names.indexOf(n) * Math.floor(pages.length / names.length)) % pages.length]
    if (!bs[n].browser.isConnected()) { log({ engine: n, run, dropped: true, note: `connection lost before ${page}, exit ${bs[n].proc.exitCode} ${bs[n].proc.signalCode}` }); bs[n].proc.kill(); bs[n] = await start(n); await load(bs[n], 'http://127.0.0.1:8911/static.html', LOCAL.static[1]) }
    await sleep(+opt('pause', 0) * 1000)
    log({ engine: n, page, run, ...(await load(bs[n], url, check).catch(e => ({ r: { ok: false, error: e.message.split('\n')[0] } }))).r })
  }
  for (const n of names) await bs[n].stop()
}
process.exit(0)
