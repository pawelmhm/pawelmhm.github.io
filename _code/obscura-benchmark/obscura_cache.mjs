// Does Chrome's profile folder explain its slow start, and does Obscura cache files? Local server only, no internet.
//   OBSCURA=... SHELL_BIN=... CHROME=... LAB=<folder with playwright-core> node obscura_cache.mjs [--runs 10]
// 1. start: one page in a new process, with an empty profile folder and with one already used (order alternates).
// 2. cache: a page with 12 scripts of 60 KB, each sent after 40 ms with max-age=3600; how many scripts are downloaded again and how long a visit takes
//    on: first visit, second visit in the same context, a new context, a new process with the same profile.
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import { mkdtempSync, readdirSync, rmSync, statSync } from 'node:fs'
import http from 'node:http'
import { tmpdir } from 'node:os'
const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')
const RUNS = +(process.argv[process.argv.indexOf('--runs') + 1] || 10), sleep = ms => new Promise(r => setTimeout(r, ms))
const med = a => a.length ? [...a].sort((x, y) => x - y)[a.length >> 1] : NaN
const dir = () => mkdtempSync(tmpdir() + '/ocache-'), rm = d => rmSync(d, { recursive: true, force: true, maxRetries: 5 })
const chrome = d => ['--headless', '--disable-gpu', '--no-first-run', '--password-store=basic', '--use-mock-keychain', `--user-data-dir=${d}`]
const E = {
  obscura: { bin: process.env.OBSCURA, one: (d, u) => ['fetch', u, '--allow-private-network', '--quiet', '--dump', 'html', '--storage-dir', d], serve: (d, p) => ['serve', '--port', p, '--allow-private-network', '--storage-dir', d] },
  'headless-shell': { bin: process.env.SHELL_BIN, one: (d, u) => [...chrome(d), '--dump-dom', u], serve: (d, p) => [...chrome(d), `--remote-debugging-port=${p}`] },
  chrome: { bin: process.env.CHROME, one: (d, u) => [...chrome(d), '--dump-dom', u], serve: (d, p) => [...chrome(d), `--remote-debugging-port=${p}`] },
}
let hits = 0
const JS = 'window.n=(window.n||0)+1;/*' + 'x'.repeat(60000) + '*/'
const srv = http.createServer((q, s) => {
  if (q.url.startsWith('/s')) { hits++; return void setTimeout(() => { s.setHeader('content-type', 'text/javascript'); s.setHeader('cache-control', 'public, max-age=3600'); s.end(JS) }, 40) }
  s.setHeader('content-type', 'text/html'); s.end(q.url === '/plain' ? '<title>p</title><p>Plain page.' : '<title>c</title>' + [...Array(12).keys()].map(i => `<script src="/s${i}.js"></script>`).join(''))
}).listen(8912)
const files = d => { let n = 0, b = 0; for (const f of readdirSync(d, { recursive: true })) try { const s = statSync(d + '/' + f); if (s.isFile()) n++, b += s.size } catch {} return `${n} files, ${(b / 1e6).toFixed(1)} MB` }
const one = (e, d) => new Promise(r => { const t = performance.now(); let o = ''; const p = spawn(e.bin, e.one(d, 'http://127.0.0.1:8912/plain'), { stdio: ['ignore', 'pipe', 'ignore'] }); p.stdout.on('data', x => { o += x; if (o.includes('</html>')) r(performance.now() - t) }); p.on('close', () => r(o.includes('Plain') ? performance.now() - t : NaN)); setTimeout(() => p.kill('SIGKILL'), 15000).unref(); })
console.log('## Start and load one page, ms\n\n| Browser | Empty profile | Used profile | Profile after one page |\n|---|--:|--:|---|')
for (const [n, e] of Object.entries(E)) {
  const used = dir(); await one(e, used); await sleep(700); const size = files(used), a = [], b = []
  for (let i = 0; i < RUNS; i++) { const go = [async () => { const d = dir(); a.push(await one(e, d)); await sleep(300); try { rm(d) } catch {} }, async () => { b.push(await one(e, used)); await sleep(300) }]; for (const f of i % 2 ? go.reverse() : go) await f() }
  console.log(`| ${n} | ${med(a.filter(x => x)).toFixed(0)} | ${med(b.filter(x => x)).toFixed(0)} | ${size} |`); try { rm(used) } catch {}
}
console.log('\n## 12 cacheable scripts: visit time in ms (scripts downloaded)\n\n| Browser | First visit | Again, same context | New context | New process, same profile |\n|---|--:|--:|--:|--:|')
let port = 9600
for (const [n, e] of Object.entries(E)) {
  const R = [[], [], [], []], H = [[], [], [], []]
  for (let i = 0; i < Math.ceil(RUNS / 2); i++) {
    const d = dir(); let p, b
    const up = async () => { const q = String(port++); p = spawn(e.bin, e.serve(d, q), { stdio: 'ignore' }); for (let k = 0; k < 2000; k++) { try { if ((await fetch(`http://127.0.0.1:${q}/json/version`)).ok) break } catch {} await sleep(5) } b = await chromium.connectOverCDP(`http://127.0.0.1:${q}`) }
    const visit = async (k, ctx) => { hits = 0; const pg = await ctx.newPage(), t = performance.now(); await pg.goto('http://127.0.0.1:8912/c'); if (await pg.evaluate('window.n') !== 12) throw Error('scripts did not run'); R[k].push(performance.now() - t); H[k].push(hits); await pg.close() }
    const down = async () => { const s = await b.newBrowserCDPSession().catch(() => null); if (s && n !== 'obscura') await s.send('Browser.close').catch(() => {}); await b.close().catch(() => {}); await sleep(500); p.kill(); await sleep(300) }
    await up(); const c0 = b.contexts()[0] || await b.newContext(); await visit(0, c0); await visit(1, c0); await visit(2, await b.newContext()); await down()
    await up(); await visit(3, b.contexts()[0] || await b.newContext()); await down(); try { rm(d) } catch {}
  }
  console.log(`| ${n} | ${R.map((r, k) => `${med(r).toFixed(0)} (${med(H[k])})`).join(' | ')} |`)
}
srv.close(); process.exit(0)
