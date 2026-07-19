"""Tests for the gitignored ``./config.json`` overlay (#multi-root).

``load_config`` layers a repo-root ``config.json`` on top of the shipped
``examples/sessions_config.json`` so machine-specific settings (adapter
roots, hub layout) stay out of version control. The overlay is gated to
the canonical config path so callers passing an explicit ``config_file``
(tests, alternate checkouts) are honored verbatim.
"""

from __future__ import annotations

import json

import llmwiki.convert as c
from llmwiki.convert import _overlay_config, load_config

# ── _overlay_config unit semantics ──────────────────────────────────────


def test_overlay_missing_file_is_noop(tmp_path):
    cfg = {"a": {"x": 1}}
    assert _overlay_config(cfg, tmp_path / "nope.json") is False
    assert cfg == {"a": {"x": 1}}


def test_overlay_merges_dict_sections(tmp_path):
    cfg = {"filters": {"live_session_minutes": 60, "keep": True}}
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"filters": {"live_session_minutes": 5}}), encoding="utf-8")
    assert _overlay_config(cfg, p) is True
    # partial override replaces only the named key, keeps siblings
    assert cfg["filters"] == {"live_session_minutes": 5, "keep": True}


def test_overlay_sets_new_section(tmp_path):
    cfg = {"filters": {}}
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"adapters": {"claude_code": {"roots": ["~/x"]}}}),
                 encoding="utf-8")
    _overlay_config(cfg, p)
    assert cfg["adapters"]["claude_code"]["roots"] == ["~/x"]


def test_overlay_bad_json_is_skipped(tmp_path):
    cfg = {"filters": {"keep": True}}
    p = tmp_path / "config.json"
    p.write_text("{ not json", encoding="utf-8")
    assert _overlay_config(cfg, p) is True  # file existed
    assert cfg == {"filters": {"keep": True}}  # unchanged


# ── load_config integration: repo-root config.json layered on the base ───


def test_local_config_overlays_base(tmp_path, monkeypatch):
    """When loading the canonical config, ./config.json overrides it."""
    base = tmp_path / "examples" / "sessions_config.json"
    base.parent.mkdir(parents=True)
    base.write_text(json.dumps({"adapters": {"claude_code": {"roots": ["~/base"]}}}),
                    encoding="utf-8")
    local = tmp_path / "config.json"
    local.write_text(
        json.dumps({"adapters": {"claude_code": {"roots": ["~/a", "~/b"]}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(c, "DEFAULT_CONFIG_FILE", base)
    monkeypatch.setattr(c, "REPO_ROOT", tmp_path)

    cfg = load_config(base)
    assert cfg["adapters"]["claude_code"]["roots"] == ["~/a", "~/b"]


def test_local_config_ignored_for_explicit_path(tmp_path, monkeypatch):
    """A config_file that isn't the canonical path must NOT pull ./config.json."""
    base = tmp_path / "examples" / "sessions_config.json"
    base.parent.mkdir(parents=True)
    base.write_text(json.dumps({"adapters": {"claude_code": {"roots": ["~/base"]}}}),
                    encoding="utf-8")
    local = tmp_path / "config.json"
    local.write_text(json.dumps({"adapters": {"claude_code": {"roots": ["~/leak"]}}}),
                     encoding="utf-8")
    monkeypatch.setattr(c, "DEFAULT_CONFIG_FILE", tmp_path / "elsewhere.json")
    monkeypatch.setattr(c, "REPO_ROOT", tmp_path)

    cfg = load_config(base)  # base != DEFAULT_CONFIG_FILE → no local overlay
    assert cfg["adapters"]["claude_code"]["roots"] == ["~/base"]


def test_local_config_absent_leaves_base(tmp_path, monkeypatch):
    base = tmp_path / "examples" / "sessions_config.json"
    base.parent.mkdir(parents=True)
    base.write_text(json.dumps({"adapters": {"claude_code": {"roots": ["~/base"]}}}),
                    encoding="utf-8")
    monkeypatch.setattr(c, "DEFAULT_CONFIG_FILE", base)
    monkeypatch.setattr(c, "REPO_ROOT", tmp_path)  # no config.json here

    cfg = load_config(base)
    assert cfg["adapters"]["claude_code"]["roots"] == ["~/base"]
