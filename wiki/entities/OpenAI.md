---
title: "OpenAI"
type: entity
tags: []
sources: ["2026-06-18T23-26-platform-one-f39ec6a9", "2026-07-03T16-06-dev-weirdfingers-3619fcb3", "2026-07-03T18-24-dev-weirdfingers-b27d9767", "2026-07-05T14-47-dev-weirdfingers-caa16af9"]
last_updated: 2026-07-15
---

# OpenAI

AI research and deployment company founded in 2015, creator of the GPT family of language models and the ChatGPT product (homepage: https://openai.com). Across these sessions OpenAI appears primarily as the incumbent commercial LLM provider whose models are consumed, judged, and gradually displaced: `gpt-4o` and `gpt-4o-mini` serve as production agents and as LLM-as-Judge scorers in the platform-one analytics pipeline, while the weirdfingers Agent Tuning initiative captures every OpenAI prompt→completion pair through a LiteLLM proxy and fine-tunes open models to reach near-parity with `gpt-4o` at zero marginal cost.

## Key Facts
- Founded in 2015; creator of the GPT family of language models and the ChatGPT product.
- `gpt-4o-mini` was chosen as the LLM-as-Judge model in the Founder Tycoon analytics pipeline because it is both cheap (every submission is judged, high-volume) and exact parity with the in-game analyzer.
- `gpt-4o` is the incumbent production agent model the weirdfingers Agent Tuning initiative aims to replace with QLoRA-fine-tuned open models; a tuned Qwen2.5-7B adapter reached a 46% blind win-rate versus gpt-4o.
- The OpenAI API rejects the `metadata` param unless `store=true`, so weirdfingers only attaches `prompt_id` when routing through the LiteLLM proxy; backend also fails open with a direct OpenAI retry when the proxy is unreachable.
- The weirdfingers inference capture proxy is a LiteLLM logging proxy that forwards every LLM call to OpenAI and persists it into `inference.captured_calls` in Supabase, replacing the retired OpenPipe hosted service.

## Sessions
- [[2026-06-18T23-26-platform-one-f39ec6a9]] (2026-06-18) — wired an LLM-as-Judge (Phase 3) using `gpt-4o-mini` at temperature 0 to re-score prompt sliders.
- [[2026-07-03T16-06-dev-weirdfingers-3619fcb3]] (2026-07-03) — built an LLM capture pipeline over OpenAI calls and trained a QLoRA adapter reaching 46% blind win-rate vs gpt-4o.
- [[2026-07-03T18-24-dev-weirdfingers-b27d9767]] (2026-07-03) — continued weirdfingers Agent Tuning work around the OpenAI-backed capture/inference pipeline.
- [[2026-07-05T14-47-dev-weirdfingers-caa16af9]] (2026-07-05) — added a local run script for the LiteLLM proxy that forwards calls to OpenAI and captures them.

## Connections
- [[GPT5]] — flagship 2026 multimodal model
- [[LiteLLM]] — proxy that forwards and captures OpenAI calls
- [[AgentTuning]] — initiative replacing gpt-4o agent calls with fine-tuned open models
- [[LLMAsJudge]] — pattern using gpt-4o-mini as the scoring judge
- [[Qwen2.5]] — open base model tuned to reach near-parity with gpt-4o
- [[WeirdFingers]] — project capturing and displacing OpenAI calls
- [[platform-one]] — project using gpt-4o-mini as its analytics judge
