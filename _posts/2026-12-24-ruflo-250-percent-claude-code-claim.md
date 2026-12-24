---
layout: post
title: "I Tested Ruflo's 250% Claude Code Claim: It Used More, Not Less"
date: 2026-12-24 00:05:00
categories: ai claude-code llm fact-check
author: Paweł Miech
keywords: ruflo, ruflo review, claude-flow, ruflo claude code, claude code usage limits, claude code swarm, multi agent claude code
excerpt: "Ruflo's docs say it extends your Claude Code subscription by 250%. In my test it cost 1.4x as much as plain Claude Code, and 3.1x with a swarm. Here is what the docs get right and wrong."
---

A [TikTok](https://www.tiktok.com/@promptifexappofficial/video/7722112382725557517) says that with "Ruflow" your "Claude
usage stretches up to 250% further". The tool is [Ruflo](https://github.com/ruvnet/ruflo) (formerly claude-flow), an
open-source add-on for Claude Code with 85,000 GitHub stars. The number isn't the TikTok's invention: it comes from
Ruflo's own docs.

So I ran the same work with and without Ruflo, with Claude's help of course, and compared the results with what the docs
promise.

Short version: Ruflo is a real tool, and its swarm caught a bug that plain Claude Code missed. But it didn't stretch my
usage. It cost **1.4x as much** as plain Claude Code, and **3.1x as much** when I asked for a swarm. All versions
finished all the work.

*Video version: [Ruflo's 250% Claude Code Claim is misleading (YouTube Short)](https://www.youtube.com/shorts/nFMWTMRmtlk),
made before this test.*

## What Ruflo is

Ruflo is a layer on top of Claude Code, which still does the work. It adds agent descriptions, hook scripts, a memory
database, instructions in `CLAUDE.md`, and a server with extra tools. In my runs Claude Code started with 26 tools
without Ruflo and 498 with it.

The saving is supposed to come from routing: simple jobs go to a cheaper model, or to no model at all, and only hard
ones go to Opus.

## Where the 250% comes from

The [user guide](https://github.com/ruvnet/ruflo/blob/497369ce8b090225285708bc6aaa2e2f89926465/docs/USERGUIDE.md) says
"Extend your Claude Code subscription by 250%". Behind it is a table in a
[design document from January](https://github.com/ruvnet/ruflo/blob/497369ce8b090225285708bc6aaa2e2f89926465/v3/implementation/adrs/ADR-026-agent-booster-model-routing.md):
about 25 hours of Opus become "~63 hrs effective".

That is a calculation, not a measurement. It assumes that 25% of tasks need no AI, 50% go to Sonnet, only 25% stay on
Opus, that Opus uses 5x more quota than Sonnet, and that you would otherwise use Opus for everything. I found no usage
log behind it. Also, 2.5x as long is 150% further, not 250%.

## My test

I made a small Python app for booking rooms, with 12 tickets: 3 trivial, 6 medium and 3 hard, the same mix that Ruflo's
table assumes. Then I ran three versions, three times each, on Opus 5.6:

- **plain** Claude Code;
- **Ruflo**, full default install, same prompt;
- **Ruflo with a swarm**, same install, with the prompt "Use a ruflo swarm to work through all 12 tickets".

I used the command-line install (`npx ruflo init`), because Ruflo's README describes it as the full setup, for "Production
use", where "everything works as documented". The other route, picking single Claude Code plugins, gives you less, and I
didn't test it.

Every run started from a fresh install in a sandbox, and the order changed each round. I scored the results with 25
hidden tests.

| median of 3 runs | plain | Ruflo | Ruflo with a swarm |
|---|--:|--:|--:|
| cost at API prices | **$0.64** | **$0.90** | **$1.99** |
| lowest to highest | $0.62-0.65 | $0.87-0.93 | $1.80-2.29 |
| total tokens | 139,303 | 316,317 | 1,112,150 |
| my 5-hour limit used, per run | 1-2 points | 2-3 points | 6-7 points |
| time | 2.2 min | 2.8 min | 4.2 min |
| tickets done | 12/12 | 12/12 | 12/12 |

You can check this yourself: the tickets, hidden tests, run script and the code from all nine runs are
[on GitHub](https://github.com/pawelmhm/pawelmhm.github.io/tree/master/_code/ruflo-benchmark).

The cost ranges don't overlap. Tokens grow faster than cost because most of the extra tokens are the same context read
again, which is cheap per token but not free. The limit is shown in whole percentage points, so read that row as a rough
check. I paid nothing extra: it ran on my subscription.

I'm not the only one who got this. [Kiruban](https://blog.kiruban.fr/en/posts/spec-driven-development-tools-benchmark)
built a different app with an older Ruflo version, 3 runs with it and 3 without, and measured **2.44x the cost**.

## The router picked cheaper models. Opus did the work anyway

This was the most interesting part. In one swarm run Claude registered two helpers with Ruflo, and Ruflo's router
picked a model for each:

| helper | Ruflo's router picked | what really ran |
|---|---|---|
| tester | Haiku | Opus |
| reviewer | Sonnet | Opus |

Ruflo's tool only *registers* the helper. Claude Code starts the real one in a separate step, and Claude didn't pass
the model on. So the router's choice changed nothing.

Of the six helpers in my three swarm runs, one ran on a cheaper model. That time Claude chose Sonnet itself, and it was
for writing extra tests, so it added work instead of replacing Opus.

Without the word "swarm" in the prompt, Ruflo used no helpers at all in three runs. In one of them Claude explained:
"Small codebase, so I'll do this directly rather than with a swarm."

## How it picks an agent: a list of keywords

Ruflo also suggests an *agent* for every prompt you type. I expected something clever here, because the README promises
"Intelligent routing". The code is a list of words, and the first match wins. Its own comment says: "This is *not* a
learned model. It is a heuristic table."

You can try it without installing Ruflo or paying for anything:

```bash
git clone https://github.com/ruvnet/ruflo && cd ruflo && git checkout 497369ce
node .claude/helpers/router.cjs "Do not write tests, just explain how login works"
```

It suggests the **tester**, because the prompt contains the word "tests". A few more:

| prompt | suggested agent | matched word |
|---|---|---|
| "Do not write tests, just explain how login works" | tester | tests |
| "The latest build is slow" | coder | build |
| "Review this pull request" | reviewer | review |
| my benchmark prompt: "Work through all 12 tickets... Run the tests..." | tester | tests |

So for 12 coding tickets it suggests the tester, because I asked Claude to run the tests. The "60% confidence" it reports is a
fixed number for every match.

To be fair, this is only a suggestion that Claude can ignore, and keyword matching is fast and free. Ruflo also has a
second router that compares meaning first, which Claude can call as a tool. But Claude already reads the whole prompt,
and it knows what "do not write tests" means.

## How accurate are the docs?

I compared the [README](https://github.com/ruvnet/ruflo/blob/497369ce8b090225285708bc6aaa2e2f89926465/README.md) and user
guide for version 3.88.1 with my runs and with Ruflo's own repository:

| what the docs say | what I found |
|---|---|
| "Extend your Claude Code subscription by 250%" | It used more: 1.4x the cost, 3.1x with a swarm |
| "75% lower costs" | The same design document, also a calculation. My costs went up |
| "Automatically routes" to the cheapest model | It gives advice. Claude can ignore it, and did |
| "Reduces token usage 30-50%" | 2.3x and 8x the tokens |
| "Faster tasks via parallel swarm spawning" | The swarm took 1.9x as long |
| "Intelligent routing (89% accuracy)" | Ruflo's [own benchmark](https://github.com/ruvnet/ruflo/blob/497369ce8b090225285708bc6aaa2e2f89926465/v3/docs/adr/ADR-391-router-benchmark-gate.md) from September: the default setup of that second router picked the right *agent* for 25.7% of 113 prompts |
| Claude Code's memory is "session-only, no persistence" | Out of date. Claude Code [keeps notes between sessions](https://code.claude.com/docs/en/memory) without Ruflo |
| Swarms with separate testers and reviewers | True, and useful (see below) |

So the docs are right about what Ruflo contains, and wrong, at least for my task, about what it saves.

The strange thing is that Ruflo's
[14-chapter guide](https://github.com/ruvnet/ruflo/blob/497369ce8b090225285708bc6aaa2e2f89926465/docs/ruflo-explained.md)
gets it right. Chapter 12 is called "Cost: more agents are not automatically cheaper". It tells you to run the same task
with one agent and with a team, and to keep whichever gives the better result at the right cost. That is what I did.

## What you do get: more checking

The swarm wrote more tests (32 to 37 in the finished project, against 20 to 23), and its reviewers found real problems.
One example: if a name contains broken characters, the new export command crashes and destroys the previous export file.
All six solutions made without a swarm had this bug. So did my own. None of the three swarm solutions did.

It's a rare case, and I found it by reading the swarm's reports, so this check favours the swarm. But the pattern is
clear, and Kiruban saw the same: his reviewer agents also caught real bugs. If you want a second pair of eyes and accept
paying 2-3x for it, that's a fair reason to use Ruflo. "Your usage stretches further" is not.

## It also edits your global Claude settings

One thing to know before you install. I ran `ruflo init` in one project, and it added a block to `~/.claude/CLAUDE.md`,
the file Claude reads in **all** your projects. The first Claude session then added Ruflo's phrases to the "thinking"
spinner in `~/.claude/settings.json`. It didn't ask before either change, and I found neither in the README or the user
guide.

The changes themselves are harmless, and Ruflo prints a message about how to undo the spinner. The `CLAUDE.md` change was
[reported in May](https://github.com/ruvnet/ruflo/issues/1744). The maintainer added an option to skip it but kept it on
by default. To avoid both:

```bash
RUFLO_NO_AUTO_ENABLE=1 npx ruflo@latest init --no-global
export RUFLO_NO_AUTO_ENABLE=1   # also needed when you start Claude Code
```

## Limits

This is one small Python project. Plain Claude Code already finished everything, so my hidden tests couldn't show a
quality difference. A large project with independent parts could suit a swarm better. Every run started fresh, so I
didn't test whether Ruflo gets better as its memory fills up. Ruflo's no-AI edits are mostly for JavaScript and
TypeScript, so a Python project couldn't benefit from them. Ruflo also releases often: this is version 3.88.1 from
December 2026.

## Verdict: misleading

Ruflo is a real tool that buys you more review. But the 250% is a calculation from January, not a measurement, and in
both tests I know of the cost went up.

If you want your limits to last longer, use the setting Claude Code already has: type `/model sonnet` for easy work, or
[set a cheaper model](https://code.claude.com/docs/en/sub-agents) for a specific agent. Unlike the router's advice,
Claude Code applies that itself.
