#!/usr/bin/env bash
#
# hub-mirror-pull.sh — pull each remote machine's Claude Code session store
# onto the hub via rsync-over-SSH. Use this if the hub can reach the other
# machines by SSH. If you'd rather have the machines PUSH (laptops that roam,
# no inbound SSH), use Syncthing instead and skip this script entirely
# (set LLMWIKI_PULL=0 in hub-sync.sh).
#
# Mirrors land at:  $LLMWIKI_STORES/<label>/projects   (default ~/llmwiki-stores)
# which is exactly what you list under adapters.claude_code.roots in config.json.
#
# Reads a gitignored config file, one machine per line:
#   <label>  <rsync-source>
# e.g.
#   laptop-a  charles@laptop-a.local:.claude/projects/
#   desktop   charles@192.168.1.20:.claude/projects/
#
# Config via env:
#   LLMWIKI_STORES        where mirrors land   (default: $HOME/llmwiki-stores)
#   LLMWIKI_MIRRORS_CONF  the machine list     (default: <repo>/hub-mirrors.conf)
#   LLMWIKI_RSYNC_DELETE  1=propagate deletes  (default: 1)
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${LLMWIKI_REPO:-$(cd "$SCRIPT_DIR/.." && pwd)}"
STORES="${LLMWIKI_STORES:-$HOME/llmwiki-stores}"
CONF="${LLMWIKI_MIRRORS_CONF:-$REPO/hub-mirrors.conf}"

if [[ ! -f "$CONF" ]]; then
  echo "hub-mirror-pull: no config at $CONF — copy hub-mirrors.conf.example and edit." >&2
  exit 0   # not an error; a fresh hub may have no remotes yet
fi

DELETE_FLAG=()
[[ "${LLMWIKI_RSYNC_DELETE:-1}" == "1" ]] && DELETE_FLAG=(--delete)

rc=0
while read -r label src _rest; do
  # skip blanks + comments
  [[ -z "${label:-}" || "${label:0:1}" == "#" ]] && continue
  dest="$STORES/$label/projects"
  mkdir -p "$dest"
  echo "==> $label: rsync $src -> $dest"
  # -a archive, -z compress, --partial resume, --prune-empty-dirs tidy.
  if ! rsync -az --partial --prune-empty-dirs "${DELETE_FLAG[@]}" \
        -e "ssh -o BatchMode=yes -o ConnectTimeout=10" \
        "$src" "$dest/"; then
    echo "    WARNING: $label unreachable or rsync failed — skipping" >&2
    rc=1   # report, but keep pulling the others
  fi
done < "$CONF"

exit "$rc"
