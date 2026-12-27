// Playwright feature checks across AI-agent / headless browsers (same 13 checks as obscura_features.mjs).
//   LIGHTPANDA=... KITESURF=... CHROMIUM=... LAB=/tmp/lpk-lab/pw \
//     node research/scripts/browser_features.mjs --engines lightpanda,kitesurf,chromium --shots /tmp/lpk-lab/shots > features.md
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import { mkdtempSync, mkdirSync, rmSync } from 'node:fs'
import http from 'node:http'
import net from 'node:net'
import { tmpdir } from 'node:os'

const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')
const rest = process.argv.slice(2)
const opt = (n, d) => rest.includes('--' + n) ? rest[rest.indexOf('--' + n) + 1] : d
const SHOTS = opt('shots', '/tmp/lpk-lab/shots')
const HTTP_PORT = +opt('http-port', 8916)
const REQ_ENGINES = opt('engines', 'lightpanda,kitesurf,chromium').split(',').filter(Boolean)
mkdirSync(SHOTS, { recursive: true })
const sleep = ms => new Promise(r => setTimeout(r, ms))
const freePort = () => new Promise((res, rej) => {
  const s = net.createServer()
  s.once('error', rej)
  s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(String(p))) })
})

const HTML = `<!doctype html><title>t</title><style>#box{width:120px;height:40px;position:absolute;left:300px;top:200px}</style>
<form action="/done"><input name=q id=q><select id=s><option>a<option>b</select><button>Go</button></form><div id=box>box</div>
<button id=c onclick="this.textContent='clicked'">click</button><iframe src="/frame"></iframe><canvas id=cv width=50 height=50></canvas>
<a id=dl href="/file" download>file</a><div id=sh></div><script>sh.attachShadow({mode:'open'}).innerHTML='<b id=in>shadow</b>'</script>`
http.createServer((q, s) => {
  if (q.url === '/file') return s.setHeader('content-disposition', 'attachment; filename=a.txt'), s.end('hello')
  s.setHeader('content-type', 'text/html'); s.setHeader('set-cookie', 'a=1')
  s.end(q.url.startsWith('/done') ? '<title>done</title>' + q.url : q.url === '/frame' ? '<p id=f>in frame</p>' : HTML)
}).listen(HTTP_PORT, '127.0.0.1')

const U = `http://127.0.0.1:${HTTP_PORT}/`
const CHECKS = {
  'click a button': async p => { await p.click('#c'); return await p.textContent('#c') === 'clicked' },
  'type and submit a form': async p => { await p.fill('#q', 'hi'); await p.click('form button'); await p.waitForURL(/done\?q=hi/); return true },
  'choose from a dropdown': async p => { await p.selectOption('#s', 'b'); return await p.inputValue('#s') === 'b' },
  'element position (layout)': async p => { const b = await p.locator('#box').boundingBox(); return b && b.x === 300 && b.y === 200 && b.width === 120 },
  'read inside an iframe': async p => await p.frameLocator('iframe').locator('#f').textContent() === 'in frame',
  'read inside shadow DOM': async p => await p.locator('#in').textContent() === 'shadow',
  'cookies kept per session': async p => (await p.context().cookies()).some(c => c.name === 'a'),
  'block a request': async p => { await p.route('**/frame', r => r.abort()); let failed = false; p.on('requestfailed', () => { failed = true }); await p.goto(U); await sleep(300); return failed },
  'download a file': async p => { const [d] = await Promise.all([p.waitForEvent('download'), p.click('#dl')]); return d.suggestedFilename() === 'a.txt' },
  'draw on a 2D canvas': async p => await p.evaluate(`(()=>{const x=cv.getContext('2d');x.fillStyle='#f00';x.fillRect(0,0,50,50);return x.getImageData(5,5,1,1).data[0]===255})()`),
  'WebGL': async p => await p.evaluate(`!!document.createElement('canvas').getContext('webgl')`),
  'PDF': async p => (await p.pdf()).length > 500,
  'screenshot': async p => (await p.screenshot()).length > 500,
}

const ALL = {
  lightpanda: [process.env.LIGHTPANDA, (d, p) => ['serve', '--host', '127.0.0.1', '--port', p, '--log_level', 'error']],
  kitesurf: [process.env.KITESURF, (d, p) => [p]],
  chromium: [process.env.CHROMIUM || process.env.CHROME, (d, p) => ['--headless', '--disable-gpu', '--password-store=basic', '--use-mock-keychain', ...(process.platform === 'linux' ? ['--no-sandbox', '--disable-dev-shm-usage'] : []), `--user-data-dir=${d}`, `--remote-debugging-port=${p}`, 'about:blank']],
}

const res = {}
for (const n of REQ_ENGINES) {
  const [bin, args] = ALL[n]
  const dir = mkdtempSync(tmpdir() + '/bfeat-'), p = await freePort()
  const proc = spawn(bin, args(dir, p), { stdio: 'ignore', env: { ...process.env, LIGHTPANDA_DISABLE_TELEMETRY: 'true' } })
  const t0 = performance.now()
  for (;;) {
    if (proc.exitCode !== null) throw new Error(`${n} exited early with code ${proc.exitCode}`)
    try { if ((await fetch(`http://127.0.0.1:${p}/json/version`)).ok) break } catch {}
    if (performance.now() - t0 > 20000) { proc.kill('SIGKILL'); throw new Error(n + ' did not start') }
    await sleep(50)
  }
  const b = await chromium.connectOverCDP(`http://127.0.0.1:${p}`)
  for (const [c, f] of Object.entries(CHECKS)) {
    const ctx = await b.newContext(), page = await ctx.newPage(); page.setDefaultTimeout(8000)
    ;(res[c] ??= {})[n] = await Promise.race([
      (async () => { await page.goto(U); return await f(page) ? 'yes' : 'no (wrong result)' })().catch(e => 'no: ' + e.message.split('\n')[0].slice(0, 90)),
      sleep(15000).then(() => 'no: 15 s'),
    ])
    await Promise.race([ctx.close().catch(() => {}), sleep(2000)])
  }
  await b.close().catch(() => {})
  proc.kill()
  await sleep(300)
  rmSync(dir, { recursive: true, force: true, maxRetries: 5 })
}
console.log('| check | ' + REQ_ENGINES.join(' | ') + ' |\n|---|' + '---|'.repeat(REQ_ENGINES.length))
for (const [c, r] of Object.entries(res)) console.log(`| ${c} | ` + REQ_ENGINES.map(n => r[n]).join(' | ') + ' |')
process.exit(0)
