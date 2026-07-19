---
title: "Anthropic"
type: entity
tags: [company, ai-lab, claude]
entity_type: org
entity_kind: company
homepage: "https://www.anthropic.com"
sources: ["2026-06-30T03-05-diffie-621df8-3a2d26a3", "f90a4eaa"]
last_updated: 2026-07-15
confidence: 0.6
lifecycle: reviewed
---

# Anthropic

AI safety company founded in 2021, creator of the Claude family of large language models, focused on building reliable, interpretable, and steerable AI systems. In the [[FounderTycoon]] sessions Anthropic appears as the external LLM provider: the game server calls the Anthropic Messages API (`api.anthropic.com`, key prefix `sk-ant-api03`, 108-char keys) for onboarding, quest extraction, moderation, and the f2f chat loop, and two separate outages traced back to Anthropic-side account state rather than game code.

## Key Facts

- AI safety company founded in 2021; creator of the Claude family of LLMs (e.g. [[ClaudeSonnet4]]).
- Provides the LLM backend for [[FounderTycoon]] via the Anthropic Messages API; the server reads an `ANTHROPIC_API_KEY` (108-char, `sk-ant-api03` prefix).
- A revoked/invalid `ANTHROPIC_API_KEY` returns `401 invalid x-api-key`, which surfaced as a flood of 500s across every LLM endpoint until a valid key was swapped in (verified HTTP 200).
- A depleted account returns `400 - credit balance is too low`; prod recovered on its own once the underlying account was topped up (no redeploy), proving the error was account-side, not a code bug.
- Key validity is verifiable by curling the Messages API directly (HTTP 200 = live and funded), independent of `.env` formatting.

## Sessions

- [[2026-06-30T03-05-diffie-621df8-3a2d26a3]] (2026-06-30) — a dead/revoked Anthropic API key caused a 401→500 flood across the Founder Tycoon LLM endpoints; fixed by restoring a valid key.
- [[f90a4eaa]] (2026-07-02) — Anthropic `credit balance too low` 400s in prod; traced to a stale, depleted key held by a long-running deploy, recovered when the old account was funded.

## Connections

- [[ClaudeSonnet4]] — flagship mid-tier model in the Claude family.
- [[FounderTycoon]] — game whose LLM endpoints depend on the Anthropic API.
- [[AnthropicService]] — wrapper class that reads `ANTHROPIC_API_KEY` and calls the Messages API.
- [[EnvironmentVariableStaleKey]] — failure pattern where a stale/depleted Anthropic key wins over the configured one.
