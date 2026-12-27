// What works in Obscura when Playwright drives it, checked against Chrome's headless shell on the same steps.
//   OBSCURA=... SHELL_BIN=... LAB=<folder with playwright-core> node obscura_features.mjs --shots <folder> > features.md
// Each check states what must be true at the end; a check that throws or takes 20 s fails.
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import { mkdtempSync, mkdirSync } from 'node:fs'
import http from 'node:http'
import { tmpdir } from 'node:os'
const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')
const SHOTS = process.argv[process.argv.indexOf('--shots') + 1]; mkdirSync(SHOTS, { recursive: true })
const sleep = ms => new Promise(r => setTimeout(r, ms))
const HTML = `<!doctype html><title>t</title><style>#box{width:120px;height:40px;position:absolute;left:300px;top:200px}</style>
<form action="/done"><input name=q id=q><select id=s><option>a<option>b</select><button>Go</button></form><div id=box>box</div>
<button id=c onclick="this.textContent='clicked'">click</button><iframe src="/frame"></iframe><canvas id=cv width=50 height=50></canvas>
<a id=dl href="/file" download>file</a><div id=sh></div><script>sh.attachShadow({mode:'open'}).innerHTML='<b id=in>shadow</b>'</script>`
http.createServer((q, s) => {
  if (q.url === '/file') return s.setHeader('content-disposition', 'attachment; filename=a.txt'), s.end('hello')
  s.setHeader('content-type', 'text/html'); s.setHeader('set-cookie', 'a=1')
  s.end(q.url.startsWith('/done') ? '<title>done</title>' + q.url : q.url === '/frame' ? '<p id=f>in frame</p>' : HTML)
}).listen(8912, '127.0.0.1')
const U = 'http://127.0.0.1:8912/'
const CHECKS = {
  'click a button': async p => { await p.click('#c'); return await p.textContent('#c') === 'clicked' },
  'type and submit a form': async p => { await p.fill('#q', 'hi'); await p.click('form button'); await p.waitForURL(/done\?q=hi/); return true },
  'choose from a dropdown': async p => { await p.selectOption('#s', 'b'); return await p.inputValue('#s') === 'b' },
  'element position (layout)': async p => { const b = await p.locator('#box').boundingBox(); return b.x === 300 && b.y === 200 && b.width === 120 },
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
const REAL = { hackernews: 'https://news.ycombinator.com/', wikipedia: 'https://en.wikipedia.org/wiki/Web_scraping', 'react-dev': 'https://react.dev/', github: 'https://github.com/torvalds/linux' }
const E = { obscura: [process.env.OBSCURA, p => ['serve', '--port', p, '--allow-private-network']], 'headless-shell': [process.env.SHELL_BIN, p => ['--headless', '--password-store=basic', '--use-mock-keychain', ...(process.platform === 'linux' ? ['--no-sandbox'] : []), `--user-data-dir=${mkdtempSync(tmpdir() + '/ofeat-')}`, `--remote-debugging-port=${p}`, 'about:blank']] }
const res = {}; let port = 9600
for (const [n, [bin, args]] of Object.entries(E)) {
  const p = port++, proc = spawn(bin, args(String(p)), { stdio: 'ignore' }); await sleep(1500)
  const b = await chromium.connectOverCDP(`http://127.0.0.1:${p}`)
  for (const [c, f] of Object.entries(CHECKS)) {
    const ctx = await b.newContext(), page = await ctx.newPage(); page.setDefaultTimeout(8000)
    ;(res[c] ??= {})[n] = await Promise.race([(async () => { await page.goto(U); return await f(page) ? 'yes' : 'no (wrong result)' })().catch(e => 'no: ' + e.message.split('\n')[0].slice(0, 90)), sleep(20000).then(() => 'no: 20 s')])
    await Promise.race([ctx.close().catch(() => {}), sleep(2000)])
  }
  for (const [s, u] of Object.entries(REAL)) {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 800 } }), page = await ctx.newPage()
    await page.goto(u, { timeout: 25000 }).catch(() => {}); await sleep(1500)
    await page.screenshot({ path: `${SHOTS}/${s}-${n}.png`, timeout: 20000 }).catch(e => console.error(n, s, e.message.split('\n')[0]))
    await Promise.race([ctx.close().catch(() => {}), sleep(2000)])
  }
  proc.kill()
}
console.log('| check | obscura | headless-shell |\n|---|---|---|'); for (const [c, r] of Object.entries(res)) console.log(`| ${c} | ${r.obscura} | ${r['headless-shell']} |`)
process.exit(0)
