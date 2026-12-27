---
layout: post
title: "Lightpanda, Cloudflare Kitesurf, and Chromium on real websites"
date: 2026-12-27 12:00:00
edited: 2026-12-27 21:13:00
categories: ai browser web-scraping benchmark
author: Paweł Miech
keywords: lightpanda browser, cloudflare kitesurf, headless browser for ai agents, lightpanda vs chrome, kitesurf vs chrome, chromium headless benchmark
excerpt: "Two Chrome-free browsers built for AI agents take opposite bets: Lightpanda is written in Zig for speed and low memory, while Cloudflare's Kitesurf runs Rust and WebAssembly in V8 isolates. On a Raspberry Pi 5 across 19 common real websites, Lightpanda was 2.2x faster than Chromium per site and used 82% less memory with five pages open; local Kitesurf was 3.4x slower."
---

After testing [Obscura against Chrome]({% post_url 2026-12-27-obscura-vs-chrome-real-websites %}) (where Obscura started 31x faster but loaded real websites 2.4x slower), I ran the same benchmark on two other Chrome-free browser engines:

- [Lightpanda](https://github.com/lightpanda-io/browser) (v1.0.11): a native binary written from scratch in Zig with V8, claiming to be "16x lighter and 9x faster than Chromium".
- [Cloudflare Kitesurf](https://github.com/cloudflare/kitesurf) (open-sourced in November 2026): written in Rust compiled to WebAssembly, running inside V8 isolates on Cloudflare's `workerd` runtime.

Both speak the Chrome DevTools Protocol (CDP), so the same Playwright script drove all three against Debian's full Chromium 154 on a Raspberry Pi 5 (4 GB RAM, Debian 13 arm64):

| median, lower is better | Lightpanda 1.0.11 | Kitesurf (local workerd) | Chromium 154 (full) |
|---|--:|--:|--:|
| cold start, local static page (CLI fetch) | **18 ms** | n/a (server-only) | 683 ms |
| browser server start (`/json/version`) | **72 ms** | 1,288 ms | 412 ms |
| local page, browser already open (`ready`) | **10 ms** | 488 ms | 87 ms |
| 19 common real websites (`ready`, 3/3 runs) | **227 ms** | 1,956 ms | 526 ms |
| sites with content in all 3 runs | **23/24** | 21/24 | 21/24 |
| memory, idle (PSS) | **16 MB** | 360 MB | 401 MB |
| memory, five real pages open (PSS) | **174 MB** (+158) | 880 MB (+520) | 968 MB (+567) |
| Playwright feature checks (12 checks, excl. WebGL) | 7 full, 2 partial ([edited](#edit)) | 8/12 | **12/12** |

Unlike Obscura, Lightpanda reached the target content selector faster than Chromium on 16 of 19 common real sites (2.2x faster by median per-site ratio; 227 ms vs 526 ms overall median) while using 82% less memory with five real pages open. Local Kitesurf was 3.4x slower than Chromium by median per-site ratio (1,956 ms vs 526 ms overall median, faster on 0 of 19 sites) and added nearly as much per-page memory (+520 MB vs +567 MB), which aligns with Cloudflare's own caveat that Kitesurf trades wall-clock speed for isolate-based multi-tenancy on Workers.

## Two opposite architectures for AI agent browsers

Most AI browser tools still wrap Chromium through Playwright or Puppeteer. Chromium was designed to render the visual web at 60 fps for humans, which makes it heavy to spin up per agent task. Lightpanda and Kitesurf both drop Chromium, but they optimize for different things.

### Lightpanda: Zig + V8, built for speed and footprint

[Lightpanda](https://lightpanda.io/docs/) is a single native binary written in Zig. It embeds V8 for JavaScript execution and implements its own DOM and network stack, skipping full browser UI and pixel-accurate CSS painting.

- **Interfaces:** CDP server (`lightpanda serve`), one-shot CLI (`lightpanda fetch --dump html|markdown|semantic_tree|structured_data`), MCP server, and an agent skill.
- **Where "9x faster, 16x lighter" comes from:** Lightpanda's [BENCHMARKS.md](https://github.com/lightpanda-io/demo/blob/main/BENCHMARKS.md#crawler-benchmark) crawls 933 subpages of **their own hosted Amiibo demo site** (`demo-browser.lightpanda.io/amiibo/`). At 1 process vs 1 Chrome tab, Lightpanda was **1.6x faster** (51.68 s vs 82.83 s) and used 27.2 MB vs 1.3 GB. The headline 9x speed gap comes from scaling concurrency to **25 Lightpanda processes** (4.81 s, 123 MB) against **25 Chrome tabs** (46.70 s, 2.0 GB).
- **Trade-offs:** It allows only one browser context at a time per CDP server process, and its PNG/PDF outputs are text/layout-only renderings rather than full Chromium painting.

### Cloudflare Kitesurf: Rust + WebAssembly inside V8 isolates

Cloudflare announced [Kitesurf](https://blog.cloudflare.com/kitesurf/) in August 2026 and open-sourced [cloudflare/kitesurf](https://github.com/cloudflare/kitesurf) in November. Cloudflare notes that Kitesurf started from [Obscura](https://github.com/h4ckf0r0day/obscura) ("We got the initial inspiration from obscura... Then, with the help of an AI agent, we tried to port it to Workers").

- **Architecture:** Native Rust compiled to WebAssembly (`core` for layout/paint/JS, `renderer-core` for rasterization) running inside Cloudflare Workers (`workerd`). Each navigation gets a fresh `PageScript` isolate, and rendering runs in a separate stateless `PageRenderer` isolate over Workers RPC.
- **Published claim:** Cloudflare reports passing 215,000+ Web Platform Tests (WPT). Cloudflare is candid about wall-clock speed: their [launch post](https://blog.cloudflare.com/kitesurf/) says "Chromium wins the stopwatch", while Kitesurf wins on CPU and memory by 3-7x on Workers.
- **Local runtime note:** The official `linux/arm64` image (`ghcr.io/cloudflare/kitesurf:latest`, digest `sha256:a0c167df478d50d7b8170eb8c0eef71eed0c5e6347b38cf0209485e5492c04b6`) bundles `workerd 2026-11-23` and the compiled Wasm engine. I extracted those layers directly onto Debian 13 (no Docker daemon overhead) and ran with the image's default `KITESURF_NATIVE_EVAL=1` (V8 eval instead of the in-Wasm boa interpreter) plus `KITESURF_ALLOW_PRIVATE_NETWORK=1` for local test pages. The [Kitesurf README](https://github.com/cloudflare/kitesurf#run-with-docker) notes that pre-compiling Wasm at startup holds about 350 MiB idle and 550 MiB after running pages locally.

## How I tested them

**Environment and versions:** Raspberry Pi 5 (4-core ARM64 Cortex-A76, 4 GB RAM, Debian 13 trixie, no GPU), Node.js `v20.19.2`, `playwright-core` over CDP. Browsers: Lightpanda `1.0.11` (`lightpanda-aarch64-linux`), Kitesurf (`workerd 2026-11-23`, arm64 manifest above), and Debian's full `/usr/bin/chromium` `154.0.8037.92` (`--headless --disable-gpu --no-sandbox --disable-dev-shm-usage --no-first-run --password-store=basic --use-mock-keychain`). Note that Playwright's default headless binary on desktop/CI is `chrome-headless-shell`, which is lighter and faster to start than full Chromium, and absolute timings on a 4-core 4 GB ARM64 Pi will differ from x86_64 servers.

I ran five tests:

1. **Cold start (10 runs):** One-shot CLI fetch of a local static page and a local `js+fetch` page (100 list items loaded via `fetch('/data.json')`). Lightpanda ran `lightpanda fetch --dump html --wait-until done` with `LIGHTPANDA_DISABLE_TELEMETRY=true`; Chromium ran `--headless --virtual-time-budget=1000 --dump-dom` (`--virtual-time-budget` fast-forwards timers so `js+fetch` completes without sleeping 1,000 ms). Kitesurf is a long-lived `workerd` CDP server with no one-shot CLI dump.
2. **Warm local pages (20 runs):** Each browser stays open and Playwright loads the same two local pages in fresh contexts, rotating engine order every round. `page.goto(..., { waitUntil: 'load' })` runs concurrently with a polling loop (`2 ms` interval on warm local pages, starting immediately at `t = 0`) so `ready` is recorded as soon as the target selector appears, without waiting for `load`.
3. **Memory (3 runs):** Total Linux PSS across the entire process tree (`/proc/<pid>/smaps_rollup`), idle and after opening 5 real sites (Wikipedia, GitHub, The Guardian, MDN, and react.dev) as 5 tabs in one shared context so Lightpanda's single-context limit is respected identically across all three browsers.
4. **24 real websites (3 runs each):** News, docs, package registries, SPAs, and e-commerce sites. Same concurrent navigation + `25 ms` selector polling (e.g., 30 `.athing` items on Hacker News or `pip install requests` on PyPI). Engine order rotates on every load. Chromium loaded images, CSS, and fonts by default (nothing blocked via `page.route`), so this compares default Chromium against Lightpanda's non-painting engine ([edited](#edit)).
5. **12 Playwright feature checks:** Clicking, forms, dropdowns, bounding-box layout, iframes, shadow DOM, cookies, request interception, file downloads, 2D canvas, PDF, and screenshots. WebGL was excluded from the score because the headless Pi has no GPU (all three returned `false`).

## Cold start and warm local pages

| metric (median, range) | Lightpanda 1.0.11 | Kitesurf | Chromium 154 (full) |
|---|--:|--:|--:|
| cold start, static (ms) | **18** (17-19) | n/a | 683 (636-694) |
| cold start, js+fetch (ms) | **19** (19-20) | n/a | 724 (673-778) |
| server startup `/json/version` (ms) | **72** (50-94) | 1,288 (1,001-1,576) | 412 (316-507) |
| warm static, ready (ms) | **10** (8-39) | 488 (250-507) | 87 (73-110) |
| warm js+fetch, ready (ms) | **11** (9-16) | 518 (273-575) | 117 (73-146) |

Lightpanda's cold start is ~38x faster than full Chromium (18-19 ms vs 683-724 ms), and with both browsers kept open on local pages it stays 8-10x faster (10-11 ms vs 87-117 ms). Kitesurf takes ~1.3 s to start `workerd` and pre-compile its WebAssembly modules, and ~0.5 s per local navigation because each navigation spins up a fresh `PageScript` isolate.

## Real websites

All three browsers loaded the expected content in **all 3 runs on 19 of 24 sites**. The 5 excluded sites each failed 3/3 on at least one browser:

- **Stack Overflow:** HTTP 403 to all three browsers (3/3).
- **npm:** HTTP 403 (`Just a moment...`) to Chromium (3/3); Lightpanda (899 ms) and Kitesurf (2,378 ms) both loaded it 3/3.
- **Hacker News:** HTTP 503 to Chromium (3/3); Lightpanda (741 ms) and Kitesurf (1,386 ms) both loaded it 3/3.
- **NPR:** HTTP 403 (`Access Denied`) to Kitesurf (3/3); Lightpanda (1,257 ms) and Chromium (2,856 ms) both loaded it 3/3.
- **Algolia HN Search (`hn.algolia.com`):** HTTP 200 to Kitesurf, but rendered 0 characters on all 3 runs (a real SPA failure); Lightpanda (880 ms) and Chromium (1,298 ms) both rendered the results 3/3.

Across the **19 real websites where all three browsers succeeded in every run (3/3)**, the per-site medians (ms until the target selector appeared):

| site (median ms to content, 3/3 runs) | Lightpanda 1.0.11 | Kitesurf | Chromium 154 |
|---|--:|--:|--:|
| GitHub Trending | **73** | 2,366 | 863 |
| angular.dev | **95** | 1,473 | 514 |
| MDN | **112** | 1,840 | 333 |
| CoinMarketCap | **121** | 14,200 | 756 |
| vuejs.org | **138** | 1,221 | 521 |
| svelte.dev | **143** | 1,083 | 557 |
| Wikipedia | **150** | 999 | 526 |
| react.dev | **181** | 1,827 | 522 |
| docs.python.org | **216** | 819 | 439 |
| The Guardian | **227** | 3,840 | 514 |
| BBC News | **275** | 6,698 | 451 |
| PyPI | **332** | 1,956 | 511 |
| Lobsters | **424** | 1,533 | 455 |
| GitHub (`torvalds/linux`) | **550** | 2,366 | 896 |
| crates.io | **614** | 2,174 | 1,340 |
| quotes.toscrape.com (JS) | **690** | 1,499 | 997 |
| books.toscrape.com | 805 | 2,338 | **556** |
| Ars Technica | 843 | 2,966 | **794** |
| IKEA | 2,138 | 12,704 | **1,546** |
| **Overall median across 19 sites** | **227** | **1,956** | **526** |

By **median per-site ratio**, Lightpanda was **2.2x faster than Chromium** (`0.46x`, range `0.08x-1.45x`, faster on 16 of 19 sites), while Kitesurf was **3.4x slower than Chromium** (`3.37x`, range `1.50x-18.78x`, faster on 0 of 19 sites) and **6.7x slower than Lightpanda** (`0.15x`, Lightpanda faster on 19 of 19). Note what selector polling does and does not prove: it measures time until the target content appears in the DOM (catching blank renders like Algolia on Kitesurf), not full-page visual fidelity or complete extraction of secondary page sections.

## Memory footprint

| state (median, range) | Lightpanda 1.0.11 | Kitesurf | Chromium 154 (full) |
|---|--:|--:|--:|
| idle (MB PSS) | **16** (16-16) | 360 (359-361) | 401 (395-402) |
| 5 real pages open (MB PSS) | **174** (170-175) | 880 (880-880) | 968 (944-991) |
| delta for 5 pages (MB) | **+158** (~32/page) | +520 (~104/page) | +567 (~113/page) |
| OS processes | **1** | **1** | 16 |

Lightpanda used 96% less memory than Chromium at idle (16 MB vs 401 MB) and 82% less with five real sites open (174 MB vs 968 MB), loading 5/5 pages in all three rounds. Kitesurf's local `workerd` process did not just pay a 360 MB idle Wasm compilation cost: opening five real pages added **+520 MB**, nearly matching Chromium's **+567 MB** delta.

## Playwright compatibility (12 checks)

Every Chrome-free engine has gaps, and they fail in different places (WebGL was also tested and returned `false` in all three engines because the headless Pi has no GPU, so it is excluded from the 12-check score):

- **Lightpanda (7 full, 2 partial of 12)** passed element bounding-box layout (added in 1.0.5+), file downloads, shadow DOM, cookies, and forms, and produced text/layout-only PDFs and screenshots, but failed iframes, request interception (`page.route`), and 2D canvas ([edited](#edit)).
- **Kitesurf (8/12)** passed request interception, 2D canvas, and full visual screenshots, but failed element bounding-box position, iframes, file downloads, and Playwright's `page.pdf()`.
- **Chromium (12/12)** passed all 12 checks.

| check | Lightpanda 1.0.11 | Kitesurf | Chromium 154 |
|---|---|---|---|
| click a button | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |
| type and submit a form | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |
| choose from a dropdown | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |
| element position (layout) | <span class="status-yes">yes</span> | <span class="status-no">no (wrong result)</span> | <span class="status-yes">yes</span> |
| read inside an iframe | <span class="status-no">no (timeout)</span> ([edited](#edit)) | <span class="status-no">no (timeout)</span> | <span class="status-yes">yes</span> |
| read inside shadow DOM | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |
| cookies kept per session | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |
| block a request | <span class="status-no">no (wrong result)</span> ([edited](#edit)) | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |
| download a file | <span class="status-yes">yes</span> | <span class="status-no">no (timeout)</span> | <span class="status-yes">yes</span> |
| draw on a 2D canvas | <span class="status-no">no (wrong result)</span> | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |
| PDF | <span class="status-partial">partial (text/layout only)</span> | <span class="status-no">no (error)</span> | <span class="status-yes">yes</span> |
| screenshot | <span class="status-partial">partial (text/layout only)</span> | <span class="status-yes">yes</span> | <span class="status-yes">yes</span> |

## What other benchmarks found

Several independent 2026 tests point in the same direction: Lightpanda's memory savings are consistently large, its real-site speed depends heavily on the workload and wait condition, and silent partial renders are the main risk to watch for.

- **[Doccraft](https://doccraft.dev/blog/lightpanda-real-sites) (Oct 2026, 28 JS-dependent homepages on an M3 Mac):** With Lightpanda 1.0.1's default `load` wait, it built 12 of 28 sites; switching to `networkidle` raised that to 21/28 and 22/28 across two runs.
- **[The GEO Community](https://thegeocommunity.com/blogs/generative-engine-optimization/lightpanda-chromium-browser-benchmark/) (Aug 2026, 150 official vendor URLs, 900 cold-start runs):** Lightpanda cut median wall time by 28.8% and peak process-tree memory by 95.3% compared to Chromium. In a blinded manual review of 29 pages where both engines passed automated checks, Lightpanda had 2 severe content omissions (6.9%, above their 5% ceiling), so they kept Chromium as their first-pass renderer.
- **[Allscreenshots](https://allscreenshots.com/blog/kitesurf-vs-playwright-chromium-benchmark) (Nov 2026, 25 public websites on Linux ARM64):** One of the few independent Kitesurf tests so far. Kitesurf completed 39 of 50 screenshot attempts vs 37 of 50 for their optimized Playwright/Chromium API, with 2.43x the aggregate latency across 17 paired sites and some returned images showing placeholders or nearly blank frames.

## When to use which

- **Use Lightpanda** when your AI agent or scraper reads DOM/text/markdown at scale and memory or concurrency is your bottleneck. Unlike Obscura, it reached target content faster than full Chromium on 16 of 19 real sites (~2.2x faster per site) and used 82% less RAM with five pages open. Watch out for iframes, request blocking ([edited](#edit)), 2D canvas, silent partial renders, and its single-context-per-process CDP limit.
- **Use Cloudflare Kitesurf** on Cloudflare Workers if you want isolate-per-page security and visual rendering without managing Chrome containers. Locally via `workerd`, it is 3.4x slower than Chromium and adds nearly as much per-page RAM, so it makes little sense as a local Playwright drop-in today.
- **Stay on Chromium / `chrome-headless-shell`** when you need full web compatibility (iframes, complex SPAs, downloads, reliable rendering) on arbitrary sites you do not control.

## Reproducing the test

- Lightpanda: [github.com/lightpanda-io/browser](https://github.com/lightpanda-io/browser) (`v1.0.11`, `lightpanda-aarch64-linux`)
- Cloudflare Kitesurf: [github.com/cloudflare/kitesurf](https://github.com/cloudflare/kitesurf) (`ghcr.io/cloudflare/kitesurf:latest`, `linux/arm64` digest `sha256:a0c167df478d50d7b8170eb8c0eef71eed0c5e6347b38cf0209485e5492c04b6`, `workerd 2026-11-23`)
- Chromium: Debian 13 `/usr/bin/chromium` (`154.0.8037.92`)
- Test scripts, URL/selector list, and raw JSONL results: [_code/ai-browsers-benchmark/](https://github.com/pawelmhm/pawelmhm.github.io/tree/master/_code/ai-browsers-benchmark)

### _EDIT_ (27/12/2026)
{: #edit}

After publishing I looked into why Lightpanda is so fast, and found two things this post got wrong or left out. The text above is unchanged, apart from the "edited" links.

**1. Lightpanda does support iframes and request blocking.**

- **Iframes** are off by default. With `lightpanda serve --load-resources iframe` the iframe check passes.
- **Request blocking** works on default settings. My check blocked the request for an iframe, which Lightpanda never sent, so there was nothing to block. When I blocked a `fetch()` call instead, it worked.

The corrected score is 8 full and 2 partial of 12 on default settings, and 9 full and 2 partial with iframes on. Only 2D canvas still fails. (I reran these checks with the macOS build of the same version, 1.0.11.)

**2. The speed and memory results are without stylesheets.** `lightpanda serve` doesn't download external stylesheets, images or iframes unless you ask for them, and I ran it with the defaults. Chromium loaded all of them.

To see how much that matters, I ran the 24 websites again with stylesheets on (`--load-resources stylesheet`), three rounds each. This was on a MacBook with Chrome 159, not on the Raspberry Pi, so compare the rows with each other and not with the tables above:

| 21 websites that worked in every browser | time to content compared with Chrome, median per site | faster than Chrome on |
|---|--:|--:|
| Lightpanda, default | 0.55x | 16 of 21 |
| Lightpanda, stylesheets on | 0.84x | 13 of 21 |

So part of Lightpanda's lead comes from skipping stylesheets. With them on, it was still ahead of Chrome on most sites, but by much less. Times for the same site varied a lot between rounds, so treat these as rough. I haven't measured memory with stylesheets on.

If your agent only reads text, the defaults are probably what you want. If it needs to know what is visible on the page, turn stylesheets on. The script and the raw results are in the [test kit](https://github.com/pawelmhm/pawelmhm.github.io/tree/master/_code/ai-browsers-benchmark).
