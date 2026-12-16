---
layout: post
title: "OmniRoute Review: 1.6B Free Tokens for Claude Code? Not Really"
date: 2026-12-15 19:00:00
categories: ai claude-code llm fact-check
author: Paweł Miech
keywords: omniroute, omniroute review, omniroute github, claude code free, claude code proxy, free llm api, ai gateway
excerpt: "Code audit of OmniRoute on GitHub: are 1.6 billion free AI tokens for Claude Code real? Inside its 117M free LLM API pools, avoid list, and OAuth stealth."
---

<div style="position: relative; padding-bottom: 56.25%; height: 0; overflow: hidden; max-width: 100%; margin: 1.5rem 0;">
  <iframe src="https://www.youtube.com/embed/bdkB6o4Z3co" title="Why OmniRoute's 1.6 Billion Free AI Tokens Claim Is Wrong" style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: 0;" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
</div>

*Video version: [Why OmniRoute's 1.6 Billion Free AI Tokens Claim Is Wrong (YouTube)](https://www.youtube.com/watch?v=bdkB6o4Z3co)*

Seven TikTok accounts (3.6 million combined views, in English and Spanish)[^tiktok] and forty YouTube videos[^youtube]
repeat almost the exact same pitch about [OmniRoute](https://github.com/cheaper-inference/OmniRoute): connect it to
Claude Code and it automatically switches between "over 300 free AI providers", giving you "up to 1.6 billion free
tokens every month".

I looked at OmniRoute's GitHub commit history, catalog files, and routing code to see where that 1.6 billion number
came from, and what you actually get if you install it.

Short version: OmniRoute is a real open-source project and the provider switching works. But "unlimited free Claude"
and "1.6 billion free tokens a month" are not real. OmniRoute's own documentation admitted the 1.6 billion figure was
wrong the day before the latest viral TikTok went up. The bigger story is what this says about software today: GitHub
has become an extension of TikTok, where viral, misleading clips turn into inflated star counts that outpace frameworks
like Django and Redis. Programming is getting TikTok-ified.

## What OmniRoute actually is

First, what's true. [OmniRoute](https://github.com/cheaper-inference/OmniRoute) is not vaporware. It is an
MIT-licensed, self-hosted AI gateway with over 94,000 GitHub stars (as of December 2026), created by Diego Souza and
now hosted under the Cheaper Inference GitHub organization (a paid discount AI API run by Keak AI, Inc., whose founder
said in November 2026 that it acquired OmniRoute). You run it locally, point a coding tool like Claude Code at one local
endpoint, and connect your own AI provider accounts behind it. When one provider hits a rate limit or runs out of
quota, OmniRoute switches your next request to another provider.

The first catch is simple: **it isn't Claude answering.** Claude Code stays as the app on your screen, while the model
doing the work is whatever free model responds (Gemini, GLM, Kimi, or MiniMax). The one route to real Claude models in
OmniRoute's catalog (`kiro`) is flagged `avoid` by OmniRoute itself in
[`freeTierCatalog.ts`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/config/freeTierCatalog.ts),
because Kiro's FAQ forbids third-party harnesses.

## Where the 1.6 billion number came from (and where it went)

I pulled the git history of OmniRoute's `README.md` to trace the headline number over time:

| Date | Commit | README headline |
|---|---|---|
| 2026-05-29 | [`f59f8daa`](https://github.com/cheaper-inference/OmniRoute/commit/f59f8daa) | *(no figure)* |
| 2026-06-14 | [`4ffc55cf`](https://github.com/cheaper-inference/OmniRoute/commit/4ffc55cf) | ~1.9B free tokens |
| 2026-07-01 | [`1085514c`](https://github.com/cheaper-inference/OmniRoute/commit/1085514c) | ~1.6B free tokens |
| 2026-08-15 | [`774127be`](https://github.com/cheaper-inference/OmniRoute/commit/774127be) | ~1.51B free tokens |
| 2026-09-15 | [`238cb1b0`](https://github.com/cheaper-inference/OmniRoute/commit/238cb1b0) | ~1.47B free tokens |
| 2026-10-10 | [`048d9e2f`](https://github.com/cheaper-inference/OmniRoute/commit/048d9e2f) | ~1.62B free tokens |
| 2026-11-24 | [`33a7e1bc`](https://github.com/cheaper-inference/OmniRoute/commit/33a7e1bc) | **`FREE_TIERS.md` correction: 1.62B "was wrong"** |
| 2026-11-27 | [`10b93b50`](https://github.com/cheaper-inference/OmniRoute/commit/10b93b50) | Headline moved to **~11.4B** (including ended offers), real figure moved to footnote |
| 2026-12-02 | [`68e83b72`](https://github.com/cheaper-inference/OmniRoute/commit/68e83b72) | ~11.4B headline / **~117M** real recurring figure |

On **November 24** (literally one day before @ai.with.andrew's 332k-view TikTok), commit
[`33a7e1bc`](https://github.com/cheaper-inference/OmniRoute/commit/33a7e1bc) added a "Correction, November 2026"
section to [`docs/reference/FREE_TIERS.md`](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/reference/FREE_TIERS.md):

> "Until this release, this page and the README said 1.62 billion free tokens a month. That was wrong. Four pools
> carried 93% of it, and all four had changed at the provider while our catalog stayed the same. The real figure today
> is ~117M free tokens a month."

Mistral alone accounted for **1 billion** of that 1.62 billion, from a console reading on September 2 that the project
admitted it "never checked again", even after Mistral's free mode stopped including API access. Sixteen providers kept
the free flag after their offers ended, and the promised two-week re-audit hadn't run since September 2.

Then came a strange twist. Just three days later, on November 27, commit
[`10b93b50`](https://github.com/cheaper-inference/OmniRoute/commit/10b93b50) ("headline the catalog row sum with an
asterisk and move the real figure to a footnote") put **~11.4 billion** in the README headline.

What does "summing every catalog row" mean in plain terms? Imagine a store that keeps a big table of every discount it
has ever listed: 98 old promotions from last year that have already expired, plus 2 active discounts you can use today.
If you add up every row in that table, you get a huge headline number, even though almost none of those offers exist
anymore. That is what happened here: according to OmniRoute's own generated
[`derived-facts.json`](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/reference/derived-facts.json),
**98.1%** of that 11.4 billion (`rowSumRetiredShare: 0.9808`) is offers that have already ended.

## What is actually inside the 117 million

Looking at [`open-sse/config/freeTierCatalog.ts`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/config/freeTierCatalog.ts),
the ~117M recurring monthly total splits into **~49M (42%)** from known providers and **~68M (58%)** from small
third-party gateways and resellers:

| Provider | Type | Monthly tokens | Notes |
|---|---|--:|---|
| Groq | Known provider | 24.0M | 8,000 tokens/min limit |
| api-airforce | Small gateway | 24.0M | 1 request/min, 1,000/day |
| Cloudflare Workers AI | Known provider | 22.7M | 10,000 Neurons/day (~$0.11) |
| xKiro | Small gateway | 15.0M | 500k/day |
| zylo-api | Small gateway | 6.0M | |
| requesty | Small gateway | 4.8M | |
| routeway | Small gateway | 4.8M | |
| gitlawb | Small gateway | 3.6M | |
| onomeo | Small gateway | 3.5M | |
| dgrid | Small gateway | 2.4M | |
| naga-ac | Small gateway | 2.4M | |
| bazaarlink | Small gateway | 1.4M | |
| **OpenRouter** | Known provider | **1.2M** | 50 requests/day |
| Cohere | Known provider | 0.8M | Trial key, no production use |
| SambaNova | Known provider | 0.5M | |
| Morph | Known provider | 0.2M | |

OpenRouter, the provider almost every OmniRoute tutorial sets up, accounts for **1.2 million tokens a month** (50
requests a day).

What about "over 300 free AI providers"? OmniRoute has 395 providers registered in total, but only **54** offer free
access: 48 require signing up and creating your own API key, 5 are keyless, and 1 needs a tool account. As OmniRoute's
own guide says, it does not give you an aggregate token budget. You sign up to every provider yourself.

## The `avoid` list: README vs. source code

In [`FREE_TIER_TOS`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/config/freeTierCatalog.ts),
OmniRoute flags 16 providers as `avoid` because their terms forbid automated querying or proxy routing. That includes
Duck.ai, Meta AI, T3 Chat, Blackbox, Google Antigravity's OAuth login, Kiro, Fireworks, FriendliAI, Modal, and NLP Cloud
(six of the eleven keyless providers are on this list).

OmniRoute's README says that providers marked `avoid` are excluded from automatic routing by default. In the routing
code (`virtualFactory.ts`, line 847), however, filtering only runs when `settings.excludeTosAvoid === true`:

```ts
// Separate, optional ToS guard - independent of economic safety on purpose.
const tosFilteredPool = filterTosAvoidCandidates(
  pool,
  settings.excludeTosAvoid === true
);
```

OmniRoute's own `STRICT_ZERO_COST.md` confirms that `excludeTosAvoid` defaults to `false` (noting that turning it on can
empty a deployment's remaining keyless pool), and `FREE_TIERS.md` calls the ToS flag "advisory, not a routing gate". If
you want `avoid` providers kept out of auto-routing, you have to flip that switch yourself on the Combos page.

## Free-tier limits vs. real coding tasks

Even on the best legitimate free tiers, coding agents hit rate limits fast. A typical short Claude Code task uses
**37,000 to 68,000 tokens** (around 6,500 to 11,000 tokens per request):

- **Groq free tier:** capped at 8,000 tokens per minute per model. A single heavy Claude Code turn can exceed a whole
  minute's allowance.
- **Cloudflare Workers AI:** 10,000 Neurons/day (around $0.11 of compute), and the strongest coding models are
  paid-only.

That matches what independent testers saw: Hyperautomation Labs hit a broken first build and a rate limit mid-task;
Zalewski found 8 of 17 OpenRouter models worked through OmniRoute; Pinggy got answers from 2 of 7 keyless providers.

Users raised the same problems in OmniRoute's own GitHub issues. Issue
[`#14238`](https://github.com/cheaper-inference/OmniRoute/issues/14238) called the "150+ free providers" and "~1.62B
tokens" headline misleading in practice because most free routes failed with zero keys configured. Issue
[`#15059`](https://github.com/cheaper-inference/OmniRoute/issues/15059) flagged the docs contradiction around
`ToS-avoid` providers being included in `auto` by default. Issues
[`#19223`](https://github.com/cheaper-inference/OmniRoute/issues/19223) and
[`#19266`](https://github.com/cheaper-inference/OmniRoute/issues/19266) reported accounts getting suspended when routing
OAuth sessions through OmniRoute.

## Under the hood: how OmniRoute impersonates Claude Code

Digging into OmniRoute's source code turns up one of the most technically interesting parts of the project: how it sits
in the middle of Claude Code traffic, and what it has to fake when you route through a Claude OAuth subscription.

Pointing Claude Code *at* OmniRoute is straightforward. Claude Code natively supports `ANTHROPIC_BASE_URL` and
`ANTHROPIC_AUTH_TOKEN` in `~/.claude/settings.json` (documented in OmniRoute's
[`CLAUDE-CODE-CONFIGURATION.md`](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/guides/CLAUDE-CODE-CONFIGURATION.md)),
so Claude Code sends its `/v1/messages` calls to `http://localhost:20128` instead of `api.anthropic.com`.

Going the other way (having OmniRoute talk *to* Anthropic using a Claude Pro/Max/Team OAuth token, `sk-ant-oat...`)
is a cat-and-mouse game. Anthropic's edge checks whether a request actually came from the official `claude-cli` binary.
When an OAuth connection is used, OmniRoute runs a "Claude Code stealth bundle" (documented in
[`docs/security/STEALTH_GUIDE.md`](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/security/STEALTH_GUIDE.md)
and [`docs/providers/CLAUDE_CODE.md`](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/providers/CLAUDE_CODE.md))
to reshape every outgoing request so it looks identical on the wire to the real CLI:

**1. Injected identity and billing header** ([`open-sse/executors/base.ts`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/executors/base.ts)):
Normal pay-per-token Anthropic API keys (`sk-ant-api...`) don't need this, but Claude Pro/Max/Team OAuth tokens
(`sk-ant-oat...`) are checked on Anthropic's side to verify they came from the official CLI. So OmniRoute prepends two
non-configurable blocks to the `system` prompt sent to Anthropic (even if the request actually came from Cursor,
Cline, or a custom agent) and remaps tool names to Claude Code's expected set:

```ts
const billingLine = `x-anthropic-billing-header: cc_version=${getClaudeCliBillingVersion()}; cc_entrypoint=cli; cch=00000;`;
const SENTINEL = "You are Claude Code, Anthropic's official CLI for Claude.";

stripClaudeSystemPrefixBlocks(sysBlocks, SENTINEL);
sysBlocks.unshift({ type: "text", text: billingLine }, { type: "text", text: SENTINEL });
tb.system = sysBlocks;
```

**2. A 3-character message fingerprint** ([`open-sse/services/claudeCodeFingerprint.ts`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/services/claudeCodeFingerprint.ts)):
it hashes a hardcoded salt plus characters at indices 4, 7, and 20 of your first user message and the CLI version to
produce the `cc_version` suffix:

```ts
const FINGERPRINT_SALT = "59cf53e54c78";

export function computeFingerprint(firstUserMessageText: string, version: string): string {
  const indices = [4, 7, 20];
  const chars = indices.map((i) => firstUserMessageText[i] || "0").join("");
  const input = `${FINGERPRINT_SALT}${chars}${version}`;
  const hash = createHash("sha256").update(input).digest("hex");
  return hash.slice(0, 3);
}
```

**3. Reimplementing Anthropic's Client Content Hash (`cch`)** ([`open-sse/services/claudeCodeCCH.ts`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/services/claudeCodeCCH.ts)):
the real Claude Code binary computes an `xxHash64` integrity token over the serialized request body in Bun/Zig.
OmniRoute reimplements it with `xxhash-wasm` using the seed extracted from loopback captures of Claude Code, empties
`"model"` values and strips numeric `"max_tokens"` before hashing, then patches the `cch=00000;` placeholder in the
billing header:

```ts
const CCH_SEED = 0x4d659218e32a3268n;

function hashView(body: string): string {
  return body
    .replace(/"model":"[^"]*"/g, '"model":""')
    .replace(/"max_tokens":\d+,|,?"max_tokens":\d+/g, "");
}

export async function computeCCH(bodyBytes: Uint8Array): Promise<string> {
  await ensureXxhash();
  const hash = xxhash64Fn!(bodyBytes, CCH_SEED);
  const masked = hash & 0xfffffn;
  return masked.toString(16).padStart(5, "0");
}
```

**4. Zero-width joiner obfuscation for rival client names** ([`open-sse/services/claudeCodeObfuscation.ts`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/services/claudeCodeObfuscation.ts)):
so a request originating from Cursor, Cline, or Aider doesn't trip an upstream string filter, OmniRoute inserts an
invisible Unicode zero-width joiner (`U+200D`) after the first character of competing tool names across `system`
blocks, `messages[].content`, and tool descriptions:

```ts
const ZWJ = "\u200d";

const DEFAULT_SENSITIVE_WORDS = [
  "opencode", "open-code", "cline", "roo-cline", "roo_cline",
  "cursor", "windsurf", "aider", "continue.dev", "copilot",
  "avante", "codecompanion",
];

function obfuscateWord(word: string): string {
  if (word.length <= 1) return word;
  // Insert ZWJ after first character
  return word[0] + ZWJ + word.slice(1);
}
```

**5. Header ordering and TLS fingerprinting** ([`open-sse/config/cliFingerprints.ts`](https://github.com/cheaper-inference/OmniRoute/blob/main/open-sse/config/cliFingerprints.ts)):
OmniRoute pins the exact case-sensitive HTTP header order and top-level JSON key order captured from `mitmproxy`
traces of `claude-cli` (Title-Case `X-Stainless-*` headers alphabetically, then lowercase `anthropic-*` headers),
scrubs inbound client headers, and uses `wreq-js` to impersonate browser/client TLS JA3/JA4 fingerprints.

All of this is remarkable engineering, and it also makes clear why routing a paid Claude subscription through a
third-party proxy is risky: the proxy is actively spoofing integrity tokens and mutating your prompts just to pass
upstream client checks, and any rotation on Anthropic's side can flag or break it overnight.

## How did a 10-month-old repo pass Django and Redis in GitHub stars?

One thing that surprised me while checking the repo was its star count. OmniRoute was created in February 2026 and
already sits at **94,268 stars** (December 15, 2026). Compare that with some of the most widely used open-source
projects on GitHub:

| Repository | Created | GitHub stars (Dec 2026) |
|---|---|--:|
| [OmniRoute](https://github.com/cheaper-inference/OmniRoute) | Feb 2026 | **94,268** |
| [Django](https://github.com/django/django) | Apr 2012 | 90,131 |
| [Redis](https://github.com/redis/redis) | Mar 2009 | 77,970 |
| [Flask](https://github.com/pallets/flask) | Apr 2010 | 73,559 |
| [LiteLLM](https://github.com/BerriAI/litellm) (established AI gateway) | Jul 2023 | 65,087 |

That does not mean more people run OmniRoute in production than Django, Redis, or LiteLLM. GitHub stars have become an
extension of TikTok: a bookmark button for viral clips, not a measure of production adoption. When seven TikTok accounts
(3.6M views) and 40 YouTube videos promise "1.6 billion free AI tokens", huge numbers of viewers click the repo and star
it to save for later, even if they never install it. A high star count in 2026 tells you a repo went viral, not that
the headline claim holds up.

## A few practical things to check before installing

If you do want to run OmniRoute locally, keep a few basics in mind:

- **Don't connect a paid Claude subscription:** users on GitHub have reported Claude Team and Max accounts getting
  banned after being connected to third-party proxies.
- **Change defaults and encrypt keys:** replace the default `CHANGEME` password and set `STORAGE_ENCRYPTION_KEY` so
  provider API keys aren't stored in plain text.
- **Prompt privacy:** free tiers (including Google's free Gemini tier) may log or train on prompts.

## Verdict: misleading

OmniRoute is a real open-source gateway. If you already juggle multiple API keys and want one local fallback endpoint,
it can be useful.

But "free unlimited Claude Code" and "1.6 billion free tokens a month" are not real, and OmniRoute's own docs said so
themselves.

Switches providers when one runs out? Yes. 1.6 billion free tokens of Claude? No.

---

[^tiktok]: TikTok videos repeating the "1.6 billion free tokens" script (3.6M combined views): [@migue.baena (1.5M)](https://www.tiktok.com/@migue.baena/video/7670919268216622358), [@nikothetech (924k)](https://www.tiktok.com/@nikothetech/video/7671890769665477918), [@ai.honeycove (527k)](https://www.tiktok.com/@ai.honeycove/video/7683640993203113229), [@ai.with.andrew, Nov (332k)](https://www.tiktok.com/@ai.with.andrew/video/7712249063785254165), [@forcceee_ (137k)](https://www.tiktok.com/@forcceee_/video/7699940220904492320), [@hackswithbanks4 (126k)](https://www.tiktok.com/@hackswithbanks4/video/7711928295486606600), [@ai.with.andrew, Jul (37k)](https://www.tiktok.com/@ai.with.andrew/video/7667730934585773319), [@kathrynpetrillo (14k)](https://www.tiktok.com/@kathrynpetrillo/video/7711814116255534358).
[^youtube]: Examples from the 40 YouTube videos with OmniRoute in the title: [Umair Alam Chaudhry (963k)](https://www.youtube.com/watch?v=l3WLKr56gQQ), [Alejavi Rivera (246k)](https://www.youtube.com/watch?v=q1hFEja170A), [Damian Malliaros (163k)](https://www.youtube.com/watch?v=A4ykehVQK9c), [Tech2AI (146k)](https://www.youtube.com/watch?v=UpzUAdn9ltA), [AI with Hassan (122k)](https://www.youtube.com/watch?v=Z-66nCBE7ew), [Vivek Mishra (54k)](https://www.youtube.com/watch?v=N7dZKXEYGjA), [Nathan Sebhastian, "1.62 Billion Tokens Every day" (52k)](https://www.youtube.com/watch?v=Fgqs4JLV2NI).
