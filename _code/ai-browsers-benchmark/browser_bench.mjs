// Compare AI-agent / headless browsers (Lightpanda, Kitesurf, Chromium, Obscura, headless-shell)
// in the same style as obscura_bench.mjs: cold start, kept open (warm), real websites, one-off CLI, memory.
//
//   LIGHTPANDA=/path/to/lightpanda KITESURF=/path/to/kitesurf-serve.sh CHROMIUM=/usr/bin/chromium LAB=/tmp/lpk-lab/pw \
//     node research/scripts/browser_bench.mjs cold|warm|real|once|memory --engines lightpanda,kitesurf,chromium --out results.jsonl [--runs 3] [--only name,name]
//
// Engines take turns and order rotates every round. Kitesurf has no one-shot CLI fetch (server-only via workerd),
// so `cold` and `once` automatically run only on engines that define `fetch`.
import { spawn, execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { appendFileSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import http from 'node:http'
import net from 'node:net'
import { tmpdir } from 'node:os'

const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')

const [mode, ...rest] = process.argv.slice(2)
const opt = (n, d) => rest.includes('--' + n) ? rest[rest.indexOf('--' + n) + 1] : d
const RUNS = +opt('runs', 3)
const OUT = opt('out', 'results.jsonl')
const ONLY = opt('only', '').split(',').filter(Boolean)
const HTTP_PORT = +opt('http-port', 8915)
const REQ_ENGINES = opt('engines', 'lightpanda,kitesurf,chromium').split(',').filter(Boolean)

const sleep = ms => new Promise(r => setTimeout(r, ms))
const children = new Set()
const cleanupChildren = () => { for (const p of children) try { p.kill('SIGKILL') } catch {} }
process.on('exit', cleanupChildren)
for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => { cleanupChildren(); process.exit(1) })
const freePort = () => new Promise((res, rej) => {
  const s = net.createServer()
  s.once('error', rej)
  s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(String(p))) })
})
const log = r => { appendFileSync(OUT, JSON.stringify({ mode, at: new Date().toISOString(), ...r }) + '\n'); console.log(Object.values(r).join('\t')) }
const profile = () => mkdtempSync(tmpdir() + '/bbench-')
const chromeArgs = (dir, p) => [
  '--headless', '--disable-gpu',
  ...(process.platform === 'linux' ? ['--no-sandbox', '--disable-dev-shm-usage'] : []),
  '--no-first-run', '--password-store=basic', '--use-mock-keychain',
  `--user-data-dir=${dir}`,
  ...(p ? [`--remote-debugging-port=${p}`, 'about:blank'] : []),
]

const ALL_ENGINES = {
  lightpanda: {
    bin: process.env.LIGHTPANDA,
    env: { LIGHTPANDA_DISABLE_TELEMETRY: 'true' },
    serve: (d, p) => ['serve', '--host', '127.0.0.1', '--port', p, '--log_level', 'error'],
    fetch: (d, u) => ['fetch', '--dump', 'html', '--wait-until', 'done', '--log_level', 'error', u],
  },
  kitesurf: {
    bin: process.env.KITESURF,
    serve: (d, p) => [p],
    fetch: null, // Kitesurf runs as a workerd CDP server; no one-shot CLI dump
  },
  obscura: {
    bin: process.env.OBSCURA,
    serve: (d, p) => ['serve', '--port', p, '--allow-private-network'],
    fetch: (d, u) => ['fetch', u, '--allow-private-network', '--quiet', '--dump', 'html'],
  },
  chromium: {
    bin: process.env.CHROMIUM || process.env.CHROME,
    serve: chromeArgs,
    fetch: (d, u) => [...chromeArgs(d), '--virtual-time-budget=1000', '--dump-dom', u],
  },
  'headless-shell': {
    bin: process.env.SHELL_BIN,
    serve: chromeArgs,
    fetch: (d, u) => [...chromeArgs(d), '--virtual-time-budget=1000', '--dump-dom', u],
  },
}

const ENGINES = Object.fromEntries(REQ_ENGINES.map(n => {
  if (!ALL_ENGINES[n] || !ALL_ENGINES[n].bin) throw new Error(`Missing binary env var for engine: ${n}`)
  return [n, ALL_ENGINES[n]]
}))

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
  s.setHeader('content-type', 'text/html')
  s.end(q.url === '/js.html' ? JSPAGE : '<!doctype html><title>Static</title><h1>Hello</h1><p>Plain page.</p>')
})

async function start(name) {
  const e = ENGINES[name], dir = profile(), p = await freePort(), t = performance.now()
  const proc = spawn(e.bin, e.serve(dir, p), { stdio: 'ignore', env: { ...process.env, ...(e.env || {}) } })
  children.add(proc)
  proc.once('exit', () => children.delete(proc))
  for (;;) {
    if (proc.exitCode !== null) throw Error(`${name} exited early with code ${proc.exitCode}`)
    try { if ((await fetch(`http://127.0.0.1:${p}/json/version`)).ok) break } catch {}
    if (performance.now() - t > 25000) { proc.kill('SIGKILL'); throw Error(name + ' did not start') }
    await sleep(10)
  }
  const startMs = performance.now() - t
  const browser = await chromium.connectOverCDP(`http://127.0.0.1:${p}`)
  return {
    name, proc, browser, startMs,
    stop: async () => {
      await browser.close().catch(() => {})
      if (proc.exitCode === null) {
        proc.kill('SIGTERM')
        for (let i = 0; i < 10 && proc.exitCode === null; i++) await sleep(50)
        if (proc.exitCode === null) proc.kill('SIGKILL')
      }
      await sleep(100)
      rmSync(dir, { recursive: true, force: true, maxRetries: 5 })
    },
  }
}

async function load(b, url, check, keepCtx) {
  const ctx = keepCtx || await b.browser.newContext(), page = await ctx.newPage(), t = performance.now(), r = { ready: null, load: null, ok: false }
  const nav = page.goto(url, { waitUntil: 'load', timeout: 30000 })
    .then(x => { r.load = Math.round(performance.now() - t); r.status = x?.status() })
    .catch(e => { r.error = e.message.split('\n')[0].slice(0, 120) })
  while (performance.now() - t < 30000) {
    const ok = await Promise.race([page.evaluate(check).catch(() => false), sleep(5000)])
    if (ok) { r.ready = Math.round(performance.now() - t); r.ok = true; break }
    if (r.error || (r.load && performance.now() - t > r.load + 8000)) break
    await sleep(mode === 'warm' ? 2 : 25)
  }
  if (!r.ok) {
    r.saw = await Promise.race([
      page.evaluate(`document.title + ' | ' + (document.body ? document.body.innerText.length : 0) + ' chars'`).catch(() => 'evaluate failed'),
      sleep(3000),
    ])
  }
  await Promise.race([nav, sleep(12000)])
  if (keepCtx) return { r, ctx }
  await Promise.race([ctx.close().catch(() => {}), sleep(3000)])
  return { r }
}

const tree = pid => {
  const rows = execFileSync('ps', ['-axo', 'pid=,ppid=']).toString().trim().split('\n').map(l => l.trim().split(/\s+/).map(Number))
  const out = [pid]
  for (let i = 0; i < out.length; i++) for (const [p, q] of rows) if (q === out[i]) out.push(p)
  return out
}
const footprint = pid => tree(pid).reduce((sum, p) => {
  try {
    if (process.platform === 'linux') return sum + readFileSync(`/proc/${p}/smaps_rollup`, 'utf8').match(/^Pss:\s+(\d+)/m)[1] / 1024
    const m = execFileSync('footprint', [String(p)], { stdio: ['ignore', 'pipe', 'ignore'] }).toString().match(/Footprint:\s+([\d.]+)\s+(KB|MB|GB)/)
    return sum + (m ? m[1] * { KB: 1 / 1024, MB: 1, GB: 1024 }[m[2]] : 0)
  } catch { return sum }
}, 0)

await new Promise(r => server.listen(HTTP_PORT, '127.0.0.1', r))
const names = Object.keys(ENGINES)
const order = (list, i) => list.map((_, k) => list[(k + i) % list.length])

if (mode === 'cold') {
  const cliNames = names.filter(n => ENGINES[n].fetch)
  for (let run = 0; run <= RUNS; run++) for (const n of order(cliNames, run)) for (const [page, [path]] of Object.entries(LOCAL)) {
    const e = ENGINES[n], dir = profile(), t = performance.now()
    const out = await new Promise(res => {
      let o = ''
      const p = spawn(e.bin, e.fetch(dir, `http://127.0.0.1:${HTTP_PORT}${path}`), { stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, ...(e.env || {}) } })
      p.stdout.on('data', d => o += d)
      p.on('close', () => res(o))
      setTimeout(() => p.kill('SIGKILL'), 30000).unref()
    })
    if (run) log({ engine: n, page, run, ms: Math.round(performance.now() - t), ok: page === 'static' ? out.includes('Plain page') : (out.match(/<li>/g) || []).length === 100 })
    rmSync(dir, { recursive: true, force: true, maxRetries: 5 })
  }
} else if (mode === 'once') {
  const cliNames = names.filter(n => ENGINES[n].fetch)
  const T = { wikipedia: 'Techniques', hackernews: 'athing', lobsters: 'story', pypi: 'pip install requests', mdn: 'HyperText Markup Language', 'python-docs': 'async/await', 'react-dev': 'native user interfaces', guardian: 'theguardian', 'books-shop': 'product_pod', github: 'MAINTAINERS' }
  const list = Object.keys(T).filter(k => !ONLY.length || ONLY.includes(k))
  for (let run = 1; run <= RUNS; run++) for (let k = 0; k < list.length; k++) for (const n of order(cliNames, k + run)) {
    const page = list[(k + cliNames.indexOf(n) * 3) % list.length], e = ENGINES[n], dir = profile(), t = performance.now()
    const out = await new Promise(res => {
      let o = ''
      const p = spawn(e.bin, e.fetch(dir, SITES[page][0]), { stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, ...(e.env || {}) } })
      p.stdout.on('data', d => o += d)
      p.on('close', () => res(o))
      setTimeout(() => p.kill('SIGKILL'), 30000).unref()
    })
    log({ engine: n, page, run, ms: Math.round(performance.now() - t), ok: out.includes(T[page]) })
    rmSync(dir, { recursive: true, force: true, maxRetries: 5 })
  }
} else if (mode === 'memory') {
  for (let run = 1; run <= RUNS; run++) for (const n of order(names, run)) {
    const b = await start(n); await sleep(1500); const idle = footprint(b.proc.pid)
    const five = ['wikipedia', 'github', 'guardian', 'mdn', 'react-dev']; let ok = 0
    const ctx = await b.browser.newContext()
    for (const s of five) ok += (await load(b, ...SITES[s], ctx)).r.ok
    await sleep(1500)
    log({ engine: n, run, idle_mb: Math.round(idle), five_pages_mb: Math.round(footprint(b.proc.pid)), processes: tree(b.proc.pid).length, pages_ok: ok })
    await Promise.race([ctx.close().catch(() => {}), sleep(3000)])
    await b.stop()
  }
} else {
  const pages = Object.entries(mode === 'warm'
    ? Object.fromEntries(Object.entries(LOCAL).map(([k, [p, c]]) => [k, [`http://127.0.0.1:${HTTP_PORT}${p}`, c]]))
    : SITES
  ).filter(([k]) => !ONLY.length || ONLY.includes(k))
  const bs = {}
  for (const n of names) {
    bs[n] = await start(n)
    log({ engine: n, page: '(start)', run: 0, start_ms: Math.round(bs[n].startMs) })
    await load(bs[n], `http://127.0.0.1:${HTTP_PORT}/static.html`, LOCAL.static[1])
  }
  let i = 0
  for (let run = 1; run <= RUNS; run++) for (let k = 0; k < pages.length; k++) for (const n of order(names, i++)) {
    const step = Math.max(1, Math.floor(pages.length / names.length))
    const [page, [url, check]] = pages[(k + names.indexOf(n) * step) % pages.length]
    if (!bs[n].browser.isConnected()) {
      log({ engine: n, run, dropped: true, note: `connection lost before ${page}, exit ${bs[n].proc.exitCode} ${bs[n].proc.signalCode}` })
      bs[n].proc.kill()
      bs[n] = await start(n)
      await load(bs[n], `http://127.0.0.1:${HTTP_PORT}/static.html`, LOCAL.static[1])
    }
    log({ engine: n, page, run, ...(await load(bs[n], url, check).catch(e => ({ r: { ok: false, error: e.message.split('\n')[0] } }))).r })
  }
  for (const n of names) await bs[n].stop()
}
process.exit(0)
