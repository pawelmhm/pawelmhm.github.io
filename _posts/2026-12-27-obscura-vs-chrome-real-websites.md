---
layout: post
title: "Obscura starts 30x faster than Chrome but loads websites slower"
date: 2026-12-27 00:05:00
categories: ai browser web-scraping benchmark
author: Paweł Miech
keywords: obscura browser, obscura headless browser, obscura vs chrome, headless browser for ai agents, playwright obscura, obscura benchmark
excerpt: "Obscura is an open-source headless browser for AI agents that is advertised as about 10x faster than Chrome. Its start is even faster than that. On 22 real websites it took 2.4x as long as Chrome to get to the content. On the three pages I profiled, most of the extra time was style and layout."
---

[Obscura](https://github.com/h4ckf0r0day/obscura) is an open-source headless browser for AI agents and web scraping, written
in Rust, with 45,000 GitHub stars. Its README says a static page loads in 51 ms, against about 500 ms in Chrome. I measured
it on a Raspberry Pi 5, where I could leave it running undisturbed:

| median, lower is better | Obscura | Chrome's headless shell | Chrome |
|---|--:|--:|--:|
| start, load a tiny local page, exit | **18 ms** | 156 ms | 566 ms |
| the same page, browser already open | **22 ms** | 28 ms | 80 ms |
| 22 real websites, browser already open | 1,198 ms | **488 ms** | 567 ms |
| 10 real websites, a new browser for each | 1,989 ms | **1,009 ms** | 1,577 ms |
| memory, just started | **26 MB** | 148 MB | 402 MB |
| memory, five real pages open | **521 MB** | 663 MB | 1,147 MB |

So the advertised number is real, and even modest. But it measures how fast the browser *starts*. Once a real website has to
load, Chrome was faster on 21 of 22 sites.

"Chrome's headless shell" is a slimmed-down Chrome without windows. It's what Playwright runs by default in headless mode, so if you
automate a browser today, that's probably the column to compare with.

## What Obscura is

A headless browser is a browser without a window, controlled by a program. Test suites and scrapers use one, and so do AI agents that
have to open a page, read it and click something.

Most of them run Chrome. Obscura isn't a Chrome build: it's a separate engine that uses V8, Chrome's JavaScript engine, and leaves out
much of the rest. It's a 64-69 MB download with nothing else to install. It speaks the Chrome DevTools Protocol, so existing Playwright and
Puppeteer scripts can connect to it, and it has a built-in MCP server, so Claude can use it as a tool.

The idea is taken seriously. Cloudflare built its own browser for agents, Kitesurf, and
[wrote](https://blog.cloudflare.com/kitesurf/): "We got the initial inspiration from obscura". They started by porting it to their
platform with the help of an AI agent, and "it didn't work very well at first".

## Where "10x faster" comes from

Obscura's [README](https://github.com/h4ckf0r0day/obscura/blob/508d54ebe01904df040f5952761a2c1b672dff4a/README.md#benchmarks) has three rows:

| page | Obscura | Chrome |
|---|--:|--:|
| static HTML | 51 ms | ~500 ms |
| JS + XHR + fetch | 84 ms | ~800 ms |
| dynamic scripts | 78 ms | ~700 ms |

Social media took it from there: ["This AI Browser Is Nearly 10x Faster Than Chrome"](https://www.youtube.com/watch?v=-gWKazFyhuM) had 238,000
views two days after it was posted.

The README doesn't say how the pages were loaded. The project's separate
[benchmark repository](https://github.com/h4ckf0r0day/obscura-benchmark/blob/2d7bc304fbb7ebefc44f770938192e3cede87dbd/README.md) does, and it's
honest about it. Its speed test starts a new browser process for every page, and it adds: "production Chrome would reuse one browser across tabs (the
cold-process numbers are Chrome's worst case)".

The same document has a second test, on 98 live websites. I'm not the first to notice it: a
[video in Portuguese](https://www.youtube.com/watch?v=6xMh6Cnhlkg) from December 24 says the result changes on real pages.

| their own test, 98 websites | pages rendered | median time | median memory |
|---|--:|--:|--:|
| Obscura | **94** | 5.2 s | **64 MB** |
| Chrome | 85 | **2.1 s** | 201 MB |

By the project's own numbers, Chrome was 2.5 times faster on real sites. They explain it with the time Obscura waits for heavy pages to settle.
They also ran it from a datacenter address, where many sites block visitors, and that explains most of Chrome's misses.

[GoLogin](https://gologin.com/blog/obscura-review/) tested an older version (0.2.6) in November and got a similar gap: 30 public pages took 90 seconds in Obscura and 41 in
Chrome's headless shell. With 25 sessions at once, though, a build of Obscura that can't draw pages was faster than the headless shell and used far less memory. GoLogin
sells a competing cloud browser, so keep that in mind.

## My test

I wanted to know if that holds without the settling time, and with both browsers used the way an agent would use them. I took Obscura 0.2.9 and
Chrome 161 and tested four things.

**Cold start.** A new process loads a tiny page from the same machine, prints it and exits. Ten runs: 18 ms for Obscura and 566 ms for Chrome,
31x faster. On my M2 MacBook it was 12 ms against 477 ms, 40x. The README undersells it.

**The same page with the browser left open.** Most of the difference disappears: 22 ms against 28 ms for the headless shell and 80 ms for Chrome.
On the Mac, Obscura and the headless shell were about the same (9 and 10 ms). What Obscura saves is mostly the start.

**Real websites.** 24 sites: news, documentation, package registries, shops, single-page apps. The same Playwright code drives all three browsers.
I don't trust the "page loaded" event to mean the same thing in different engines, so I timed how long it took until something specific was on the page: 30 stories
on Hacker News, or the text `pip install requests` on PyPI. Each site was loaded three times, with an empty session, and the browsers took turns.

npm and Stack Overflow blocked all three browsers. On the other 22, every browser got the content every time:

| ms until the content is there | Obscura | headless shell | Chrome |
|---|--:|--:|--:|
| docs.python.org | 357 | 222 | 308 |
| Wikipedia article | 436 | 134 | 323 |
| The Guardian | 582 | 253 | 233 |
| vuejs.org | 815 | 356 | 354 |
| Hacker News | 1,008 | 648 | 654 |
| crates.io | 1,301 | 975 | 1,356 |
| react.dev | 1,448 | 258 | 307 |
| PyPI | 2,003 | 351 | 378 |
| GitHub, torvalds/linux | 2,158 | 566 | 906 |
| IKEA | 4,611 | 744 | 1,210 |
| CoinMarketCap | 6,221 | 678 | 836 |
| NPR | 11,432 | 2,578 | 2,688 |

Obscura took 2.4x as long as Chrome on the median site and 3x as long as the headless shell. It beat Chrome once, on crates.io, by 4%, which
is too close to call. The browser's own load event says the same: 1,471 ms against 862.

**Real websites, a new browser each time.** This should be Obscura's best case, because it saves half a second on every start. It wasn't enough: on ten sites
the median was 2.0 s, against 1.6 s for Chrome and 1.0 s for the headless shell. This one includes each tool's own rule for when a page is finished, so I
trust it less than the test above.

## Why is it slower? What I ruled out, and what I found

A browser that starts 30 times faster and then loses on almost every site made me curious, so I tested the explanations I could think of.

| idea | what I did | result |
|---|---|---|
| It starts fast because it skips Chrome's profile folder | started Chrome with an empty and with an already used profile | no: 494 and 427 ms, against about 30 for Obscura either way |
| Chrome has a warm cache | checked my test | no: every visit had a new, empty session |
| Chrome uses HTTP/2, Obscura only HTTP/1.1 | held Chrome's headless shell to HTTP/1.1 | no: about as fast as before |
| The internet connection | saved three pages and served them to both from my laptop | no: the gap stayed |
| Style and layout | profiled both on those saved pages | **yes, the biggest part on all three** |
| Obscura asks for files later than Chrome | compared when each file was requested | **yes, on a network with a delay** |

**Cache.** Obscura does have one, but only in memory. When I loaded a page with twelve cacheable scripts a second time in the same session, it downloaded none of them again, like Chrome. After a
restart with the same storage folder it downloaded all twelve, and Chrome none. So if you restart the browser between visits to one site, Chrome has an advantage that my test doesn't show.

**HTTP/2.** The default build of Obscura speaks only HTTP/1.1, which is a
[known issue](https://github.com/h4ckf0r0day/obscura/issues/1151). It opens many connections: 143 for one load of CoinMarketCap. That looked like the answer, and it wasn't. On 12 sites, the headless shell limited to HTTP/1.1
took 0.96x its normal time to get to the content (median), and Obscura still took 3.5x as long as that. Obscura could still gain something from HTTP/2; it just isn't what makes Chrome fast here. My connection was
unstable during this run and 23 of 144 visits failed. Counting only the visits before the first failure gives about the same ratios (1.01x and 3.4x).

**Without the internet.** I saved three of the slow pages with everything they load and served the same files to both browsers from my MacBook. Median of five loads, until the load event:

| saved page | Obscura | headless shell |
|---|--:|--:|
| NPR | 3.3 s | 0.9 s |
| CoinMarketCap | 5.4 s | 0.35 s |
| PyPI | 0.9 s | 0.2 s |

**Style and layout.** Then I recorded what each browser's main thread was doing, one load per page:

| seconds of work | style + layout, Obscura | style + layout, headless shell | everything else, Obscura | everything else, headless shell |
|---|--:|--:|--:|--:|
| NPR | **3.0** | 0.25 | 0.9 | 1.1 |
| CoinMarketCap | **3.7** | 0.09 | 1.4 | 0.5 |
| PyPI | **0.5** | 0.06 | 0.3 | 0.1 |

"Style" means working out which CSS rules apply to each element, and "layout" means working out where it goes. On NPR, Obscura does everything else, mostly running scripts, about as fast as Chrome.

A script can change the page and then ask how tall an element is, and the browser has to redo style and layout before it can answer. Real pages do this all the time. Obscura didn't do it more often: on NPR it
updated styles 62 times, Chrome 163 times. Each time just cost it far more.

### One small change, the whole page again

To see why, I made a page with a growing number of rows, changed the text of one element at the top and asked for its height:

| ms per change | 250 rows | 1,000 rows | 4,000 rows |
|---|--:|--:|--:|
| headless shell | 0.005 | 0.005 | 0.005 |
| Obscura | 6.5 | 30 | 140 |

Chrome's cost depends on the change. Obscura's depends on the page. Even setting a `title` attribute, which changes nothing you can see, took 129 ms with 4,000 rows.

The source code of 0.2.9 says why: every pass starts with an empty layout tree and lays out the page from the beginning, including the text. Obscura can keep the styles of elements that didn't change, which saves
part of the work. But real pages often make it give those up as well:

- a page with styled shadow DOM, such as PyPI, gets a full restyle nearly every time;
- when a script adds or removes a CSS rule, all results are thrown away. CoinMarketCap did that 822 times in one load;
- so they are when a CSS animation touches half of the page or more, or when a script sets `innerHTML`.

Even when both browsers have to redo everything, Obscura is slower, but that's the smaller problem. On three saved pages:

| ms, median of 7 | one element added: headless shell | one element added: Obscura | everything redone: headless shell | everything redone: Obscura |
|---|--:|--:|--:|--:|
| Wikipedia | 0.04 | 45 | 10 | 59 |
| GitHub | 0.06 | 122 | 11 | 124 |
| PyPI | 0.02 | 55 | 4 | 56 |

On GitHub and PyPI, adding one element cost Obscura as much as redoing everything. One reason the full redo is slow: Obscura keeps CSS rules as text and reads that text again for every element, every time.

This also explains why the small test pages look so good: they have almost nothing to lay out.

### Would fixing layout be enough?

Not quite. Obscura can be built without its layout engine, and that shows roughly the most a layout fix could gain. I also made builds with HTTP/2 switched on, and loaded five saved pages over a simulated network where a round trip takes 40 ms.
Median of three loads, until the load event:

| seconds | headless shell | Obscura | with HTTP/2 | without layout | without layout, with HTTP/2 |
|---|--:|--:|--:|--:|--:|
| CoinMarketCap | 0.67 | 5.22 | 0.87* | 0.87 | 0.87 |
| GitHub | 0.45 | 1.24 | 1.27 | 1.04 | 1.05 |
| NPR | 1.26 | 4.03 | 4.84 | 2.35 | 2.33 |
| PyPI | 0.53 | 1.68 | 1.48 | 0.83 | 0.77 |
| Wikipedia | 0.48 | 1.22 | 1.08 | 0.46 | 0.36 |
| **median, compared with the headless shell** | 1x | 3.2x | 2.8x | 1.6x | 1.5x |

*\*One of three loads failed, and the load event came early: the content took 2.3 s, against 0.9 s in the headless shell.*

Taking layout out closes most of the gap. HTTP/2 adds little. The build without layout also skips images and fonts, so it does less work than Chrome, and on four of the five pages it's still slower.

Part of the rest is when files are requested. On GitHub, the headless shell asked for about 50 style sheets and scripts within 6 ms. Obscura asked for the style sheets first and then for the scripts in small groups, one after another, and every group waits
for the network again. That's [reported too](https://github.com/h4ckf0r0day/obscura/issues/1151), and a [fix](https://github.com/h4ckf0r0day/obscura/pull/1152) has been open since October.

How hard is the layout part to fix? Some of it looks manageable: ignoring changes that can't affect the layout, or keeping the styles when a script adds a rule. Updating only the part of the layout that changed is a big job. The main layout function is about 2,700
lines long, and it's written to start from nothing each time. Chrome's engine has had many years for this.

I'm not the first to see this either. Contributors have reported [layouts rebuilt for one element](https://github.com/h4ckf0r0day/obscura/issues/1876),
[text shaped again when it hasn't changed](https://github.com/h4ckf0r0day/obscura/issues/2081) and [`:has()` rules that restyle the whole document](https://github.com/h4ckf0r0day/obscura/issues/1403), and
several fixes are waiting for review. One for changes that only affect colours was [merged](https://github.com/h4ckf0r0day/obscura/pull/1951) after the version I tested. I repeated the growing-page test with the code from December 23, and the time still grew with the page in the same way.

One more thing the profile showed about my own test: Chrome can show a page's text while it's still loading. In one load of the saved NPR page, the text was there after 0.14 s in the headless shell and after 3.6 s in Obscura. If you
only care about when the whole page is done, compare the load events instead: on the 22 real sites that gap was smaller.

## Lighter: yes, but less than it looks

A freshly started Obscura needs 26 MB, against 402 MB for Chrome. That's 15x, and it's the kind of number that gets quoted. With five real pages open it was 521 MB
against 1,147 MB, so 2.2x less than Chrome and about a fifth less than the headless shell. The pages themselves take memory in any browser.

## Does it work?

Better than I expected from a project that started in April. I ran twelve small checks through Playwright. Eleven worked: clicking, forms, dropdowns, iframes, shadow DOM, cookies, blocking
requests, element positions, canvas, PDF and screenshots. Downloading a file didn't, which is a
[known issue](https://github.com/h4ckf0r0day/obscura/issues/1541).

Reading a page works better than drawing it. react.dev looks almost the same as in Chrome. GitHub doesn't:

![GitHub in Obscura on the left, with file names and dates printed over each other, and in Chrome on the right](/assets/github-obscura-vs-chrome.png)

*The same GitHub page in Obscura (left) and Chrome's headless shell (right).*

The file names are all in the HTML, so a program that reads the page is fine. An agent that looks at screenshots isn't.

## Can Claude use it?

Yes. I gave Claude (Sonnet 5.6) three jobs on practice websites, three times each, once with Obscura's MCP server and once with Playwright's, which ran Chrome:

| task | Obscura | Playwright + Chrome |
|---|---|---|
| find the cheapest book in a category | 3/3, 3 turns | 3/3, 3 turns |
| log in | 3/3, 4 turns | 3/3, 6 turns |
| search with two dependent dropdowns | 3/3, **16 turns** | 3/3, **8 turns** |

Every answer was right. The dropdown task took twice as many steps with Obscura: Claude reported that choosing an author didn't make the page load the list of
tags, so it had to find a way around it.

On the first two tasks the total time was about the same (6 to 9 seconds). The browser starts once per task, so saving half a
second there doesn't change much for a single agent.

## So what is it for?

I'd consider Obscura when:

- you start very many short, separate browser sessions, and memory or start-up time is what you pay for;
- the pages are simple, or your own;
- you want one small file on a small server, without installing Chrome.

I'd stay with Chrome, or rather with the headless shell you probably already have, when:

- you visit ordinary websites and care how long it takes;
- you or your agent need correct screenshots, or file downloads;
- one browser stays open and does the work.

And if you start a new full Chrome for every page today, keep it open first. That's the cheapest speed-up here: on my small page it went from
566 ms to 80 ms without changing the browser.

## Limits

One home connection on one day: 24 sites, three visits each, on a Raspberry Pi 5 with 4 GB of memory (local pages and memory also on a MacBook, with Chrome 159, and the Claude test only there). I tested one page at a time, not hundreds
in parallel, which is where low memory should matter most, and where both the project's and GoLogin's tests show its biggest wins. I used the default build and settings, without
its stealth mode. Chrome ran with `--password-store=basic`, as Playwright starts it. Obscura releases often, and this is version 0.2.9 from December 10, 2026.

The search for the cause ran mostly on the MacBook, with three to five saved pages, one profile each, and my own builds of Obscura 0.2.9 so that the profiler could show function names. Some of those pages are among the slowest for Obscura, so
don't read their ratios as typical.

I threw away the runs that broke: the browser connection dropped halfway, the laptop went to sleep, or Chrome hung on the Pi until I added that setting. The internet connection also failed for
a moment during the memory test, so I left out the rounds where a page didn't load. Claude helped me
write the test and run it.

## Sources

- [Obscura README](https://github.com/h4ckf0r0day/obscura/blob/508d54ebe01904df040f5952761a2c1b672dff4a/README.md) (commit from December 23, 2026) and [releases](https://github.com/h4ckf0r0day/obscura/releases)
- [Obscura's benchmark repository](https://github.com/h4ckf0r0day/obscura-benchmark/blob/2d7bc304fbb7ebefc44f770938192e3cede87dbd/README.md), including the 98-website test
- [GoLogin: Obscura Headless Browser Review](https://gologin.com/blog/obscura-review/) (November 12, 2026; a competitor)
- [An early outside test](https://github.com/h4ckf0r0day/obscura/issues/18) of version 0.1.0 (April 2026): page loads close to Chrome's, clearly less memory
- [Cloudflare: Introducing Kitesurf](https://blog.cloudflare.com/kitesurf/) (August 6, 2026)
- Issues about HTTP/2 ([1151](https://github.com/h4ckf0r0day/obscura/issues/1151)) and repeated style and layout ([1876](https://github.com/h4ckf0r0day/obscura/issues/1876), [2081](https://github.com/h4ckf0r0day/obscura/issues/2081), [1403](https://github.com/h4ckf0r0day/obscura/issues/1403), [1400](https://github.com/h4ckf0r0day/obscura/issues/1400))
- [Issue 1541: no download events](https://github.com/h4ckf0r0day/obscura/issues/1541)
- ["This AI Browser Is Nearly 10x Faster Than Chrome"](https://www.youtube.com/watch?v=-gWKazFyhuM) (YouTube Short, December 25, 2026)
- My test scripts and raw results: [_code/obscura-benchmark](https://github.com/pawelmhm/pawelmhm.github.io/tree/master/_code/obscura-benchmark)
