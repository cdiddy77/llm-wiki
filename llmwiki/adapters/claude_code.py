"""Claude Code session-store adapter.

Claude Code writes one .jsonl per session under:
    ~/.claude/projects/<project-dir-slug>/<session-uuid>.jsonl

Sub-agent runs live in:
    ~/.claude/projects/<project-dir-slug>/<session-uuid>/subagents/agent-*.jsonl

Project directory names encode the full absolute path with slashes replaced by
dashes, e.g. '-Users-USER-Desktop-2026-production-draft-ai-newsletter'.
We strip the common prefix to produce a friendly slug.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from llmwiki.adapters import register
from llmwiki.adapters.base import BaseAdapter


@register("claude_code")
class ClaudeCodeAdapter(BaseAdapter):
    """Claude Code — reads ~/.claude/projects/*/*.jsonl"""

    # Cross-platform: dot-dir works on macOS, Linux, and Windows.
    #
    # This stays a single Path (class attribute) — NOT a @property returning
    # a list like the Codex adapter — because ``is_available()`` and several
    # tests read ``session_store_path`` directly as a Path (even using the
    # ``/`` operator on it). Multi-root discovery is handled by ``self.roots``
    # below, so both surfaces stay backward-compatible.
    session_store_path = Path.home() / ".claude" / "projects"

    #: The single default store, exposed as a list so cross-platform tests
    #: (which prefer ``DEFAULT_ROOTS``) resolve it the same way as every
    #: other adapter. See tests/test_cross_platform_paths.py::_get_default_paths.
    DEFAULT_ROOTS = [Path.home() / ".claude" / "projects"]

    def __init__(self, config: dict[str, Any] | None = None):
        """Read extra session-store roots from ``adapters.claude_code.roots``.

        Mirrors the Codex adapter's config surface (#multi-root): a user
        aggregating sessions from several machines onto one hub lists each
        mirrored ``.../projects`` directory here, e.g.::

            {"adapters": {"claude_code": {"roots": [
                "~/.claude/projects",
                "~/llmwiki-stores/laptop-a/projects",
                "~/llmwiki-stores/desktop/projects"
            ]}}}

        When ``roots`` is set it is used verbatim (list the local store
        explicitly if you want it alongside the mirrors). When absent we
        fall back to the single default store, so existing single-machine
        setups are unchanged.
        """
        super().__init__(config)
        ad_cfg = (config or {}).get("adapters", {}).get("claude_code", {})
        paths = ad_cfg.get("roots") or []
        self.roots: list[Path] = (
            [Path(p).expanduser() for p in paths]
            if paths
            else [Path(self.session_store_path).expanduser()]
        )

    def discover_sessions(self) -> list[Path]:
        """Recursively collect ``*.jsonl`` across every configured root.

        Deduped (a session that appears under two overlapping roots is
        emitted once) so the downstream state file and raw-write guard
        don't see phantom collisions.
        """
        out: list[Path] = []
        seen: set[Path] = set()
        for root in self.roots:
            root = Path(root).expanduser()
            if not root.exists():
                continue
            for p in sorted(root.rglob("*.jsonl")):
                if p not in seen:
                    seen.add(p)
                    out.append(p)
        return out

    def derive_project_slug(self, jsonl_path: Path) -> str:
        """Strip the '-Users-...-production-draft-' prefix from the project dir name.

        Tries each configured root so a file mirrored under
        ``~/llmwiki-stores/<machine>/projects/`` resolves against the right
        prefix (the encoded ``-Users-...`` dir name is the same regardless of
        which machine's mirror it came from, so identical projects on
        different machines intentionally share a slug).
        """
        for root in self.roots:
            root = Path(root).expanduser()
            try:
                rel = jsonl_path.relative_to(root)
            except ValueError:
                continue
            if not rel.parts:
                continue
            return self._slug_from_project_dir(rel.parts[0])
        return jsonl_path.parent.name

    @staticmethod
    def _slug_from_project_dir(project_dir: str) -> str:
        parts = project_dir.lstrip("-").split("-")
        # Find a recognizable split point — anything after 'draft', 'production', or 'Desktop'
        for marker in ("draft", "production", "Desktop"):
            if marker in parts:
                idx = len(parts) - 1 - parts[::-1].index(marker)
                tail = parts[idx + 1 :]
                if tail:
                    return "-".join(tail)
        return "-".join(parts[-2:]) if len(parts) >= 2 else project_dir

    def is_subagent(self, jsonl_path: Path) -> bool:
        """Detect Claude Code sub-agent runs by canonical path layout (#406).

        Claude Code stores sub-agent runs at:
            ~/.claude/projects/<project>/<session-uuid>/subagents/agent-*.jsonl

        Old heuristic was a substring check on ``"subagent" in path.parts``,
        which mis-tagged any user project named e.g. ``subagent-runner`` —
        every session in such a project was demoted to sub-agent on the
        project page and excluded from session counts.

        New rule: the file MUST live in a directory literally named
        ``subagents`` (plural) AND have a filename starting with
        ``agent-``. Both conditions match the canonical Claude layout
        and exclude every false-positive case (project name "subagent",
        "subagent-runner", "agent-subagent-helper", etc.).
        """
        parts = jsonl_path.parts
        if "subagents" not in parts:
            return False
        # The 'subagents' segment must be the immediate parent directory.
        try:
            parent_idx = parts.index("subagents")
        except ValueError:
            return False
        if parent_idx >= len(parts) - 1:
            return False
        # And the filename must start with 'agent-' (the canonical pattern).
        return parts[-1].startswith("agent-")
