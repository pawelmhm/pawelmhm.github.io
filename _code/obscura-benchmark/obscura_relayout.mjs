// What does one small change cost on a page of N rows? Changes one element, asks for a size, repeats; in Obscura and in Chrome's headless shell.
//   OBSCURA=... SHELL_BIN=... LAB=<folder with playwright-core> node obscura_relayout.mjs [--rows 250,1000,4000] [--ms 700: time per cell] [--only 'title attribute'] [--sample file: macOS stacks of Obscura, for obscura_stacks.py] > relayout.md
// If the cost grows with the page and not with the change, the browser redoes the whole page. Each cell: median ms of one change + one read (at least 5).
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import { mkdtempSync, rmSync } from 'node:fs'
import http from 'node:http'
import { tmpdir } from 'node:os'
const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')
const opt = (n, d) => process.argv.includes('--' + n) ? process.argv[process.argv.indexOf('--' + n) + 1] : d, ROWS = opt('rows', '250,1000,4000').split(',').map(Number), MS = +opt('ms', 700), sleep = ms => new Promise(r => setTimeout(r, ms))
const page = q => `<!doctype html><title>r</title><style>body{margin:0;font:14px sans-serif}.row{display:flex;padding:4px}.c{width:200px;padding:0 8px}${q.get('has') ? '.g:has(.never) .c{color:red}.z:not(:has(b)){margin:1px}' : ''}</style><div id=top>top</div><div id=m style="position:absolute;top:0;left:0">m</div><div id=app>${Array.from({ length: +q.get('n') }, (_, i) => `<div class=row><div class=c>Item number ${i}</div><div class=c>some more words here ${i}</div></div>`).join('')}</div>`
const srv = http.createServer((q, s) => { s.setHeader('content-type', 'text/html'); s.end(page(new URL(q.url, 'http://x').searchParams)) }); await new Promise(r => srv.listen(0, '127.0.0.1', r))
const CASES = {
  'nothing, only read': ['', 'top.offsetHeight'],
  'title attribute (no visual effect)': ['top.title="t"+k', 'top.offsetHeight'],
  'text colour': ['top.style.color=k%2?"red":"blue"', 'top.offsetHeight'],
  'text of one element': ['top.firstChild.data="top "+k', 'top.offsetHeight'],
  'text in a box outside the flow': ['m.firstChild.data="m "+k', 'm.offsetHeight'],
  'height of one element': ['top.style.height=(20+k%50)+"px"', 'top.offsetHeight'],
  'innerHTML of one element': ['top.innerHTML="<i>"+k+"</i>"', 'top.offsetHeight'],
  'add and remove one element': ['if(k%2)top.append(document.createElement("i"));else top.lastChild.remove()', 'top.offsetHeight'],
  'the same, CSS has two :has() rules': ['if(k%2)top.append(document.createElement("i"));else top.lastChild.remove()', 'top.offsetHeight', 1],
}
const E = { 'headless shell': [process.env.SHELL_BIN, (d, p) => ['--headless', '--disable-gpu', '--password-store=basic', '--use-mock-keychain', `--user-data-dir=${d}`, `--remote-debugging-port=${p}`]], Obscura: [process.env.OBSCURA, (d, p) => ['serve', '--port', p, '--allow-private-network']] }
const cases = Object.entries(CASES).filter(([c]) => c.startsWith(opt('only', ''))), R = {}; let port = 9850, sampled = !opt('sample')
for (const [n, [bin, args]] of Object.entries(E)) {
  const d = mkdtempSync(tmpdir() + '/orel-'), p = String(port++), proc = spawn(bin, args(d, p), { stdio: 'ignore' })
  for (let i = 0; i < 2000; i++) { try { if ((await fetch(`http://127.0.0.1:${p}/json/version`)).ok) break } catch {} await sleep(5) }
  const b = await chromium.connectOverCDP(`http://127.0.0.1:${p}`)
  for (const rows of ROWS) for (const [c, [change, read, has]] of cases) {
    const ctx = await b.newContext(), pg = await ctx.newPage(); await pg.goto(`http://127.0.0.1:${srv.address().port}/?n=${rows}${has ? '&has=1' : ''}`)
    if (opt('sample') && n === 'Obscura') { await pg.evaluate('document.getElementById("top").offsetHeight'); spawn('sample', [String(proc.pid), String(Math.floor(MS / 1000)), '1', '-mayDie', '-file', opt('sample')], { stdio: 'ignore' }).on('close', () => { sampled = true }) }
    // several changes per sample, because one is below the clock's resolution in Chrome; Obscura's clock ticks once per ms
    const batch = n === 'Obscura' && !c.startsWith('nothing') ? 2 : 20
    const r = await pg.evaluate(`(() => { const top = document.getElementById('top'), m = document.getElementById('m'), a = []; let k = 0, s = top.offsetHeight; const t0 = performance.now()
      while (a.length < 5 || (performance.now() - t0 < ${MS} && a.length < 4000)) { const t = performance.now(); for (let j = 0; j < ${batch}; j++) { k++; ${change}; s += ${read} } a.push((performance.now() - t) / ${batch}) }
      a.sort((x, y) => x - y); top.style.height = '77px'; const h = top.offsetHeight, y = document.getElementById('app').getBoundingClientRect().top; return [a[a.length >> 1], h, y] })()`)
    if (r[1] !== 77 || r[2] !== 77) throw Error(`${n} gave a wrong size after the changes: ${r}`)
    R[[n, rows, c]] = r[0]
    await ctx.close()
  }
  while (n === 'Obscura' && !sampled) await sleep(200)
  await b.close(); proc.kill(); await sleep(300); rmSync(d, { recursive: true, force: true, maxRetries: 5 })
}
const f = x => x >= 10 ? x.toFixed(0) : x.toFixed(x < .1 ? 3 : 2)
console.log(`# One small change, then one size read: ms, median\n\n| What changes | ${Object.keys(E).flatMap(n => ROWS.map(r => `${n}, ${r} rows`)).join(' | ')} |\n|---|${'--:|'.repeat(ROWS.length * 2)}`)
for (const [c] of cases) console.log(`| ${c} | ${Object.keys(E).flatMap(n => ROWS.map(r => f(R[[n, r, c]]))).join(' | ')} |`)
process.exit(0)
