---
title: "Multi-machine hub: one wiki from every computer"
type: guide
---

# Multi-machine hub

Aggregate Claude Code (and Codex) sessions from **all your computers** into one
llmwiki, refresh it on a schedule, and expose the whole corpus over MCP.

One machine is the **hub**. Every other machine's session store is mirrored onto
it; the hub runs the pipeline and hosts the site + MCP server.

```
  laptop-a  ~/.claude/projects ─┐
  desktop   ~/.claude/projects ─┼─►  file-sync  ─►  HUB
  work-mac  ~/.claude/projects ─┘  (Syncthing/rsync)  ~/llmwiki-stores/<machine>/projects
                                                              │
                        adapters.claude_code.roots ──────────┘
                                                              │
              timer ─► hub-sync.sh:  mirror ─► /wiki-sync (agentic) ─► llmwiki all
                                                              │
                             llmwiki serve  +  MCP server  ◄──┘  (always-on, read live)
```

Everything below assumes the hub already has llmwiki installed (`./setup.sh`)
and Claude Code authenticated.

---

## 1. Get every machine's sessions onto the hub

Pick **one** of these. Both land files at `~/llmwiki-stores/<machine>/projects`,
which is what step 2 points the adapter at.

### Option A — Syncthing (best for laptops that roam)

No inbound SSH needed; each machine pushes changes peer-to-peer.

1. Install [Syncthing](https://syncthing.net/) on the hub and each machine.
2. On each machine, share the folder `~/.claude/projects`.
3. On the hub, accept each share and point its local path at
   `~/llmwiki-stores/<machine>/projects` (a distinct folder per machine).
4. Set each shared folder to **Send Only** on the source and **Receive Only**
   on the hub, so the hub never writes back to your live session stores.

### Option B — rsync over SSH (best when the hub can reach the others)

Use the bundled puller. Requires SSH key auth from the hub to each machine.

```bash
cp hub-mirrors.conf.example hub-mirrors.conf
$EDITOR hub-mirrors.conf        # one line per machine: <label> <rsync-source>
./scripts/hub-mirror-pull.sh    # pulls into ~/llmwiki-stores/<label>/projects
```

`hub-mirrors.conf` is gitignored. `hub-sync.sh` runs this automatically each
cycle (set `LLMWIKI_PULL=0` to disable if you chose Syncthing).

> **Codex too?** Same idea — mirror `~/.codex/sessions` to
> `~/llmwiki-stores/<machine>/codex/sessions` and add a `codex_cli.roots` block.

---

## 2. Tell the hub about every store

The Claude Code adapter reads a list of `roots` from config, so it can walk your
local store **and** every mirror. Put machine-specific paths in a gitignored
`./config.json` (it overlays the shipped `examples/sessions_config.json`):

```bash
cp config.json.example config.json
$EDITOR config.json
```

```jsonc
{
  "adapters": {
    "claude_code": {
      "roots": [
        "~/.claude/projects",                    // the hub's own sessions
        "~/llmwiki-stores/laptop-a/projects",    // mirrors from step 1
        "~/llmwiki-stores/desktop/projects",
        "~/llmwiki-stores/work-mac/projects"
      ]
    }
  }
}
```

Verify discovery sees everything before scheduling anything — `--status` prints
a `discovered` count per adapter without converting a thing:

```bash
python3 -m llmwiki sync --status     # per-adapter counters, writes nothing
```

> Same-named projects on two machines (identical `-Users-…` folder names)
> intentionally **merge** into one project — sessions stay distinct by
> timestamp + id. That's usually what you want across your own machines.

---

## 3. Ingest richly, on a schedule

`hub-sync.sh` runs the whole cycle: **mirror → agentic `/wiki-sync` → `llmwiki all`**.
The `/wiki-sync` step runs Claude Code **headlessly** (`claude -p`) so you get the
full [Ingest Workflow](../../CLAUDE.md) — sources, entities, concepts, `[[wikilinks]]`,
overview — not just mechanical conversion.

Run it once by hand first:

```bash
./scripts/hub-sync.sh          # watch it; then tail -f .hub-sync.log
```

Then schedule it. On Linux, use the bundled **systemd user units**
(see [`integrations/systemd/`](../../integrations/systemd/README.md)):

```bash
cp integrations/systemd/llmwiki-*.{service,timer} ~/.config/systemd/user/
sed -i "s#%h/dev/llm-wiki#$PWD#g" ~/.config/systemd/user/llmwiki-*.service
systemctl --user daemon-reload
systemctl --user enable --now llmwiki-hub.timer      # default: every 6h
sudo loginctl enable-linger "$USER"                  # run while logged out
```

> **Heads-up:** systemd user units run with a minimal `PATH` — if `claude` or
> your python lives outside `/usr/bin` (pyenv, venv, `~/.local/bin`), see
> *Troubleshoot* in the [systemd README](../../integrations/systemd/README.md).

**cron** equivalent:

```cron
0 */6 * * *  cd $HOME/dev/llm-wiki && ./scripts/hub-sync.sh >> .hub-sync.log 2>&1
```

**macOS** (launchd) and **Windows** (Task Scheduler) run `scripts/hub-sync.sh`
the same way — schedule the script; the logic is identical.

### Unattended permissions

A scheduled agent can't answer permission prompts, so `hub-sync.sh` passes
`--permission-mode bypassPermissions` (your machine, your data, your repo).
Prefer a tighter allowlist? Set the tools in `.claude/settings.json` and change
`LLMWIKI_CLAUDE_FLAGS`. `--max-budget-usd 5` caps spend per run.

### Prefer no Claude usage at runtime?

Set `LLMWIKI_AGENT=0` for **mechanical-only** sync (fast, free, but no
entity/concept graph), or switch to **[API mode](../modes/api/)**
(`synthesis.backend`) and run `llmwiki all --with-synth` — fully headless
source-page synthesis via the Anthropic API. See [Pick your mode](../modes/index.md).

---

## 4. Expose the corpus over MCP

The MCP server ships with llmwiki — 12 read/query tools (`wiki_query`,
`wiki_search`, `wiki_read_page`, `wiki_entity_search`, `wiki_dashboard`, …) over
stdio. It reads the checkout live, so it always reflects the latest hub run.

Register it with Claude Code (or any MCP client):

```bash
claude mcp add llmwiki -- python3 -m llmwiki.mcp
claude mcp list                     # confirm it's connected
```

Now any Claude session can query your entire cross-machine history:
*"search my wiki for how I set up the Postgres migration"* → `wiki_query`.

> Paths are resolved from the package location, not the caller's cwd, so the
> server works from anywhere `python3 -m llmwiki.mcp` can import llmwiki.

---

## 5. Browse it

`llmwiki-serve.service` (step 3 install) keeps the site at
<http://127.0.0.1:8765>. Bind beyond localhost only behind a trusted LAN or a
reverse proxy — the site is your (redacted) history.

> Already in VS Code over Remote-SSH? You can skip the server entirely: the
> wiki is plain markdown with `[[wikilinks]]`, so a markdown-preview or wiki
> extension (e.g. Foam) renders it in-editor with no port to forward.

---

## 6. Watch it run — logs & what "healthy" looks like

Each cycle appends to two places:

```bash
tail -f .hub-sync.log                              # the script's own log
journalctl --user -u llmwiki-hub.service -f        # same run, via systemd
systemctl --user list-timers llmwiki-hub.timer     # when does it next fire?
systemctl --user start llmwiki-hub.service          # run one cycle right now
```

`.hub-sync.log` is the primary log — every phase writes an ISO-timestamped
line. One healthy cycle runs **start → mirror-pull → sync/ingest → rebuild →
complete**:

```
2026-… hub-sync start (repo=/home/you/dev/llm-wiki)
2026-… mirror-pull: gathering remote session stores
2026-… agentic ingest: claude -p /wiki-sync --permission-mode bypassPermissions --max-budget-usd 5
2026-… rebuild: llmwiki all (build -> graph -> export all -> lint)
2026-… hub-sync complete                    ← the line you want to see
```

`hub-sync complete` (no `DEGRADED`) on the last line = the run finished. For a
quick health check without reading the log, ask the pipeline itself:

```bash
python3 -m llmwiki sync --status        # last-sync time + per-adapter counters + quarantine
```

### Healthy **sync** (mechanical convert)

Each sync ends with one summary line — this is the number to eyeball:

```
summary: 19 converted, 1095 unchanged, 3 live, 0 filtered, 0 ignored, 0 errors
```

- **converted** — new/changed `.jsonl` turned into `raw/sessions/*.md`. Big on
  the first run (hundreds), then small (single digits) each cycle. `0` just
  means nothing new since last time — normal.
- **unchanged** — already converted, skipped. Grows monotonically.
- **live** — sessions <60 min old, deliberately skipped until they settle.
- **errors** — usually **not** real errors: the `raw/` immutability guard
  refusing to overwrite an existing file. Those sources land in
  `.llmwiki-quarantine.json` (visible in `--status` as *Quarantined sources*)
  so nothing is lost — inspect it if the count climbs unexpectedly.

### Healthy **agentic ingest** (`/wiki-sync` via `claude -p`)

The agent streams a structured report into the log, ending with
`/wiki-sync complete. ✅`. A healthy report has these sections:

```
/wiki-sync complete. ✅
## Sync            — N sessions converted (M unchanged, K live skipped)
## Ingested        — new wiki/sources/*.md pages, grouped by project
## Refreshed       — existing pages updated to extended transcripts
## Wiki maintenance — new entities/concepts, index.md counts bumped, overview.md refreshed
## Contradictions flagged — conflicting claims preserved on both pages (expected, not a bug)
## Pending syntheses — usually "none"
```

Good signs: `index.md` counts go **up** (`Sources 305→317`, …), new entities /
concepts are named, and any conflicts show up under **Contradictions flagged**
rather than being silently overwritten. A quiet cycle (nothing new to convert)
legitimately produces a short report with 0 new pages — that's fine.

### Signals that look scary but usually aren't

| In the log | Means | Action |
|---|---|---|
| `N errors` in the sync summary | `raw/` immutability guard skipped already-converted files | none — check `.llmwiki-quarantine.json` only if it grows |
| `WARNING: <machine> unreachable or rsync failed — skipping` | one source machine was off/asleep | none — it retries next cycle; the rest still sync |
| `mirror-pull failed (continuing…)` | *every* mirror was unreachable | check SSH/network only if it persists across cycles |
| lint `warnings` (broken `[[wikilink]]`, orphan page) | cross-links to not-yet-created pages, or singleton pages | cosmetic; `/wiki-lint` cleans them up |

### Signals that mean something's actually wrong

- **`hub-sync complete (DEGRADED: …)`** and a non-zero exit — `LLMWIKI_AGENT=1`
  but `claude` wasn't on the unit's `PATH`, so it fell back to mechanical sync
  (no entity/concept graph). Fix the `PATH` (see the
  [systemd README](../../integrations/systemd/README.md) *Troubleshoot*).
- **`0 discovered`** for an adapter in `--status` — a `roots` path is wrong or a
  mirror never populated. Recheck `config.json` and step 1.
- **No new `hub-sync start` lines** around the timer's schedule — the timer
  isn't firing; check `systemctl --user list-timers` and that lingering is on.

---

## Recap

| Piece | What it is | Where |
|---|---|---|
| File-sync | machines → hub | Syncthing, or `scripts/hub-mirror-pull.sh` |
| `roots` | hub sees every store | `config.json` (gitignored) |
| Driver | mirror → ingest → rebuild | `scripts/hub-sync.sh` |
| Scheduler | runs the driver | `integrations/systemd/` · cron · launchd |
| MCP | query the corpus | `claude mcp add llmwiki -- python3 -m llmwiki.mcp` |
| Site | browse the corpus | `llmwiki-serve.service` → :8765 |
| Logs | watch a run / health | `tail -f .hub-sync.log` · `llmwiki sync --status` |
