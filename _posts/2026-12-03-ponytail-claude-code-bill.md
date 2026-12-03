---
layout: post
title: "Does Ponytail really cut your Claude Code bill in half? I tested it"
date: 2026-12-03 09:00:00
categories: ai claude-code llm benchmarks
author: Paweł Miech
keywords: ponytail claude code tokens cost benchmark
---

A [viral TikTok](https://www.tiktok.com/@ai.with.andrew/video/7712249063785254165) (251k views) says that
[Ponytail](https://github.com/DietrichGebert/ponytail), a Claude Code plugin with over 200,000 GitHub stars,
"cuts your token usage by over 50% without losing any accuracy at all".

Tokens are what you pay for, and what eats your usage limit. Half the tokens would mean half the bill. So I checked where the 50% comes from, read what other people measured, and ran Ponytail's own benchmark myself with Claude help of course.

Short version: Ponytail does make the AI write less, it looks useful, and it didn't break anything. But my cost went down 1-6%, not 50%. As it often happens useful things are hyped too much.

## What Ponytail is

Ponytail is not a compression layer or a proxy. It's a set of rules added to the prompt that tell the agent to write only the code the task needs. Its README (v4, the version shown in the TikTok) reports, against no plugin:

- lines of code: **-54%**
- tokens: -22%
- cost: -20%

So the "over 50%" is lines of code, while TikTok presenter claims this is tokens. Ponytail's own chart, the one blurred behind the "50%" in the video, shows
lines of code at 46% of the baseline and tokens at 78%. The current README (v5) says -45% *output* tokens and -26%
cost: closer, but output is only part of what you pay for (more on that below).

## What other people measured

I looked for independent tests and checked each one at its source. All numbers are cost, so they compare:

| who | runs | cost vs no plugin |
|---|---|--:|
| [JetBrains](https://blog.jetbrains.com/ai/2026/07/ponytail-skill-claude-tested) | 80 paired tasks | **-10.3%** |
| [Reddit, r/ClaudeAI](https://www.reddit.com/r/ClaudeAI/comments/1wz4677) | 24 runs each, Sonnet | **-6.5%** (tokens -0.4%) |
| [RepoSquare](https://reposquare.com/stop-claude-code-over-engineering) | 60 runs, Sonnet | **+29%** |
| [GitHub issue #121](https://github.com/DietrichGebert/ponytail/issues/121) | 1 task, 5 models | **+55%** on one model, -13% to +6% on the others |

Some saved a little, some paid more. Nobody got close to half.

## My test

I ran the author's own benchmark harness (Ponytail 5.3.3) on Claude Code with Sonnet 5.5, on my subscription:
4 of his tasks, with and without Ponytail, 2 runs each, in two setups:

- **his setup**: the shell disabled, as in his published benchmark;
- **normal use**: the shell on, the way most people run Claude Code.

48 runs in total, about $2 at API prices (not charged, it ran on the subscription). The harness has hidden checks
for each task (correct and safe); every run in every setup passed them.

All four tasks together, Ponytail against no plugin:

| | his setup (shell off) | normal use (shell on) |
|---|--:|--:|
| output tokens (what the AI writes) | **-38%** | **-34%** |
| total tokens | +11% | -7% |
| cost | **-6%** | **-1%** |
| hidden checks passed | 8/8 | 8/8 |

The AI really does write about a third less. But the bill barely moves.

## Why writing less doesn't halve the bill

Writing is a small part of an agent session. With no plugin, in normal use, the AI wrote 4,961 tokens out of
250,504: **about 2%**. The other 98% is the model reading: the system prompt, your files, tool results, and the
same context again on every turn.

Ponytail only shrinks the 2%. And it adds to the 98%: its rules are extra instructions the model reads every
session. On the smallest task this was a steady 4-5k extra tokens per run. Output tokens cost more than input
tokens, so cutting them still saves a little money, which is why cost went down slightly while total tokens
sometimes went up.

The big savings show up only when there's a lot of code to cut. On the one open-ended task ("build a todo app")
Ponytail cut lines by 54-67% and cost by 22-34%, depending on the setup. On precise tasks (a rename, a bug fix) there was
nothing to cut: the code was the same with and without it.

## Limits

This is a small test: 2 runs per setup, 4 short tasks, Sonnet only. One extra agent turn adds about 16k tokens,
so the total-token numbers per task are noisy, and the -1% is really "no change". The direction is consistent
though, and it matches the independent tests above.

## Verdict: misleading

Ponytail is a useful plugin: less code, nothing broke, and on open-ended tasks it can save real money. The
"50% fewer tokens" is a lines-of-code number. On your bill, expect a few percent.

Less code? Yes. Half the cost? No.
