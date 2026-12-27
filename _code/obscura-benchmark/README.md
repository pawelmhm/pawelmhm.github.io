# Obscura vs Chrome benchmark kit

Scripts and raw results behind the blog post ["Obscura starts 30x faster than Chrome but loads websites slower"](https://pawelmiech.com/ai/browser/web-scraping/benchmark/2026/12/27/obscura-vs-chrome-real-websites.html).

## Tested

- Obscura 0.2.9, default build with rendering, no stealth mode
- Raspberry Pi 5 (4 GB, Debian 13) with Chrome 161, and an M2 MacBook with Chrome 159; Chrome's headless shell on both
- The builds with HTTP/2 or without layout are my own, from the source of 0.2.9

## Scripts

| script | what it does |
|---|---|
| `obscura_bench.mjs` | cold start, browser kept open, 24 real websites, memory (all addresses and the content waited for are in it) |
| `obscura_summary.py` | tables from its results |
| `obscura_protocol_summary.py` | table for the HTTP/1.1 test |
| `obscura_features.mjs` | the twelve Playwright checks |
| `obscura_agent.py` | Claude with Obscura's MCP server, against Playwright's (uses your Claude account) |
| `obscura_cache.mjs` | profile folder and cache |
| `obscura_replay.mjs` | saves real pages and serves the same files to both browsers; also profiles |
| `obscura_stacks.py` | reads the stacks that `obscura_replay.mjs profile` records (macOS only) |
| `obscura_relayout.mjs` | one small change on a page of 250, 1,000 and 4,000 rows |
| `relayout.html` | a shorter version of that test: open it with `?rows=1000` and read the tab title |

## Run it

```sh
mkdir lab && cd lab && npm init -y && npm i playwright-core && cd ..
export LAB=$PWD/lab OBSCURA=/path/to/obscura CHROME=/path/to/chrome SHELL_BIN=/path/to/chrome-headless-shell

node obscura_bench.mjs cold   --runs 10 --out my.jsonl
node obscura_bench.mjs warm   --runs 20 --out my.jsonl
node obscura_bench.mjs memory --runs 3  --out my.jsonl
node obscura_bench.mjs real   --runs 3 --pause 3 --out my.jsonl
python3 obscura_summary.py my.jsonl
node obscura_bench.mjs real --engines headless-shell,headless-shell-h1,obscura --protocols --pause 3 --out http1.jsonl

node obscura_relayout.mjs
node obscura_replay.mjs record --store store --out record.jsonl
node obscura_replay.mjs run    --store store --out replay.jsonl --runs 5 --check load
```

For the last table in the post, build Obscura from source: `cargo build --release -p obscura-cli --bins --features render`, without `--features render` for "without layout", and with `http2` added to
reqwest's features in `Cargo.toml` for "with HTTP/2". Pass the other builds as `OBSCURA2`, `OBSCURA3` and `OBSCURA4`, and add `--http2 --rtt 40`.

## Results

`-pi` ran on the Raspberry Pi, `-mac` on the MacBook.

- `results-*.jsonl`, `summary-*.md`: the main test. `once-pi.jsonl`: ten websites, a new browser each time.
- `http1-pi.*`: the headless shell held to HTTP/1.1 (`headless-shell-h1`). `obscura2` is Obscura without layout. 23 of 144 visits failed here.
- `saved-pages-mac.jsonl`: three saved pages, five loads each. The two browsers were measured in separate runs.
- `saved-pages-first-run-mac.jsonl`: an earlier look at more pages, one load each. Not used in the post; CoinMarketCap varied a lot.
- `http2-and-layout-mac.jsonl`: `obscura2` has HTTP/2, `obscura3` no layout, `obscura4` both.
- `probe-mac.jsonl`: one element added, and everything redone. Where a page is in it twice, the first try didn't change the page properly in every browser; the post uses the second.
- `profile-mac.jsonl`, `relayout-mac.md`, `cache-mac.md`, `features-pi.md`, `agent-mac.*`: as in the post.
- `discarded/`: runs I threw away (the connection dropped, the laptop slept, a trial).

The saved pages themselves aren't here, because they belong to the websites. Neither are the recorded stacks behind Obscura's half of the profile.
