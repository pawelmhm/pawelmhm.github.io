# Lightpanda vs Cloudflare Kitesurf vs Chromium benchmark kit

Scripts and raw JSONL results behind the blog post ["Lightpanda, Cloudflare Kitesurf, and Chromium on real websites"](https://pawelmiech.com/ai/browser/web-scraping/benchmark/2026/12/27/lightpanda-vs-kitesurf-vs-chrome.html).

## Files

- `browser_bench.mjs`: drives Lightpanda, Cloudflare Kitesurf, and Chromium over CDP with `playwright-core` (`cold`, `warm`, `memory`, `real`, `once` modes; contains all 24 URLs and target content selectors).
- `browser_summary.py`: computes medians, ranges, per-site ratios, and miss lists from a JSONL log.
- `browser_features.mjs`: runs the 13 Playwright feature checks (12 scored; WebGL excluded on headless ARM64 Pi without a GPU).
- `clean-real-pi.jsonl`: clean 24-site x 3-run log on a Raspberry Pi 5 (216 loads, 0 network errors).
- `results-pi.jsonl`: `cold` (10 runs), `warm` (20 runs), `memory` (3 runs), plus the earlier noisy `real` run kept for transparency.
- `features-pi.md`: output of `browser_features.mjs` on the Pi 5.

Added with the edit of 27/12/2026 (MacBook, Chrome `159.0.8154.113`, Lightpanda `1.0.11` macOS arm64):

- `lightpanda_css.sh`: starts Lightpanda with external stylesheets (or iframes) on, for `browser_bench.mjs` and `browser_features.mjs`; usage at the top.
- `stylesheets-mac.jsonl`: 24 sites x 3 runs: Lightpanda default, Lightpanda with stylesheets, Chrome.
- `features-mac.md`: the feature checks with iframes on.
- `block_fetch.mjs`: checks that Playwright can block a `fetch()` in Lightpanda on default settings.

## Versions tested

- Hardware: Raspberry Pi 5 (4 GB RAM, Debian 13 trixie arm64), Node.js `v20.19.2`, `playwright-core`
- Lightpanda `1.0.11` (`lightpanda-aarch64-linux`)
- Cloudflare Kitesurf (`ghcr.io/cloudflare/kitesurf:latest`, `linux/arm64` digest `sha256:a0c167df478d50d7b8170eb8c0eef71eed0c5e6347b38cf0209485e5492c04b6`, `workerd 2026-11-23`, `KITESURF_NATIVE_EVAL=1`, `KITESURF_ALLOW_PRIVATE_NETWORK=1`)
- Chromium `154.0.8037.92` (Debian 13 `/usr/bin/chromium`)

## Reproducing

```sh
mkdir -p /tmp/bench-pw && cd /tmp/bench-pw && npm init -y && npm i playwright-core
export LAB=/tmp/bench-pw
export LIGHTPANDA=/path/to/lightpanda
export KITESURF=/path/to/kitesurf-serve.sh
export CHROMIUM=/usr/bin/chromium

node browser_bench.mjs cold   --engines lightpanda,kitesurf,chromium --runs 10 --out results.jsonl
node browser_bench.mjs warm   --engines lightpanda,kitesurf,chromium --runs 20 --out results.jsonl
node browser_bench.mjs memory --engines lightpanda,kitesurf,chromium --runs 3  --out results.jsonl
node browser_bench.mjs real   --engines lightpanda,kitesurf,chromium --runs 3  --out real.jsonl
python3 browser_summary.py real.jsonl
node browser_features.mjs --engines lightpanda,kitesurf,chromium --shots /tmp/shots
```
