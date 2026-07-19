"""Tests for llmwiki.wiki_sections — compiling the curated wiki knowledge
layer (entities / concepts / syntheses) into the static site.

Covers discovery (skipping `_context.md`), the wikilink registry +
resolution (case-insensitive, anchors, unresolved fallback), and the
full compile pass (item pages, section indexes, empty-state, search
entries).
"""

from __future__ import annotations

from pathlib import Path

import pytest

import llmwiki.wiki_sections as ws
from llmwiki.wiki_sections import (
    build_registry,
    compile_wiki_sections,
    discover_section,
    rewrite_wikilinks,
)


def _seed_wiki(tmp_path: Path) -> Path:
    wiki = tmp_path / "wiki"
    (wiki / "entities").mkdir(parents=True)
    (wiki / "concepts").mkdir(parents=True)
    (wiki / "syntheses").mkdir(parents=True)
    (wiki / "entities" / "_context.md").write_text(
        "---\ntype: context\ntitle: Entities\n---\nfolder hint\n", encoding="utf-8"
    )
    (wiki / "entities" / "OpenAI.md").write_text(
        "---\ntitle: OpenAI\ntype: entity\n---\n\n# OpenAI\n\nMaker of GPT.\n\n"
        "## Connections\n- [[GPT5]] — their model\n- [[Missing]] — not a page\n",
        encoding="utf-8",
    )
    (wiki / "entities" / "GPT5.md").write_text(
        "---\ntitle: GPT-5\n---\n\nA model by [[openai]].\n",
        encoding="utf-8",
    )
    (wiki / "concepts" / "RAG.md").write_text(
        "---\ntitle: RAG\ndescription: Retrieval augmented generation.\n---\n\nBody.\n",
        encoding="utf-8",
    )
    # syntheses/ left empty (only a context file) to exercise empty-state.
    (wiki / "syntheses" / "_context.md").write_text(
        "---\ntype: context\n---\nhint\n", encoding="utf-8"
    )
    return wiki


@pytest.fixture()
def seeded(tmp_path, monkeypatch):
    wiki = _seed_wiki(tmp_path)
    monkeypatch.setattr(ws, "WIKI_DIR", wiki)
    return tmp_path, wiki


# ─── discovery ─────────────────────────────────────────────────────────────


def test_discover_skips_context_and_sorts(seeded):
    _tmp, _wiki = seeded
    items = discover_section("entities")
    slugs = [e["slug"] for e in items]
    assert "_context" not in slugs
    # Sorted by title (case-insensitive): "GPT-5" < "OpenAI".
    assert slugs == ["GPT5", "OpenAI"]
    assert items[0]["title"] == "GPT-5"


def test_discover_missing_folder_is_empty(seeded):
    assert discover_section("does-not-exist") == []


# ─── registry + wikilink resolution ────────────────────────────────────────


def test_registry_precedence_and_urls(seeded):
    sections = {f: discover_section(f) for f, *_ in ws.SECTIONS}
    reg, lower = build_registry(sources=[], groups={}, sections_data=sections)
    assert reg["OpenAI"] == "entities/OpenAI.html"
    assert reg["RAG"] == "concepts/RAG.html"
    assert lower["openai"] == "OpenAI"


def test_rewrite_resolves_links_with_prefix():
    reg = {"GPT5": "entities/GPT5.html"}
    lower = {"gpt5": "GPT5"}
    out = rewrite_wikilinks("see [[GPT5]] now", reg, lower, "../")
    assert out == "see [GPT5](../entities/GPT5.html) now"


def test_rewrite_case_insensitive_and_display_and_anchor():
    reg = {"OpenAI": "entities/OpenAI.html"}
    lower = {"openai": "OpenAI"}
    # case-insensitive target + custom display + anchor stripped from URL
    out = rewrite_wikilinks("[[openai#history|OpenAI Inc]]", reg, lower, "../")
    assert out == "[OpenAI Inc](../entities/OpenAI.html)"


def test_rewrite_unresolved_falls_back_to_plain_text():
    out = rewrite_wikilinks("a [[Nope]] b", {}, {}, "../")
    assert out == "a Nope b"


# ─── full compile ──────────────────────────────────────────────────────────


def test_compile_writes_pages_and_indexes(seeded):
    tmp, _wiki = seeded
    out = tmp / "site"
    out.mkdir()
    written, entries = compile_wiki_sections(out, sources=[], groups={})

    # Item pages exist.
    assert (out / "entities" / "OpenAI.html").is_file()
    assert (out / "entities" / "GPT5.html").is_file()
    assert (out / "concepts" / "RAG.html").is_file()
    # Every section gets an index — including empty syntheses.
    for folder in ("entities", "concepts", "syntheses"):
        assert (out / folder / "index.html").is_file()

    # Resolved wikilink → real anchor; unresolved → plain text (no anchor).
    openai_html = (out / "entities" / "OpenAI.html").read_text(encoding="utf-8")
    assert 'href="../entities/GPT5.html"' in openai_html
    assert "Missing" in openai_html
    assert 'href="../entities/Missing.html"' not in openai_html


def test_compile_empty_section_shows_empty_state(seeded):
    tmp, _wiki = seeded
    out = tmp / "site"
    out.mkdir()
    compile_wiki_sections(out, sources=[], groups={})
    synth_index = (out / "syntheses" / "index.html").read_text(encoding="utf-8")
    assert "No syntheses pages yet" in synth_index
    assert "/wiki-query" in synth_index


def test_compile_returns_search_entries(seeded):
    tmp, _wiki = seeded
    out = tmp / "site"
    out.mkdir()
    _written, entries = compile_wiki_sections(out, sources=[], groups={})
    by_id = {e["id"]: e for e in entries}
    assert by_id["entity:OpenAI"]["url"] == "entities/OpenAI.html"
    assert by_id["entity:OpenAI"]["type"] == "entity"
    assert by_id["concept:RAG"]["type"] == "concept"
    # Section index entries present too.
    assert "entities-index" in by_id
    assert by_id["syntheses-index"]["url"] == "syntheses/index.html"
