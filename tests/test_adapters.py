"""Tests for the adapter registry."""

from __future__ import annotations

from llmwiki.adapters import REGISTRY, discover_all
from llmwiki.adapters.base import BaseAdapter
from llmwiki.adapters.claude_code import ClaudeCodeAdapter
from llmwiki.adapters.codex_cli import CodexCliAdapter
from llmwiki.adapters.contrib.copilot_chat import CopilotChatAdapter
from llmwiki.adapters.contrib.copilot_cli import CopilotCliAdapter
from llmwiki.adapters.contrib.cursor import CursorAdapter
from llmwiki.adapters.contrib.gemini_cli import GeminiCliAdapter
from llmwiki.adapters.contrib.obsidian import ObsidianAdapter


def test_registry_discovers_all_adapters():
    discover_all()
    assert "claude_code" in REGISTRY
    assert "codex_cli" in REGISTRY
    # #626: copilot adapters now register under snake_case (canonical)
    # plus a kebab-case alias (back-compat for existing user configs).
    assert "copilot_chat" in REGISTRY
    assert "copilot_cli" in REGISTRY
    # #v1378-review: aliases moved to REGISTRY_ALIASES so REGISTRY
    # stays canonical-only. Alias resolution is via resolve_adapter_name.
    from llmwiki.adapters import REGISTRY_ALIASES, resolve_adapter_name
    assert REGISTRY_ALIASES.get("copilot-chat") == "copilot_chat"
    assert REGISTRY_ALIASES.get("copilot-cli") == "copilot_cli"
    assert resolve_adapter_name("copilot-chat") == "copilot_chat"
    assert resolve_adapter_name("copilot-cli") == "copilot_cli"
    assert "cursor" in REGISTRY
    assert "gemini_cli" in REGISTRY
    assert "obsidian" in REGISTRY


def test_all_adapters_subclass_base():
    assert issubclass(ClaudeCodeAdapter, BaseAdapter)
    assert issubclass(CodexCliAdapter, BaseAdapter)
    assert issubclass(CopilotChatAdapter, BaseAdapter)
    assert issubclass(CopilotCliAdapter, BaseAdapter)
    assert issubclass(CursorAdapter, BaseAdapter)
    assert issubclass(GeminiCliAdapter, BaseAdapter)
    assert issubclass(ObsidianAdapter, BaseAdapter)


def test_all_adapters_have_name():
    # #626: REGISTRY may carry alias keys that legitimately differ from
    # ``cls.name`` (e.g. ``copilot-chat`` aliases the canonical
    # ``copilot_chat``). Walk the unique classes once instead of asserting
    # every key matches ``cls.name``.
    discover_all()
    seen: set[type] = set()
    for cls in REGISTRY.values():
        if cls in seen:
            continue
        seen.add(cls)
        assert isinstance(cls.name, str) and cls.name, (
            f"adapter {cls.__name__} has no name"
        )
        assert REGISTRY.get(cls.name) is cls, (
            f"adapter {cls.__name__} canonical name {cls.name!r} not in REGISTRY"
        )


def test_all_adapters_have_description():
    discover_all()
    for cls in REGISTRY.values():
        desc = cls.description()
        assert isinstance(desc, str)
        assert len(desc) > 0


def test_claude_code_project_slug_stripping():
    """derive_project_slug should strip the common '-Users-...-draft-' prefix."""
    from pathlib import Path

    adapter = ClaudeCodeAdapter()
    # Fake a path that looks like what Claude Code writes
    p = (
        adapter.session_store_path
        / "-Users-alice-Desktop-2026-production-draft-ai-newsletter"
        / "abc-def.jsonl"
    )
    slug = adapter.derive_project_slug(p)
    assert slug == "ai-newsletter"


def test_claude_code_project_slug_fallback():
    from pathlib import Path

    adapter = ClaudeCodeAdapter()
    # Path that doesn't match the expected pattern
    p = adapter.session_store_path / "random-project" / "s.jsonl"
    slug = adapter.derive_project_slug(p)
    assert slug  # any non-empty string is acceptable


# ── multi-root discovery (#multi-root: aggregate stores from many machines) ──


def _seed_session(root, project_dir, name="s.jsonl"):
    """Create <root>/<project_dir>/<name> with one minimal jsonl record."""
    d = root / project_dir
    d.mkdir(parents=True, exist_ok=True)
    f = d / name
    f.write_text('{"type":"user","message":{"role":"user","content":"hi"}}\n',
                 encoding="utf-8")
    return f


def test_claude_code_roots_default_when_unconfigured():
    """No config → roots is exactly the single default store (back-compat)."""
    adapter = ClaudeCodeAdapter()
    assert adapter.roots == [ClaudeCodeAdapter.session_store_path]


def test_claude_code_roots_read_from_config(tmp_path):
    """adapters.claude_code.roots is honored verbatim (and expanded)."""
    a = tmp_path / "hub" / "laptop-a" / "projects"
    b = tmp_path / "hub" / "desktop" / "projects"
    cfg = {"adapters": {"claude_code": {"roots": [str(a), str(b)]}}}
    adapter = ClaudeCodeAdapter(cfg)
    assert adapter.roots == [a, b]


def test_claude_code_discovers_across_multiple_roots(tmp_path):
    a = tmp_path / "laptop-a" / "projects"
    b = tmp_path / "desktop" / "projects"
    fa = _seed_session(a, "-Users-alice-dev-production-draft-webapp")
    fb = _seed_session(b, "-Users-bob-dev-production-draft-api")
    cfg = {"adapters": {"claude_code": {"roots": [str(a), str(b)]}}}
    adapter = ClaudeCodeAdapter(cfg)
    found = adapter.discover_sessions()
    assert fa in found and fb in found
    assert len(found) == 2


def test_claude_code_discovery_dedupes_overlapping_roots(tmp_path):
    """A file reachable via two overlapping roots is emitted once."""
    parent = tmp_path / "projects"
    child = parent  # same dir listed twice
    f = _seed_session(parent, "-Users-alice-dev-production-draft-webapp")
    cfg = {"adapters": {"claude_code": {"roots": [str(parent), str(child)]}}}
    adapter = ClaudeCodeAdapter(cfg)
    found = adapter.discover_sessions()
    assert found.count(f) == 1


def test_claude_code_derive_slug_under_mirror_root(tmp_path):
    """Slug is derived against whichever configured root contains the file."""
    mirror = tmp_path / "llmwiki-stores" / "desktop" / "projects"
    f = _seed_session(mirror, "-Users-bob-Desktop-2026-production-draft-ai-newsletter")
    cfg = {"adapters": {"claude_code": {"roots": [str(mirror)]}}}
    adapter = ClaudeCodeAdapter(cfg)
    assert adapter.derive_project_slug(f) == "ai-newsletter"
