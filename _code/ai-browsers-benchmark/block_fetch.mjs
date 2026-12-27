// Does Playwright request blocking work in Lightpanda on default settings? Blocks a fetch(), not an iframe. LAB=<folder with playwright-core> node block_fetch.mjs <lightpanda binary>
import { createRequire } from 'node:module'; import { spawn } from 'node:child_process'; import http from 'node:http'
const { chromium } = createRequire(process.env.LAB + '/')('playwright-core')
let hits = 0
const srv = http.createServer((q, s) => { if (q.url === '/data') { hits++; return s.end('real') } s.setHeader('content-type', 'text/html'); s.end('<p id=o>-</p><script>fetch("/data").then(r=>r.text()).then(t=>o.textContent=t).catch(()=>o.textContent="blocked")</script>') }).listen(9877, '127.0.0.1')
const p = spawn(process.argv[2], ['serve', '--host', '127.0.0.1', '--port', '9876', '--log-level', 'error'], { stdio: 'ignore', env: { ...process.env, LIGHTPANDA_DISABLE_TELEMETRY: 'true' } })
await new Promise(r => setTimeout(r, 800)); const b = await chromium.connectOverCDP('http://127.0.0.1:9876')
for (const block of [false, true]) { hits = 0; const c = await b.newContext(), g = await c.newPage(); if (block) await g.route('**/data', r => r.abort()); await g.goto('http://127.0.0.1:9877/'); await new Promise(r => setTimeout(r, 400)); console.log({ block, page: await g.textContent('#o'), hits }); await c.close() }
await b.close(); p.kill(); process.exit()
