---
title: "Overview"
type: synthesis
tags: [overview, synthesis]
sources: []
last_updated: "2026-07-19"
---

# Overview

This wiki synthesises **318 Claude Code sessions across 43 projects**, almost all
driven by one backend software engineer, [[Charles Parker]] (`cdiddy77`). The work
clusters into a handful of long-running threads, connected by a consistent set of
tools, quality gates, and engineering doctrines. Most project slugs are opaque hashes
(worktree/agent scratch dirs), but they resolve to a small number of real products
below.

## Main threads

**MDpanel — medical-legal (QME) billing & reporting.** The single largest thread.
[[MDpanel]] is a two-repo product ([[mdpanel-backend]] Python/[[GraphQL]]/Postgres +
[[mdpanel-frontend]] React/TypeScript ops-portal) for QME reports, invoice
finalization, and DOCX export. The centerpiece initiative is the
[[CaseElementAspects]] refactor: replacing ~134 scattered `case_element_type` enum
comparisons with a declarative, SQL-queryable **aspect registry** (Reportable,
Appointmentable, RecordReview…), enforced at type-check time via `match` +
`assert_never` and a ratcheting grep-lint baseline. Other work: the MD-2087 Aspose
Word-export bug, the MD-2056 Proof-of-Service date reset, and steady PR-feedback and
review passes. Tickets live in [[Notion]] (MD-xxxx); every branch lands "pyright clean,
black formatted, tests green."

**Stemuli / platform-one — Founder Tycoon game analytics.** [[Stemuli]] is an
educational-game company whose flagship [[FounderTycoon]] (a Unity WebGL game) is
backed by the [[platform-one]] Python monorepo (SQLAlchemy 2.0 + Alembic, deployed on
[[Railway]]). Charles owns the analytics/telemetry engineering: a greenfield partitioned
`analytics_events` schema (Phase 0), a transactional-outbox `emit_event()` (Phase 1),
an async [[LLMAsJudge]] scoring worker draining a `FOR UPDATE SKIP LOCKED` Postgres
queue (Phase 2–3), and the [[Creation Loop]] whose single `spiral.conversation.completed`
event fans out into per-skill scoring jobs. Also here: the GAM-979 Clerk auth
migration and PR #935 ContextVar structured logging. Tickets in [[Linear]] (GAM-*),
design docs in [[Notion]].

**Gandalf AI pipeline on DGX Spark.** [[GandalfAiPipeline]] (`ai-pipeline`) is a FastAPI
model-serving pipeline being ported to run natively on the NVIDIA [[DGX Spark]] (GB10 /
Blackwell) as a federation node beside its GKE/A100 deployment. Work: the idempotent
`bootstrap_spark.sh` installer, a `gandalf-spark` systemd user service, pinned
[[vLLM]]/ComfyUI builds for sm_121, and a 35-task Notion board topologically sorted into
9 waves.

**Weirdfingers — agent fine-tuning.** [[Weirdfingers]] (`dev-weirdfingers`) is an AI
image/media app on Python/[[Poetry]] + [[Supabase]]. The recent thrust is distilling its
frontier-model agent calls (gpt-4o, o3-mini, funneled through one `llm.py` choke point)
down to self-hosted [[QLoRA]] fine-tunes served via [[vLLM]] on the Spark, with a
self-hosted LiteLLM proxy replacing the retiring OpenPipe for data capture.

**GasTown — multi-agent orchestration.** [[Gas Town]] is a Go-controller + LLM-agent
system (Mayor, [[Deacon]], Boot watchdog, dog workers) coordinating via a "beads" task
tracker. Its operating doctrine is the [[Propulsion Principle]]: an agent that finds
work on its hook executes immediately and keeps looping — no confirmation, no idling.
Several sessions are synthetic agent boot-context captures.

**llm-wiki** — this meta-project: the tooling that converts session transcripts into
this very knowledge base. It now runs as a [[MultiMachineHub]] — one machine mirrors
every computer's session store and runs the agentic `/wiki-sync` ingest on a [[Systemd]]
timer — after a round of hardening the user units against a silent PATH-inheritance trap.

**OpenShell / NemoClaw — NVIDIA agent sandboxing.** Newest substantial thread. [[OpenShell]]
is NVIDIA's Rust runtime that confines AI agents behind gateway-enforced
[[DenyByDefaultEgress]] and an asynchronous policy-proposal loop; [[NemoClaw]] packages it
for single-box local deployment on an [[NVIDIAGB10]]. Work so far is design and audit rather
than implementation: cataloguing OpenShell's 21 [[AgentSkills]], and a hackathon exercise
that fanned twelve subagents over twelve product pitches. That fan-out's real yield was an
audit — twelve independent readings of the source found the demo's assumed human-approval
gate does not exist, approval records carry no approver identity, and there is no rollback
command. Recurring patterns from this thread: [[PromptInjectionBoundary]] as a topology
guarantee, the [[ProductScopeGate]] as an escalation trigger, and
[[SecondhandClaimVerification]] before anything goes public.

**inno** — newest thread: [[Inno]] is a lean-startup customer-discovery monorepo
(Next.js + Firebase Functions + Python/Whisper FastAPI) bootstrapped into Claude Code
with a cold `/init` CLAUDE.md. Also new: an [[OpenSourceMentorship]] thread guiding
first-time [[Dagster]] contributor [[MariamSoliman]] through PR #34005.

## Recurring tools & practices

- **Quality gates:** [[Pyright]] + [[black]] + [[pytest]] are the near-universal
  definition-of-done across Python repos; [[SQLAlchemy]] + [[Alembic]] + [[PostgreSQL]]
  underpin every backend, [[GraphQL]] the MDpanel API layer.
- **Issue tracking:** [[Notion]] (MDpanel, Gandalf, Stemuli design docs) and [[Linear]]
  (platform-one GAM tickets); [[GitHubCLI]]/[[gh CLI]] and [[git]] worktrees for delivery.
- **Code review as a discipline:** [[CodeReview]] via `/review-pr` and parallel
  per-PR subagents produces graded, advisory verdicts (APPROVE / COMMENT /
  REQUEST_CHANGES) with blockers separated from nits — and Charles deliberately
  *recalibrates* over-eager subagent severity. Paired with an [[address-pr-feedback workflow]].
- **Claude Code Skills:** a growing family of composable [[ClaudeCodeSkills]]
  (`browse-workbench`, `create-notion-ticket`, `ngrok-webhook`…) with scoped
  `allowed-tools`, some shared byte-for-byte across repos.

## Notable decisions & doctrines

- **Typechecker-enforced exhaustiveness over runtime harnesses** — `match` +
  `assert_never` keyed by a single source of truth, so a new enum value is a compile
  error rather than a silent `False` (the design rationale behind [[CaseElementAspects]]).
- **Deterministic-first** — "the cheapest correct judge is no judge"; use an LLM only
  where there's genuinely no answer key ([[LLMAsJudge]] spiral-skills scoring).
- **Reproducibility triples** — every judged score stamps `judge_model` /
  `rubric_version` / `prompt_version`; rubrics are forward-only Alembic-seeded data.
- **Decouple research-grade paths from the request/gameplay path** — scoring runs on a
  standalone Railway worker off a Postgres queue so it scales independently.
- **Auth/validate before side-effects** — permission guards ahead of DB lookups; drop
  malformed client input (mis-timestamped WebGL events) rather than trust it.
- **Advisory review** — nothing is auto-posted to GitHub; reviews are compiled for the
  human to act on, and changes are left staged/uncommitted on worktree branches.

## Connections

- [[Charles Parker]] — the engineer behind essentially all sessions
- [[MDpanel]] / [[mdpanel-backend]] / [[CaseElementAspects]] — the medical-legal thread
- [[Stemuli]] / [[platform-one]] / [[FounderTycoon]] / [[LLMAsJudge]] / [[Creation Loop]] — the game-analytics thread
- [[GandalfAiPipeline]] / [[DGX Spark]] / [[vLLM]] — the model-serving thread
- [[Weirdfingers]] / [[QLoRA]] — the agent fine-tuning thread
- [[Gas Town]] / [[Deacon]] / [[Propulsion Principle]] — the multi-agent orchestration thread
- [[CodeReview]] / [[ClaudeCodeSkills]] — cross-cutting workflow practices
- [[Notion]] / [[Linear]] / [[Pyright]] / [[SQLAlchemy]] / [[GraphQL]] — the shared tool substrate
