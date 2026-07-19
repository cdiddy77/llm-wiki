"""Render the wiki knowledge layer into browsable HTML.

The core build (`llmwiki build`) renders the raw/ session layer, project
pages, AI-model cards, and the graph — but NOT the general wiki/ knowledge
pages (entities, concepts, comparisons, syntheses, questions). This module
fills that gap: it turns each `wiki/<type>/*.md` into a styled HTML page plus
a per-type index, reusing build.py's `md_to_html` / `page_head` / `nav_bar` /
`page_foot` so the pages match the rest of the site.

`[[wikilinks]]` — which the core markdown pipeline flattens to plain text —
are resolved here to real hrefs across the knowledge layer and to session
pages; unresolved links render as bold text rather than dead links.

Called from build.py after the session/project pages are written.
"""

from __future__ import annotations

import html as _html
import re
from pathlib import Path
from typing import Any

from llmwiki._frontmatter import parse_frontmatter

# (dir under wiki/, nav+heading label). Order = nav order.
KNOWLEDGE_TYPES: list[tuple[str, str]] = [
    ("entities", "Entities"),
    ("concepts", "Concepts"),
    ("comparisons", "Comparisons"),
    ("syntheses", "Syntheses"),
    ("questions", "Questions"),
]

_WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]*))?\]\]")


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def _blurb(body: str) -> str:
    """First real paragraph, stripped of markdown/wikilink syntax."""
    for line in body.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "---", ">", "|", "-", "*")):
            continue
        s = _WIKILINK_RE.sub(lambda m: (m.group(2) or m.group(1)), s)
        s = re.sub(r"[*_`\[\]]", "", s)
        return s[:180]
    return ""


def _collect(wiki_dir: Path) -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    """Gather knowledge pages + a normalized-name -> href resolver map."""
    pages: dict[str, list[dict[str, Any]]] = {}
    resolver: dict[str, str] = {}
    for tdir, _label in KNOWLEDGE_TYPES:
        d = wiki_dir / tdir
        items: list[dict[str, Any]] = []
        if d.is_dir():
            for p in sorted(d.glob("*.md")):
                if p.stem == "_context":
                    continue
                meta, body = parse_frontmatter(p.read_text(encoding="utf-8"))
                title = str(meta.get("title") or p.stem).strip().strip('"')
                href = f"{tdir}/{p.stem}.html"
                items.append({
                    "stem": p.stem, "title": title, "href": href,
                    "blurb": _blurb(body), "body": body,
                })
                resolver[_norm(p.stem)] = href
                resolver[_norm(title)] = href
        pages[tdir] = items
    return pages, resolver


def _session_map(site_dir: Path) -> dict[str, str]:
    """slug -> sessions/<project>/<slug>.html so [[session-slug]] resolves."""
    out: dict[str, str] = {}
    sdir = site_dir / "sessions"
    if sdir.is_dir():
        for p in sdir.rglob("*.html"):
            if p.stem == "index":
                continue
            out[_norm(p.stem)] = f"sessions/{p.parent.name}/{p.stem}.html"
    return out


def _resolve_links(body: str, resolver: dict[str, str],
                   sessions: dict[str, str], prefix: str) -> str:
    def repl(m: re.Match) -> str:
        target, label = m.group(1).strip(), (m.group(2) or m.group(1)).strip()
        href = resolver.get(_norm(target)) or sessions.get(_norm(target))
        return f"[{label}]({prefix}{href})" if href else f"**{label}**"
    return _WIKILINK_RE.sub(repl, body)


def render_knowledge_layer(wiki_dir: Path, site_dir: Path) -> dict[str, int]:
    """Write site/<type>/*.html + site/<type>/index.html. Returns per-type counts."""
    # Imported here (not at module top) to avoid a circular import: build.py
    # imports this module.
    from llmwiki.build import (
        page_head, nav_bar, page_foot, breadcrumbs_bar, md_to_html, hero,
    )

    pages, resolver = _collect(wiki_dir)
    sessions = _session_map(site_dir)
    counts: dict[str, int] = {}

    for tdir, label in KNOWLEDGE_TYPES:
        items = pages.get(tdir, [])
        counts[tdir] = len(items)
        if not items:
            continue
        outdir = site_dir / tdir
        outdir.mkdir(parents=True, exist_ok=True)

        for it in items:
            content = md_to_html(_resolve_links(it["body"], resolver, sessions, "../"))
            crumbs = breadcrumbs_bar(
                [("Home", "index.html"), (label, f"{tdir}/index.html"), (it["title"], "")],
                link_prefix="../",
            )
            page = (
                page_head(f'{it["title"]} · {label}', it["blurb"] or it["title"], css_prefix="../")
                + nav_bar(tdir, link_prefix="../")
                + crumbs
                + '<main id="main-content"><section class="section"><div class="container prose">\n'
                + content
                + '\n</div></section></main>\n'
                + page_foot(js_prefix="../")
            )
            (outdir / f'{it["stem"]}.html').write_text(page, encoding="utf-8")

        rows = "\n".join(
            f'<li><a href="{_html.escape(it["stem"])}.html">{_html.escape(it["title"])}</a>'
            + (f' <span class="muted">— {_html.escape(it["blurb"])}</span>' if it["blurb"] else "")
            + "</li>"
            for it in sorted(items, key=lambda x: x["title"].lower())
        )
        index = (
            page_head(f"{label} · LLM Wiki", f"{len(items)} {label.lower()} in the wiki", css_prefix="../")
            + nav_bar(tdir, link_prefix="../")
            + hero(label, f"{len(items)} {label.lower()} extracted across your sessions")
            + f'<section class="section"><div class="container"><ul class="knowledge-index">\n{rows}\n</ul></div></section>\n'
            + page_foot(js_prefix="../")
        )
        (outdir / "index.html").write_text(index, encoding="utf-8")

    return counts
