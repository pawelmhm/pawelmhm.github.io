---
layout: post
title: "Claude Code sends the same device ID across different API keys"
date: 2026-12-29
categories: ai claude-code
author: Paweł Miech
excerpt: "A Claude Code privacy test on one Mac found the same 64-character device ID sent across two different API keys, even with nonessential traffic disabled. Here’s how to check yours."
---

Claude Code sends a persistent 64-character `device_id` on every model request, even with nonessential traffic disabled and across two different API keys. It comes from a local `userID` saved in your config directory on disk, not your hardware, and you can verify it on your own machine in a few seconds without sending a real request.

This week’s [Hacker News thread](https://news.ycombinator.com/item?id=51093851) focused on device checks in Claude Desktop, so I pointed Claude Code (`2.1.358`) at a local HTTP server on my Mac to see what the CLI puts on the wire. Here, a "profile" means a separate `HOME` / `CLAUDE_CONFIG_DIR` config directory (where `.claude.json` lives). Across three launches, two runs sharing the same config directory with **different API keys** sent the exact same `device_id`; a third run with a **fresh config directory and the first API key** sent a different one. In all three runs, that ID matched `userID` in `.claude.json` character for character. ([Test script and results](https://github.com/pawelmhm/pawelmhm.github.io/tree/master/_code/claude-code-device-id))

| Claude Code 2.1.358 | Config directory | API key | Device ID in request | Session ID vs. previous launch |
|---|---|---|---|---|
| First launch | Dir 1 | Key 1 | ID A | First observation |
| Second launch | Dir 1 | Key 2 | ID A | Changed |
| Third launch | Dir 2 | Key 1 | ID B | Changed |

ID A and ID B stand for the two observed 64-hex-digit device IDs. The practical takeaway: if you switch between two API keys (for example personal and work keys, or a third-party gateway) without changing `CLAUDE_CONFIG_DIR`, every request still carries the same `device_id`. It is not tied to your API key or to hardware (a fresh config directory changed it on the same Mac), and disabling nonessential traffic does not remove it because it rides inside the model request itself.

## What Claude Code sends with a model request

I started looking after reading the code for OmniRoute. Its “message fingerprint” depends on the text of the first user message and the client version. That made me curious about a different question. If I sent exactly the same message twice from Claude Code, what could the recipient use to tell that the two sessions came from the same profile? [My earlier OmniRoute code review]({% post_url 2026-12-15-omniroute-1-6-billion-free-tokens %})

To see what the CLI sends, I pointed its API base URL at a small HTTP server listening on my Mac. I gave the CLI two dummy API keys (`dummy-local-key-1` and `dummy-local-key-2`), started it in temporary directories, and set `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`. The receiver read the first `POST /v1/messages` body and returned HTTP 400. That was enough to inspect the request. There was no model response or inference charge.

The interesting field was `metadata.user_id`. Its value was itself a JSON-encoded string, with this redacted shape when decoded:

```json
{
  "device_id": "<64-hex-chars>",
  "account_uuid": "",
  "session_id": "<per-session-id>",
  "cc_entrypoint": "<entrypoint>"
}
```

The device ID was present even with nonessential traffic disabled because the CLI attached it to the model request itself. A receiver or gateway seeing those requests can group sessions by `device_id` across API key switches without reading the prompt.

## Where the device ID comes from

In each temporary profile, `userID` in the config file and `device_id` in the request matched character for character. Both were 64 lowercase hexadecimal digits. A new profile on the same Mac yielded a new value with the same format.

An independent analysis by `wtfwhs` traces the generator in Claude Code **2.1.169**, a June 2026 build. The function first checks the config for a saved `userID`. If it needs one, it requests 32 random bytes, encodes them as 64 hexadecimal digits, and saves the result. The request builder calls that function to fill `device_id`. In that build, the digits come from a random draw. No hardware serial number is an input to the routine shown. [Version-specific code analysis](https://github.com/wtfwhs/tengu-decoded/blob/main/versions/2.1.169/device-fingerprinting.md)

Anthropic also describes the saved monitoring ID as randomly generated on first run. My test on **2.1.358** verifies the exact match between the saved value and the request, and the change in value with a fresh profile. It leaves open whether the newer binary uses the same generation routine. [Anthropic’s monitoring reference](https://code.claude.com/docs/en/monitoring-usage#standard-attributes)

There is also a machine identifier with a very similar name. In Claude Code’s optional OpenTelemetry export, an administrator can enable `host.id`. On macOS that reads the operating system’s `IOPlatformUUID`. Host reporting is off by default. In our model-request test the physical Mac stayed the same while the device ID changed. [How Claude Code identifies a host in OpenTelemetry](https://code.claude.com/docs/en/monitoring-usage#identify-the-machine-a-session-ran-on)

## What earlier traffic captures found

Other researchers have documented pieces of this behavior across earlier builds:

* **Speedscale (Dec 2025, Claude Code 2.0.75):** Matt LeRay's proxy capture showed a user ID recurring alongside separate account, organization, and session IDs in analytics events (separate from the `/v1/messages` body). [LeRay’s traffic capture](https://speedscale.com/blog/peeking-under-the-hood-with-claude-code/)
* **CASS project:** Proxyman captures documented `metadata.user_id` as a single string with labeled segments rather than JSON; CASS does not pin a CLI version, so the transition date to JSON-inside-a-string is unclear. [CASS data model](https://github.com/tmc/cc/blob/main/cass/DATAMODEL.md)
* **LiteLoaderCC:** Independently reports the same mapping from config `userID` to request `device_id` and observes 64-digit device IDs in live **2.1.358** event logs. The script below turns that into a local comparison anyone can rerun without signing in. [LiteLoaderCC report](https://github.com/LiteLoaderCC/claude-risk-control-report)

## Why the device ID matters for privacy

Anthropic gives one reason in its Messages API reference. It describes `metadata.user_id` as an opaque identifier for the user associated with a request and says it may use the field to help detect abuse. A session ID can connect requests within one conversation. A stable profile ID lets the recipient connect activity across conversations, even when the account UUID field is empty. [Messages API reference](https://platform.claude.com/docs/en/api/messages/create)

That’s the distinction I’d draw between identifying a profile and fingerprinting a person. I observed the former. The receiver in this experiment was mine, so the capture tells us nothing about how long Anthropic retains the field, whether a particular enforcement decision uses it, or whether Anthropic links accounts across fresh profiles. A subscription login is also outside this test.

## See it on your own machine

For a default profile on macOS or Linux, this prints just the saved ID. If you set `CLAUDE_CONFIG_DIR`, it reads the config there. Treat the output as a persistent identifier if you share terminal screenshots.

```sh
jq -er '.userID | strings | select(length > 0)' "${CLAUDE_CONFIG_DIR:-$HOME}/.claude.json"
```

To check what actually leaves the CLI, run the receiver with Python 3 and Claude Code installed. From a checkout of the [test kit](https://github.com/pawelmhm/pawelmhm.github.io/tree/master/_code/claude-code-device-id):

```sh
python3 claude_request_ids.py --output my-result.json
cat my-result.json
```

Look at `config_checks` first. A filename under `matching_config_files` means the saved ID matched the transmitted one exactly. Then look under `metadata.user_id.device_id`. On my run, `same_profile_different_key_equal` was true and `fresh_profile_same_key_equal` was false. Those two comparisons let you check the finding on your version without sharing your ID or signing in.
