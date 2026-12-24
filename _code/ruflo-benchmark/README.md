# Ruflo against plain Claude Code: the test kit

The tasks, hidden tests, run script and results behind the blog post "I Tested Ruflo's 250% Claude Code Claim: It Used More, Not Less".

- `start/`: the small Python app and its 12 tickets (`TICKETS.md`). This is what Claude Code gets.
- `hidden_test.py`: 25 tests, one group per ticket. Claude never sees them.
- `reference/`: our own solution, used to check the tests. It passes 12/12.
- `trial.sh`: runs the test. Its header explains every command.
- `summary.py`: makes the table. `results.txt` is its output for our nine runs.
- `solutions/`: the code each run produced (`1-plain` = round 1, plain Claude Code).
- `edge_checks.py`, `edge_checks.txt`: rare bugs that the swarm's reviewers reported, checked in every solution.
- `docs_check.py`, `docs_check.txt`: which model Ruflo's router picked for each helper, and which one really ran.

## Check our scores (free, no Claude needed)

    python3 hidden_test.py solutions/2-swarm
    python3 edge_checks.py reference solutions/*

## Run it yourself (uses your Claude plan: we used about $3.50 a round at API prices)

    bash trial.sh tools       # installs Ruflo 3.88.1 and Claude Code 2.1.357, about 1.5 GB
    bash trial.sh login
    bash trial.sh round 1     # plain, Ruflo, Ruflo with a swarm
    bash trial.sh summary
    bash trial.sh logout

Read `trial.sh` first. It installs third-party code and lets Claude Code run commands. On Linux that happens in a bubblewrap sandbox.
On a Mac there is no sandbox, only a separate home folder. We ran all nine runs on Linux.

## What to know about our runs

- Versions: Ruflo 3.88.1, Claude Code 2.1.357, model `claude-opus-5-6`, 23 December 2026. Three runs of each version.
- One change from Ruflo's default: its MCP server starts from the installed copy instead of through `npx`. Same version.
- One run was thrown out and repeated: the first Ruflo run waited minutes for a large `npx` download on a slow disk ($1.09, 10.6 minutes,
  12/12). `trial.sh tools` now downloads that package first.
- The first version of `hidden_test.py` wrongly failed one swarm run (10/12), because it counted old words inside the swarm's own tests.
  We fixed the test and scored the runs again.
- The full recordings aren't published, because they contain local paths and session details. `summary.py` and `docs_check.py` need
  recordings, so they only work on your own runs.
- Limits: one small Python project, which plain Claude Code already solves completely. It can't show a difference in quality on hard work.
