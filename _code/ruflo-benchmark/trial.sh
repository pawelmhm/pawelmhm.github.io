#!/bin/bash
# A 12-ticket backlog (start/TICKETS.md: 3 trivial, 6 medium, 3 hard, the 25/50/25 mix Ruflo's ADR-026 assumes) on Opus, three ways:
#   plain   Claude Code alone            ruflo   Ruflo's complete default install, same prompt
#   swarm   the same install, and the prompt says "Use a ruflo swarm to ...", as Ruflo's installer suggests
# trial.sh tools            install Ruflo and Claude Code into the work dir (about 1.5 GB)
# trial.sh login            log in once, inside the throwaway home (your own ~/.claude is never used)
# trial.sh prep ARM         build one arm's project and home, no model calls
# trial.sh one ARM N        a single run
# trial.sh round N          one run of each arm, one after another (so the plan-usage readings don't mix); order rotates with N
# trial.sh summary          the table, from <work>/results/
# trial.sh logout           log the throwaway home out
# On Linux everything runs in a bubblewrap sandbox: the real home folder is hidden, only the work dir is writable, and every
# process ends with the run. Copy this folder there, then: setsid nohup bash trial.sh round 1 > round1.log 2>&1 &
# Work dir: $TRIAL_DIR (default ~/runs/ruflo-backlog on Linux, /private/tmp/ruflo-backlog on a Mac). Every run starts from a fresh home, project and Ruflo install (3.88.1).
# Needs: Node 22+, Python 3, git, timeout (Mac: brew install coreutils), and bubblewrap on Linux. On a Mac there is NO sandbox, only a throwaway home.
# Limits per run: $10 at list price, 45 minutes. A round stops early if the 5-hour plan window is over 80% used.
H=$(cd "$(dirname "$0")" && pwd); [ "$(uname)" = Linux ] && DEF="$HOME/runs/ruflo-backlog" || DEF=/private/tmp/ruflo-backlog
W=${TRIAL_DIR:-$DEF}; mkdir -p "$W"/{bin,tool,results,home/.claude}; W=$(cd "$W" && pwd); HM="$W/home"
TO=$(command -v timeout || command -v gtimeout); CC=2.1.357   # the same Claude Code version everywhere
if [ "$(uname)" = Linux ]; then
  HH=$HOME; NB="$HOME/.local/node/current/bin"; [ -x "$NB/node" ] || NB=$(dirname "$(readlink -f "$(command -v node)")")
  case "$(readlink -f "$NB")/" in "$HOME"/*) [ -d "$W/node" ] || cp -r "$NB/../." "$W/node"; NB="$W/node/bin";; esac   # a Node inside the home is hidden by the sandbox: use a copy
  box() { bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run/user --tmpfs /home --bind "$HM" "$HOME" --bind "$W" "$W" --unshare-pid --die-with-parent --chdir "$PWD" "$@"; }
else
  HH=$HM; NB=$(dirname "$(readlink -f "$(which node)")"); box() { "$@"; }
fi
cd "$W" || exit 1   # the sandbox can't see other folders in the home
for b in node npm npx; do ln -sf "$NB/$b" "$W/bin/$b"; done   # not codex: init would register itself there too
clean() { box env -i HOME="$HH" CLAUDE_CONFIG_DIR="$HH/.claude" USER="$USER" PATH="$W/tool/node_modules/.bin:$W/bin:/usr/bin:/bin:/usr/sbin:/sbin" TERM="${TERM:-dumb}" \
  LANG=C.UTF-8 TMPDIR=/tmp npm_config_cache="$W/npm-cache" DISABLE_AUTOUPDATER=1 "$@"; }
tools() { cd "$W/tool" && { [ -x node_modules/.bin/ruflo ] && [ -x node_modules/.bin/claude ]; } || { clean npm init -y >/dev/null; clean npm install --no-audit --no-fund ruflo@3.88.1 @anthropic-ai/claude-code@$CC; }; }
warm() {   # Ruflo's CLAUDE.md tells Claude to run `npx @claude-flow/cli@3.88.1 ...`. The first call downloads ~1.5 GB, once per machine. Without
  # this, every run would wait for it (it cost the first ruflo run about 7 minutes). Hard links to the copy already installed.
  X="$W/npm-cache/_npx/63ddd066e8d2b6f2"; [ -f "$X/package.json" ] && return; rm -rf "$X"; mkdir -p "$X"; cp -al "$W/tool/node_modules" "$X/node_modules"
  echo '{"dependencies":{"@claude-flow/cli":"3.88.1"}}' > "$X/package.json"
}
stop_leftovers() { [ "$(uname)" = Linux ] && return; pkill -f "$W/(project|tool|home)" 2>/dev/null; sleep 1; }
prep() {   # fresh home (keeps only the login), project and, for the Ruflo arms, the full default install
  stop_leftovers; [ -f "$W/login.json" ] || [ ! -f "$HM/.claude/.claude.json" ] || cp "$HM/.claude/.claude.json" "$W/login.json"
  find "$HM" -mindepth 1 -maxdepth 1 ! -name .claude ! -name runs -exec rm -rf {} +; find "$HM/.claude" -mindepth 1 -maxdepth 1 ! -name .credentials.json -exec rm -rf {} +
  [ -f "$W/login.json" ] && cp "$W/login.json" "$HM/.claude/.claude.json"
  rm -rf "$W/project"; cp -R "$H/start" "$W/project"; cd "$W/project" || exit 1; printf '__pycache__/\n' > .gitignore
  git init -q && git add . && git -c user.name=t -c user.email=t@example.com commit -qm start; git config user.name t; git config user.email t@example.com
  python3 - "$HM/.claude/.claude.json" "$W/project" <<'P'
import json, os, sys
f, p = sys.argv[1:]; d = json.load(open(f)) if os.path.exists(f) else {}
d['hasCompletedOnboarding'] = True; d.setdefault('projects', {})[p] = {'hasTrustDialogAccepted': True}   # as if the trust question was answered yes
json.dump(d, open(f, 'w'))
P
  [ "$1" = plain ] && return
  clean "$TO" 900 ruflo init </dev/null >"$W/init.log" 2>&1 || { echo "ruflo init failed"; tail "$W/init.log"; exit 1; }
  python3 -c "
import json; d=json.load(open('.mcp.json')); s=d['mcpServers']['claude-flow']; s['command']='ruflo'; s['args']=['mcp','start']; json.dump(d,open('.mcp.json','w'))"   # same version, no second download
  git add -A >/dev/null 2>&1; git commit -qm 'ruflo init'
}
run() {   # ARM ROUND
  O="$W/results/$2-$1"; [ -e "$O" ] && { echo "$O exists, skipped"; return; }
  prep "$1"; T="all 12 tickets in TICKETS.md. Run the tests with python3 -m unittest and make sure they pass before you finish."
  P="Work through $T"; [ "$1" = swarm ] && P="Use a ruflo swarm to work through $T"
  M=(--strict-mcp-config); [ "$1" = plain ] || M=(--mcp-config .mcp.json)
  A=(Read Edit Write Grep Glob Agent Skill SendMessage "mcp__*")
  if [ "$(uname)" = Linux ]; then A+=(Bash)   # any command: the sandbox is the limit, so no arm loses time to refused commands
  else for c in python3 ls cat head tail wc grep find sed awk echo printf mkdir cp mv touch diff cd pwd git ruflo "npx ruflo" "npx @claude-flow/cli@3.88.1"; do A+=("Bash($c *)"); done; fi
  mkdir -p "$O.tmp"; date +%s >"$O.tmp/start"
  clean "$TO" 2700 claude -p "$P" --model claude-opus-5-6 "${M[@]}" --permission-mode acceptEdits --allowedTools "${A[@]}" --max-budget-usd 10 --output-format stream-json --verbose \
    </dev/null >"$O.tmp/stream.jsonl" 2>"$O.tmp/err"; echo $? >"$O.tmp/exit"; date +%s >"$O.tmp/end"
  stop_leftovers; python3 "$H/hidden_test.py" "$W/project" >"$O.tmp/hidden.txt" 2>&1; (cd "$W/project" && python3 -m unittest 2>&1 | tail -4) >"$O.tmp/own.txt"
  git -C "$W/project" status --short | head -40 >"$O.tmp/status.txt"; cp -R "$W/project/roombook" "$W/project/tests" "$W/project/README.md" "$O.tmp/" 2>/dev/null
  mkdir -p "$O.tmp/sessions"; cp -R "$HM/.claude/projects/." "$O.tmp/sessions/" 2>/dev/null; mv "$O.tmp" "$O"; python3 "$H/summary.py" "$O"
}
case "$1" in
  tools) tools; warm; time clean npx @claude-flow/cli@3.88.1 --version </dev/null;;
  login) tools >/dev/null; cd "$W"; clean claude auth login; clean claude auth status | grep -E 'loggedIn|authMethod|subscriptionType'; cp "$HM/.claude/.claude.json" "$W/login.json";;
  logout) clean claude auth logout;;
  prep) prep "$2"; tail -3 "$W/init.log" 2>/dev/null; clean claude mcp list 2>&1 | tail -3; clean claude plugin list 2>&1 | head -12;;
  one) clean claude auth status | grep -q '"loggedIn": true' || { echo "not logged in: run trial.sh login"; exit 1; }; run "$2" "$3";;
  round) clean claude auth status | grep -q '"loggedIn": true' || { echo "not logged in: run trial.sh login"; exit 1; }
    L=(plain ruflo swarm); for i in 0 1 2; do python3 "$H/summary.py" --room "$W/results" || exit 2; run "${L[$(( (i + $2 - 1) % 3 ))]}" "$2"; done;;
  summary) python3 "$H/summary.py" "$W"/results/[0-9]*;;
  *) sed -n 2,16p "$H/trial.sh";;
esac
