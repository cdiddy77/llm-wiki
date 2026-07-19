"""Render the curated ``wiki/`` knowledge layer into the static site.

For a long time the site builder (`build.py`) only emitted *session*-derived
pages — Home, Projects, Sessions. The hand/LLM-authored knowledge pages under
``wiki/entities/``, ``wiki/concepts/`` and ``wiki/syntheses/`` existed only as
markdown and as nodes in the graph viewer; clicking them 404'd ("no compiled
page"). This module closes that gap (#  "build everything"): every entity,
concept and synthesis page becomes a real, themed, cross-linked site page with
its own section index, and the graph's nodes point at them.

Design notes
------------
* **Dependency-injected chrome.** We lazy-import the render helpers from
  ``llmwiki.build`` *inside* the entry point so there's no import cycle
  (``build_site`` imports this module lazily too, mirroring how it pulls in
  ``docs_pages`` / ``exporters`` / ``graph``).
* **Wikilink resolution.** Item bodies are full of ``[[Target]]`` /
  ``[[Target|Display]]`` references. We build one registry mapping every known
  page slug (projects, sessions, and the three wiki sections) to its
  root-relative site URL, then rewrite wikilinks to real ``<a>`` links *in the
  markdown* before rendering. Unresolved targets degrade to plain text so a
  stale link is visible but never a dead anchor.
* **Stable nav.** All three sections always render an index page (with an
  empty-state when a folder has no real pages yet, e.g. ``syntheses/`` before
  ``/wiki-query`` has saved anything) so the nav tabs never point at a missing
  file.
"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any, Optional

from llmwiki import REPO_ROOT
from llmwiki._frontmatter import parse_frontmatter
from llmwiki.context_md import is_context_file

WIKI_DIR = REPO_ROOT / "wiki"

# (folder, nav label / hero title, nav-active key, singular noun for counts)
SECTIONS: list[tuple[str, str, str, str]] = [
    ("entities", "Entities", "entities", "entity"),
    ("concepts", "Concepts", "concepts", "concept"),
    ("syntheses", "Syntheses", "syntheses", "synthesis"),
]

# `[[Target]]`, `[[Target#anchor]]`, `[[Target|Display]]` — group 1 is the
# target (anchor stripped separately), group 2 the optional display text.
_WIKILINK_RE = re.compile(r"\[\[([^\]|]+?)(?:\|([^\]]+))?\]\]")

_H1_RE = re.compile(r"^#\s+.*$", re.MULTILINE)


def _strip_leading_h1(body: str) -> str:
    """Drop the first ``# Heading`` line (the hero already shows the title)."""
    m = _H1_RE.search(body)
    if m and m.start() < 200:
        return (body[: m.start()] + body[m.end():]).lstrip("\n")
    return body


def discover_section(folder: str) -> list[dict[str, Any]]:
    """Return the real pages under ``wiki/<folder>/`` (skipping ``_context.md``
    and folder index files), sorted by title.

    Each entry is ``{path, meta, body, slug, title}``.
    """
    out: list[dict[str, Any]] = []
    root = WIKI_DIR / folder
    if not root.is_dir():
        return out
    for p in sorted(root.glob("*.md")):
        if is_context_file(p) or p.stem in ("index", "README"):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        meta, body = parse_frontmatter(text)
        slug = p.stem
        title = str(meta.get("title") or slug).strip().strip('"') or slug
        out.append(
            {"path": p, "meta": meta, "body": body, "slug": slug, "title": title}
        )
    out.sort(key=lambda e: e["title"].lower())
    return out


def build_registry(
    sources: list[tuple[Path, dict[str, Any], str]],
    groups: dict[str, list[tuple[Path, dict[str, Any], str]]],
    sections_data: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, str], dict[str, str]]:
    """Map every known page slug → its root-relative site URL.

    Returns ``(registry, lower_index)`` where ``lower_index`` maps the
    lower-cased slug to the canonical slug so wikilink resolution can fall
    back to a case-insensitive match (``[[openai]]`` → ``OpenAI.html``).

    Precedence is deliberately sections > projects > sessions: a hand-authored
    concept named the same as a session slug should resolve to the concept.
    """
    registry: dict[str, str] = {}

    # Sessions (lowest precedence). Bare wiki slug → date-stemmed session page.
    for p, meta, _body in sources:
        slug = str(meta.get("slug") or p.stem)
        project = str(meta.get("project") or p.parent.name)
        registry[slug] = f"sessions/{project}/{p.stem}.html"

    # Projects.
    for project in groups:
        registry[project] = f"projects/{project}.html"

    # Wiki sections (highest precedence).
    for folder, _label, _key, _noun in SECTIONS:
        for entry in sections_data.get(folder, []):
            registry[entry["slug"]] = f"{folder}/{entry['slug']}.html"

    lower_index = {slug.lower(): slug for slug in registry}
    return registry, lower_index


def rewrite_wikilinks(
    body_md: str,
    registry: dict[str, str],
    lower_index: dict[str, str],
    link_prefix: str,
) -> str:
    """Rewrite ``[[wikilinks]]`` in a markdown body to real markdown links.

    Resolved targets become ``[Display](<link_prefix><url>)``; unresolved
    targets collapse to their display text so the page never ships a dead
    anchor. ``link_prefix`` accounts for page depth (section pages sit one
    level down, so ``"../"``).
    """

    def repl(m: re.Match[str]) -> str:
        target = m.group(1).strip()
        display = (m.group(2) or target).strip()
        base = target.split("#", 1)[0].strip()
        if not base:
            return display
        url = registry.get(base)
        if url is None:
            canonical = lower_index.get(base.lower())
            if canonical is not None:
                url = registry.get(canonical)
        if url is None:
            return display
        return f"[{display}]({link_prefix}{url})"

    return _WIKILINK_RE.sub(repl, body_md)


def _snippet(meta: dict[str, Any], body: str) -> str:
    """One-line card description: frontmatter ``description``/``summary`` first,
    else the first real paragraph of the body."""
    for key in ("description", "summary"):
        val = meta.get(key)
        if isinstance(val, str) and val.strip():
            return re.sub(r"\s+", " ", val.strip())
    for block in _strip_leading_h1(body).split("\n\n"):
        s = block.strip()
        if s and not s.startswith(("#", "---", "|", "<!--")):
            s = re.sub(r"\s+", " ", s)
            # Strip wikilink/markdown noise for the teaser.
            s = re.sub(r"\[\[([^\]|]+?)(?:\|[^\]]+)?\]\]", r"\1", s)
            s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
            s = re.sub(r"[*`_]", "", s)
            return s[:160].rstrip()
    return ""


def compile_wiki_sections(
    out_dir: Path,
    sources: list[tuple[Path, dict[str, Any], str]],
    groups: dict[str, list[tuple[Path, dict[str, Any], str]]],
) -> tuple[list[Path], list[dict[str, Any]]]:
    """Render ``wiki/entities|concepts|syntheses`` into ``site/<section>/``.

    Returns ``(written_paths, search_entries)`` — the latter fed into
    ``build_search_index`` so the new pages are reachable from ⌘K / ``/``.
    """
    # Lazy import to avoid an import cycle (build imports us lazily too).
    from llmwiki.build import (
        breadcrumbs_bar,
        hero,
        md_to_html,
        md_to_plain_text,
        nav_bar,
        page_foot,
        page_head,
        _pluralize,
    )

    sections_data = {folder: discover_section(folder) for folder, *_ in SECTIONS}
    registry, lower_index = build_registry(sources, groups, sections_data)

    written: list[Path] = []
    search_entries: list[dict[str, Any]] = []
    link_prefix = "../"  # every section page lives one level under site/

    for folder, label, key, noun in SECTIONS:
        entries = sections_data[folder]
        section_dir = out_dir / folder
        section_dir.mkdir(parents=True, exist_ok=True)

        # ── per-item pages ──
        for entry in entries:
            slug = entry["slug"]
            title = entry["title"]
            body_md = _strip_leading_h1(entry["body"])
            body_md = rewrite_wikilinks(body_md, registry, lower_index, link_prefix)
            content_html = md_to_html(body_md)

            subtitle = _snippet(entry["meta"], entry["body"])
            crumbs = breadcrumbs_bar(
                [
                    ("Home", "index.html"),
                    (label, f"{folder}/index.html"),
                    (title, ""),
                ],
                link_prefix=link_prefix,
            )
            article = (
                f'<section class="section">\n  <div class="container narrow">\n'
                f"{crumbs}\n"
                f'    <article class="article">\n{content_html}\n    </article>\n'
                f"  </div>\n</section>\n</main>\n"
            )
            page = (
                page_head(
                    f"{title} — LLM Wiki",
                    subtitle or f"{noun.capitalize()} page from the LLM wiki",
                    css_prefix=link_prefix,
                )
                + nav_bar(key, link_prefix=link_prefix)
                + hero(title, subtitle, size="hero-sm")
                + article
                + page_foot(js_prefix=link_prefix)
            )
            item_path = section_dir / f"{slug}.html"
            item_path.write_text(page, encoding="utf-8")
            written.append(item_path)

            search_entries.append(
                {
                    "id": f"{noun}:{slug}",
                    "url": f"{folder}/{slug}.html",
                    "title": title,
                    "type": noun,
                    "project": "",
                    "date": str(entry["meta"].get("last_updated", "")),
                    "model": "",
                    "body": md_to_plain_text(entry["body"])[:600],
                }
            )

        # ── section index ──
        index_path = _render_section_index(
            folder, label, noun, entries, out_dir,
            page_head=page_head, nav_bar=nav_bar, hero=hero,
            breadcrumbs_bar=breadcrumbs_bar, page_foot=page_foot,
            pluralize=_pluralize, snippet_fn=_snippet,
        )
        written.append(index_path)
        search_entries.append(
            {
                "id": f"{folder}-index",
                "url": f"{folder}/index.html",
                "title": label,
                "type": "page",
                "project": "",
                "date": "",
                "model": "",
                "body": f"all {folder}",
            }
        )

    return written, search_entries


def _render_section_index(
    folder: str,
    label: str,
    noun: str,
    entries: list[dict[str, Any]],
    out_dir: Path,
    *,
    page_head,
    nav_bar,
    hero,
    breadcrumbs_bar,
    page_foot,
    pluralize,
    snippet_fn,
) -> Path:
    link_prefix = "../"
    crumbs = breadcrumbs_bar(
        [("Home", "index.html"), (label, "")], link_prefix=link_prefix
    )

    if entries:
        cards = []
        for entry in entries:
            snippet = snippet_fn(entry["meta"], entry["body"])
            cards.append(
                f'  <a class="card" href="{html.escape(entry["slug"])}.html">\n'
                f'    <div class="card-title">{html.escape(entry["title"])}</div>\n'
                f'    <div class="card-meta">{html.escape(snippet)}</div>\n'
                f"  </a>"
            )
        grid = (
            f'    <div class="card-grid">\n{chr(10).join(cards)}\n    </div>\n'
        )
    else:
        grid = (
            '    <p class="muted">No '
            + html.escape(folder)
            + " pages yet. They appear here as the wiki grows"
            + (
                " — run <code>/wiki-query</code> and save an answer to seed this section."
                if folder == "syntheses"
                else "."
            )
            + "</p>\n"
        )

    body = (
        f'<section class="section">\n  <div class="container">\n'
        f"{crumbs}\n{grid}  </div>\n</section>\n</main>\n"
    )
    page = (
        page_head(
            f"{label} — LLM Wiki",
            f"All {folder} tracked in the LLM wiki",
            css_prefix=link_prefix,
        )
        + nav_bar(folder, link_prefix=link_prefix)
        + hero(label, pluralize(len(entries), noun))
        + body
        + page_foot(js_prefix=link_prefix)
    )
    index_path = out_dir / folder / "index.html"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(page, encoding="utf-8")
    return index_path
