---
title: "Overview"
type: synthesis
sources: []
last_updated: "2026-04-25"
---

# Overview

This wiki is the seed corpus llmwiki itself ships with — a small, redacted
example set used by the [`Lint + build seeded wiki`](../.github/workflows/wiki-checks.yml)
CI gate to verify that lint and build still produce a valid site after every
change. The pages under `wiki/entities/` and `wiki/projects/` are deliberately
tiny synthetic examples; real users see their own data populated here once
`llmwiki sync` runs against their session history.

The wiki is structured per [[CRITICAL_FACTS]]: `raw/` is immutable, `wiki/`
is the LLM-maintained layer, and `site/` is the generated static HTML.

## Real corpus

The first real (non-demo) data ingested here is **[[dev-mobycoder]]** — 71
Claude Code sessions in which a swarm of autonomous [[GasCity]] pool-worker
agents built [[Mobycoder]], a cross-platform mobile code editor. Beyond the app
itself ([[Expo]] + [[Runestone]]/[[SoraEditor]] via [[CodeEditorModule]]), the
corpus is a detailed record of multi-agent [[AgentOrchestration]]: ephemeral
[[PoolWorker]] agents following the [[GUPP]] protocol, claiming work from a
[[Backlogd]] (`bd`) backlog, and racing/handing-off/deduping as they go.

## Connections

- [[CRITICAL_FACTS]] — hard rules about the three-layer model
- [[dev-mobycoder]] — first real ingested project (71 sessions)
- [[GasCity]] — the multi-agent system behind that corpus
- [[demo-blog-engine]] — example project page
- [[demo-todo-api]] — example project page
- [[demo-ml-pipeline]] — example project page
- [[llm-wiki]] — the meta project (this repo's own wiki)
