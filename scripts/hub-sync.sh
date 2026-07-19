#!/usr/bin/env bash
#
# hub-sync.sh — the periodic "hub" pipeline for a multi-machine llmwiki.
#
# Runs on ONE machine (the hub) on a schedule (systemd timer / cron). It:
#   1. (optional) pulls other machines' session stores into raw-stores/
#   2. runs the RICH AGENTIC ingest via `claude -p "/wiki-sync"` — converts
#      new .jsonl -> raw/sessions/ AND generates wiki pages (sources,
#      entities, concepts, cross-links) per the CLAUDE.md Ingest Workflow.
#   3. rebuilds the whole site: build -> graph -> export all -> lint.
#
# The MCP server and `llmwiki serve` are long-running services — they read
# the same checkout live, so they always reflect the latest run. They are
# NOT started here (see integrations/systemd/llmwiki-serve.service).
#
# Config via env (all optional):
#   LLMWIKI_REPO         repo checkout dir            (default: this script's repo)
#   LLMWIKI_PULL         1=run hub-mirror-pull.sh     (default: 1, skip if using Syncthing)
#   LLMWIKI_AGENT        1=agentic ingest via claude  (default: 1; 0 = mechanical sync only)
#   LLMWIKI_CLAUDE_FLAGS flags for `claude -p`        (default below)
#   LLMWIKI_LOG          log file                     (default: <repo>/.hub-sync.log)
#
set -euo pipefail

# Resolve the repo root from this script's location unless overridden.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${LLMWIKI_REPO:-$(cd "$SCRIPT_DIR/.." && pwd)}"
LOG="${LLMWIKI_LOG:-$REPO/.hub-sync.log}"

# Unattended runs can't answer permission prompts, so bypass them. This is
# your own machine + your own data + your own repo. Tighten with an
# allowlist in .claude/settings.json if you prefer (see the guide).
# --max-budget-usd caps spend per run so a huge backlog can't surprise you.
CLAUDE_FLAGS="${LLMWIKI_CLAUDE_FLAGS:---permission-mode bypassPermissions --max-budget-usd 5}"

log() { printf '%s  %s\n' "$(date -Is)" "$*" | tee -a "$LOG" >&2; }

cd "$REPO"
log "hub-sync start (repo=$REPO)"

# ── 1. Bring remote machines' stores local (skip if you use Syncthing) ──
if [[ "${LLMWIKI_PULL:-1}" == "1" && -x "$REPO/scripts/hub-mirror-pull.sh" ]]; then
  log "mirror-pull: gathering remote session stores"
  "$REPO/scripts/hub-mirror-pull.sh" >>"$LOG" 2>&1 \
    || log "mirror-pull failed (continuing with whatever is already local)"
fi

# ── 2. Sync + rich agentic ingest ──────────────────────────────────────
DEGRADED=0
if [[ "${LLMWIKI_AGENT:-1}" == "1" ]]; then
  if command -v claude >/dev/null 2>&1; then
    log "agentic ingest: claude -p /wiki-sync $CLAUDE_FLAGS"
    # /wiki-sync internally runs `llmwiki sync`, then ingests every new
    # session into wiki/ (entities, concepts, [[wikilinks]], overview).
    claude -p "/wiki-sync" $CLAUDE_FLAGS >>"$LOG" 2>&1 \
      || log "agent ingest returned non-zero (continuing to rebuild)"
  else
    # Agentic ingest was requested but can't run. Don't fail silently:
    # do the mechanical sync so no sessions are lost, but exit non-zero at
    # the end so schedulers (systemd status, cron mail) surface it.
    DEGRADED=1
    log "WARNING: LLMWIKI_AGENT=1 but claude not on PATH ($PATH)"
    log "WARNING: falling back to mechanical sync — no entity/concept ingest. Set LLMWIKI_AGENT=0 if this is intentional."
    python3 -m llmwiki sync >>"$LOG" 2>&1
  fi
else
  log "mechanical sync only (LLMWIKI_AGENT=0)"
  python3 -m llmwiki sync >>"$LOG" 2>&1
fi

# ── 3. Rebuild site, graph, exports; lint ──────────────────────────────
log "rebuild: llmwiki all (build -> graph -> export all -> lint)"
python3 -m llmwiki all >>"$LOG" 2>&1

if [[ "$DEGRADED" == "1" ]]; then
  log "hub-sync complete (DEGRADED: agentic ingest skipped — claude not found)"
  exit 1
fi
log "hub-sync complete"
