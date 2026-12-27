// Where does the time go, Obscura against Chrome's headless shell? Saves real pages once, then serves the same bytes to both from this computer.
//   OBSCURA=... SHELL_BIN=... LAB=<folder with playwright-core> node obscura_replay.mjs record|run|profile|probe --store <folder> --out <file.jsonl>
//     [--sample <prefix>: with probe, stacks of Obscura during full redos] [--stderr <prefix>: keep each browser's log, for OBSCURA_RENDER_TIMING=1] [--only npr,github] [--runs 3] [--delay 0,40: ms added to every response] [--engines headless-shell,obscura] [--check load,poll]
// record:  loads each page in both browsers through a local proxy and keeps every response (needs the internet; --pause 3 s between pages).
// run:     serves them back (unknown address: same address without its query, else 404). Logs ms to the load event, ms until the content is there,
//          CPU seconds, requests, the most requests open at once. --check load = look for the content only after the load event;
//          poll = ask every 25 ms, as obscura_bench.mjs does, to see what the asking itself costs.
// profile: one load each. The shell writes a trace, summed per kind of work on the page's main thread (own time); for Obscura, macOS `sample` writes stacks
//          to <out>.<site>.sample.txt (use a build with function names), to be read with obscura_stacks.py.
// probe:   loads a saved page, waits 3 s, then times on it (median of 7): one small change + a size read, and a letter spacing on <html>, which
//          every element inherits, + a size read. The first shows what redoing too much costs, the second how fast a full redo is.
// --http2: offer HTTP/2 (each browser takes it if it can). --rtt 40: a network where a round trip takes 40 ms, connections included (no bandwidth limit).
// Both use the same proxy and uncompressed files, and HTTP/1.1 unless --http2 is given. Certificates are made here and trusted only by these processes.
import { spawn, execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { createHash } from 'node:crypto'
import { appendFileSync, existsSync, openSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import http from 'node:http'
import http2 from 'node:http2'
import https from 'node:https'
import net from 'node:net'
import tls from 'node:tls'
import { tmpdir } from 'node:os'
const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')
const [mode, ...rest] = process.argv.slice(2), opt = (n, d) => rest.includes('--' + n) ? rest[rest.indexOf('--' + n) + 1] : d
const STORE = opt('store'), OUT = opt('out', 'replay.jsonl'), RUNS = +opt('runs', 3), sleep = ms => new Promise(r => setTimeout(r, ms))
const count = (s, n) => `document.querySelectorAll(${JSON.stringify(s)}).length >= ${n}`, text = s => `!!document.body && document.body.innerText.includes(${JSON.stringify(s)})`
const SITES = {
  wikipedia: ['https://en.wikipedia.org/wiki/Web_scraping', count('#mw-content-text p', 10)],
  npr: ['https://www.npr.org/', `!!document.body && document.body.innerText.length > 5000`],
  github: ['https://github.com/torvalds/linux', text('MAINTAINERS')],
  pypi: ['https://pypi.org/project/requests/', text('pip install requests')],
  mdn: ['https://developer.mozilla.org/en-US/docs/Web/HTML', text('HyperText Markup Language')],
  'react-dev': ['https://react.dev/', text('The library for web and native user interfaces')],
  bbc: ['https://www.bbc.com/news', count('h2', 15)],
  coinmarketcap: ['https://coinmarketcap.com/', count('table tbody tr', 10)],
}
const sites = Object.entries(SITES).filter(([k]) => !opt('only') || opt('only').split(',').includes(k))
mkdirSync(STORE + '/certs', { recursive: true }); mkdirSync(STORE + '/files', { recursive: true })
const C = STORE + '/certs/', ssl = (...a) => execFileSync('openssl', a, { stdio: ['ignore', 'pipe', 'ignore'] })
if (!existsSync(C + 'ca.pem')) {
  writeFileSync(C + 'ca.cnf', '[req]\ndistinguished_name=d\nx509_extensions=v\nprompt=no\n[d]\nCN=replay test CA\n[v]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign\nsubjectKeyIdentifier=hash\n')
  for (const k of ['ca', 'leaf']) ssl('ecparam', '-name', 'prime256v1', '-genkey', '-noout', '-out', C + k + '.key')
  ssl('req', '-x509', '-new', '-key', C + 'ca.key', '-days', '30', '-config', C + 'ca.cnf', '-out', C + 'ca.pem')
}
const ctxs = new Map()
const secure = host => {
  if (!ctxs.has(host)) {
    const f = C + host.replace(/[^\w.-]/g, '_')
    if (!existsSync(f + '.pem')) {
      writeFileSync(f + '.ext', `subjectAltName=DNS:${host}\nextendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\n`)
      ssl('req', '-new', '-key', C + 'leaf.key', '-subj', '/CN=replay', '-out', f + '.csr')
      ssl('x509', '-req', '-in', f + '.csr', '-CA', C + 'ca.pem', '-CAkey', C + 'ca.key', '-set_serial', '0x' + createHash('sha1').update(host).digest('hex').slice(0, 16), '-days', '30', '-extfile', f + '.ext', '-out', f + '.pem')
    }
    ctxs.set(host, tls.createSecureContext({ key: readFileSync(C + 'leaf.key'), cert: readFileSync(f + '.pem') }))
  }
  return ctxs.get(host)
}
const file = (m, u) => STORE + '/files/' + createHash('sha1').update(m + ' ' + u).digest('hex'), cache = new Map()
const read = f => { if (!cache.has(f)) cache.set(f, existsSync(f + '.json') ? { ...JSON.parse(readFileSync(f + '.json')), body: readFileSync(f + '.body') } : null); return cache.get(f) }
const RTT = +opt('rtt', 0), H2 = rest.includes('--http2')
let delay = 0, seen = [], open = 0, peak = 0
async function answer(q, s) {
  const u = q.url.startsWith('http') ? q.url : 'https://' + (q.headers.host || q.headers[':authority']) + q.url, me = { u, at: performance.now(), v: q.httpVersion }; seen.push(me); peak = Math.max(peak, ++open)
  s.on('close', () => { open--; me.end = performance.now() })
  const body = []; try { for await (const c of q) body.push(c) } catch { return }   // the browser gave up on this request
  const f = file(q.method, u), bare = file(q.method, u.split('?')[0])
  if (mode === 'record' && !existsSync(f + '.json')) {
    const h = Object.fromEntries(Object.entries(q.headers).filter(([k]) => !k.startsWith(':'))); for (const k of ['host', 'connection', 'accept-encoding', 'content-length', 'proxy-connection', 'transfer-encoding', 'upgrade', 'expect', 'keep-alive', 'if-none-match', 'if-modified-since']) delete h[k]
    try {
      const r = await fetch(u, { method: q.method, headers: h, body: ['GET', 'HEAD'].includes(q.method) ? undefined : Buffer.concat(body), redirect: 'manual', signal: AbortSignal.timeout(20000) })
      const head = [...r.headers].filter(([k]) => !['content-encoding', 'content-length', 'transfer-encoding', 'connection', 'alt-svc', 'keep-alive', 'set-cookie'].includes(k)), b = Buffer.from(await r.arrayBuffer())
      const o = JSON.stringify({ u, status: r.status, head, cookies: r.headers.getSetCookie() })
      for (const g of u.includes('?') && !existsSync(bare + '.json') ? [f, bare] : [f]) { writeFileSync(g + '.json', o); writeFileSync(g + '.body', b) }
    } catch (e) { me.failed = e.message; s.writeHead(502); return void s.end() }
  }
  const r = read(f) || read(bare); if (mode === 'record') cache.clear()
  if (delay) await sleep(delay)
  if (s.destroyed || s.stream?.destroyed) return
  if (!r) { me.missing = true; s.writeHead(404, { 'access-control-allow-origin': q.headers.origin || '*' }); return void s.end() }
  me.bytes = r.body.length
  for (const [k, v] of r.head) s.setHeader(k, v); if (r.cookies.length) s.setHeader('set-cookie', r.cookies)
  s.setHeader('content-length', r.body.length); s.writeHead(r.status); s.end(q.method === 'HEAD' ? undefined : r.body)
}
const h1 = (H2 ? http2.createSecureServer : https.createServer)({ allowHTTP1: true, key: readFileSync(C + 'ca.key'), cert: readFileSync(C + 'ca.pem'), SNICallback: (h, cb) => { try { cb(null, secure(h)) } catch (e) { cb(e) } } }, answer).listen(0, '127.0.0.1')
let conns = 0
// every chunk arrives half a round trip later, in order; opening a connection costs one more round trip (TCP), TLS then pays its own
const later = (a, b) => { a.on('data', d => setTimeout(() => { if (!b.destroyed) b.write(d) }, RTT / 2)); a.on('end', () => setTimeout(() => b.end(), RTT / 2)); a.on('close', () => setTimeout(() => b.destroy(), RTT / 2 + 5)) }
const proxy = http.createServer(answer); proxy.on('connect', async (q, sock, head) => { conns++; if (RTT) await sleep(RTT); const c = net.connect(h1.address().port, '127.0.0.1', () => { sock.write('HTTP/1.1 200 OK\r\n\r\n'); if (head.length) c.write(head); if (!RTT) { c.pipe(sock); sock.pipe(c) } else { later(c, sock); later(sock, c) } }); c.on('error', () => sock.destroy()); sock.on('error', () => c.destroy()) })
await new Promise(r => proxy.listen(0, '127.0.0.1', r)); for (const s of [h1, proxy]) { s.on('clientError', (e, k) => k.destroy()); s.on('tlsClientError', () => {}) }
const PROXY = 'http://127.0.0.1:' + proxy.address().port
let port = 9700
const E = {
  obscura: [process.env.OBSCURA, (d, p) => ['serve', '--port', p, '--allow-private-network', '--proxy', PROXY]],
  'headless-shell': [process.env.SHELL_BIN, (d, p) => ['--headless', '--disable-gpu', '--no-first-run', '--password-store=basic', '--use-mock-keychain', '--disable-background-networking', '--disable-component-update', '--ignore-certificate-errors', '--disable-quic', `--proxy-server=${PROXY}`, `--user-data-dir=${d}`, `--remote-debugging-port=${p}`, 'about:blank']],
}
for (const k of ['2', '3', '4']) E['obscura' + k] = [process.env['OBSCURA' + k], E.obscura[1]]   // more Obscura builds, from OBSCURA2, 3, 4
E['headless-shell-h1'] = [process.env.SHELL_BIN, (d, p) => ['--disable-http2', ...E['headless-shell'][1](d, p)]]
const names = opt('engines', 'headless-shell,obscura').split(',')
async function start(n) {
  const dir = mkdtempSync(tmpdir() + '/oreplay-'), p = String(port++), proc = spawn(E[n][0], E[n][1](dir, p), { stdio: ['ignore', 'ignore', opt('stderr') ? openSync(`${opt('stderr')}.${n}.${port}`, 'a') : 'ignore'], env: { ...process.env, SSL_CERT_FILE: C + 'ca.pem' } })
  for (let i = 0; i < 3000; i++) { try { if ((await fetch(`http://127.0.0.1:${p}/json/version`)).ok) break } catch {} await sleep(5) }
  const b = await chromium.connectOverCDP(`http://127.0.0.1:${p}`)
  return { n, b, proc, stop: async () => { await b.close().catch(() => {}); proc.kill(); await sleep(400); rmSync(dir, { recursive: true, force: true, maxRetries: 5 }) } }
}
const cpu = pid => { const rows = execFileSync('ps', ['-axo', 'pid=,ppid=,time=']).toString().trim().split('\n').map(l => l.trim().split(/\s+/)), t = [String(pid)]; for (let i = 0; i < t.length; i++) for (const r of rows) if (r[1] === t[i]) t.push(r[0]); return rows.filter(r => t.includes(r[0])).reduce((a, r) => a + r[2].split(':').reduce((x, y) => x * 60 + +y, 0), 0) }
async function visit(e, url, check, how) {
  seen = []; peak = 0; conns = 0; const ctx = await e.b.newContext(), pg = await ctx.newPage(), c0 = cpu(e.proc.pid), t = performance.now(), r = {}
  let done; const nav = pg.goto(url, { waitUntil: 'load', timeout: 60000 }).then(() => { r.load = Math.round(performance.now() - t) }, x => { r.error = x.message.split('\n')[0].slice(0, 140) }).then(() => { done = true })
  if (how === 'load') await nav
  while (performance.now() - t < 60000) { if (await Promise.race([pg.evaluate(check).catch(() => false), sleep(10000)])) { r.ready = Math.round(performance.now() - t); break } if (r.error || (done && performance.now() - t > (r.load || 0) + 6000)) break; await sleep(25) }
  await nav; r.cpu = +(cpu(e.proc.pid) - c0).toFixed(2)
  Object.assign(r, { requests: seen.length, h2: seen.filter(x => x.v === '2.0').length, conns, missing: seen.filter(x => x.missing).length, failed: seen.filter(x => x.failed).length, peak, doc_at: Math.round(seen[0]?.at - t), last_at: Math.round(Math.max(...seen.map(x => x.at)) - t), mb: +(seen.reduce((a, x) => a + (x.bytes || 0), 0) / 1e6).toFixed(1) })
  if (opt('waterfall')) appendFileSync(opt('waterfall'), JSON.stringify({ engine: e.n, url, delay, how, t: seen.map(x => [Math.round(x.at - t), Math.round((x.end || performance.now()) - t), x.bytes || 0, x.u.slice(0, 160)]) }) + '\n')
  return { r, ctx, pg }
}
const log = r => { appendFileSync(OUT, JSON.stringify({ mode, ...r }) + '\n'); console.log(JSON.stringify(r)) }
if (mode === 'record') for (const [site, [url, check]] of sites) for (const n of names) { const e = await start(n), { r, ctx } = await visit(e, url, check, 'load'); await sleep(1500); await ctx.close().catch(() => {}); await e.stop(); log({ site, engine: n, ...r }); await sleep(+opt('pause', 3) * 1000) }
if (mode === 'run') for (let run = 0; run < RUNS; run++) for (const [k, [site, [url, check]]] of sites.entries()) for (const d of opt('delay', '0').split(',')) for (const how of opt('check', 'load').split(',')) for (let j = 0; j < names.length; j++) {
  const n = names[(j + run + k) % names.length]; delay = +d; const e = await start(n); await visit(e, 'https://warm.up.test/', 'true', 'load').then(v => v.ctx.close()).catch(() => {})
  const { r, ctx } = await visit(e, url, check, how); log({ site, engine: n, delay, how, run, ...r }); await Promise.race([ctx.close().catch(() => {}), sleep(3000)]); await e.stop()
}
if (mode === 'probe') for (const [site, [url, check]] of sites) for (const n of names) {
  const e = await start(n), { r, ctx, pg } = await visit(e, url, check, 'load'); await sleep(3000)
  const m = await pg.evaluate(`(() => { const b = document.body, el = document.createElement('div'); el.textContent = 'x'; b.append(el); let k = 0
    const time = (f, inner) => { const a = []; for (let i = 0; i < 7; i++) { const t = performance.now(); for (let j = 0; j < inner; j++) { k++; f(); el.offsetHeight } a.push((performance.now() - t) / inner) } return +a.sort((x, y) => x - y)[3].toFixed(3) }
    el.offsetHeight; const o = { elements: document.querySelectorAll('*').length, rules: [...document.styleSheets].reduce((s, x) => { try { return s + x.cssRules.length } catch { return s } }, 0) }
    o.small_title = time(() => { el.title = 't' + k }, 5); o.small_text = time(() => { el.firstChild.data = 'x' + k }, 5); o.small_append = time(() => { if (k % 2) el.append(document.createElement('i')); else el.lastChild.remove() }, 5)
    const h0 = b.scrollHeight; o.everything = time(() => { document.documentElement.style.letterSpacing = (1 + k % 9) + 'px' }, 1); o.height_changed = b.scrollHeight !== h0; return o })()`).catch(x => ({ error: x.message.slice(0, 200) }))
  if (opt('sample') && n.startsWith('obscura')) {
    const s = spawn('sample', [String(e.proc.pid), '4', '1', '-mayDie', '-file', `${opt('sample')}.${site}.sample.txt`], { stdio: 'ignore' }), end = new Promise(x => s.on('close', x)); await sleep(300)
    await pg.evaluate(`(() => { const t = performance.now(); for (let k = 0; performance.now() - t < 4500; k++) { document.documentElement.style.letterSpacing = (1 + k % 9) + 'px'; document.body.lastElementChild.offsetHeight + document.body.lastElementChild.getBoundingClientRect().top } })()`).catch(() => {}); await end
  }
  log({ site, engine: n, load: r.load, ...m }); await Promise.race([ctx.close().catch(() => {}), sleep(3000)]); await e.stop()
}
if (mode === 'profile') for (const [site, [url, check]] of sites) for (const n of names) {
  delay = +opt('delay', 0); const e = await start(n); await visit(e, 'https://warm.up.test/', 'true', 'load').then(v => v.ctx.close()).catch(() => {})
  if (n.startsWith('obscura')) {
    const f = `${OUT}.${site}.sample.txt`, s = spawn('sample', [String(e.proc.pid), '60', '1', '-mayDie', '-file', f], { stdio: 'ignore' }); await sleep(1500)
    const { r } = await visit(e, url, check, 'load'); s.kill('SIGINT'); await new Promise(x => { s.on('close', x); setTimeout(x, 60000) }); log({ site, engine: n, ...r, sample: f })
  } else {
    const c = await e.b.newBrowserCDPSession(), ev = []; c.on('Tracing.dataCollected', x => ev.push(...x.value))
    await c.send('Tracing.start', { transferMode: 'ReportEvents', traceConfig: { includedCategories: ['devtools.timeline', 'v8', 'blink', 'disabled-by-default-v8.compile', '__metadata'] } })
    const { r } = await visit(e, url, check, 'load'); await new Promise(async x => { c.on('Tracing.tracingComplete', x); await c.send('Tracing.end') })
    const main = new Set(ev.filter(x => x.name === 'thread_name' && x.args.name === 'CrRendererMain').map(x => x.pid + ':' + x.tid)), own = {}, by = {}
    for (const x of ev) if (x.ph === 'X' && main.has(x.pid + ':' + x.tid)) (by[x.pid + ':' + x.tid] ||= []).push(x)
    for (const l of Object.values(by)) { l.sort((a, b) => a.ts - b.ts || b.dur - a.dur); const st = []; for (const x of l) { while (st.length && st.at(-1).ts + st.at(-1).dur <= x.ts) st.pop(); const d = x.dur || 0; own[x.name] = (own[x.name] || 0) + d; if (st.length) own[st.at(-1).name] -= d; st.push({ ts: x.ts, dur: d, name: x.name }) } }
    const cnt = {}; for (const l of Object.values(by)) for (const x of l) cnt[x.name] = (cnt[x.name] || 0) + 1
    log({ site, engine: n, ...r, own_ms: Object.fromEntries(Object.entries(own).sort((a, b) => b[1] - a[1]).slice(0, 25).map(([k, v]) => [k, [Math.round(v / 1000), cnt[k]]])) })
  }
  await e.stop()
}
process.exit(0)
