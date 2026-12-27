#!/bin/sh
# Lightpanda with external stylesheets on (`serve` skips them by default), as a second engine for browser_bench.mjs.
# It takes one argument, the port, so it fits that script's `kitesurf` slot:
#   LIGHTPANDA_BIN=<binary> LIGHTPANDA=<binary> KITESURF=$PWD/lightpanda_css.sh CHROMIUM=... LAB=... \
#     node browser_bench.mjs real --engines lightpanda,kitesurf,chromium --runs 3 --out real.jsonl
# then rename the engine: sed -i '' 's/"engine":"kitesurf"/"engine":"lightpanda+css"/' real.jsonl
export LIGHTPANDA_DISABLE_TELEMETRY=true
# LOAD="stylesheet iframe" turns on several (see `lightpanda serve --help`, --load-resources)
set -- --port "$1"; for r in ${LOAD:-stylesheet}; do set -- "$@" --load-resources "$r"; done
exec "$LIGHTPANDA_BIN" serve --host 127.0.0.1 --log-level error "$@"
