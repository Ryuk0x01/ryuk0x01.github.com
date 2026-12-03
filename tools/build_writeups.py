#!/usr/bin/env python3
"""Render writeups/*.md into writeups/<slug>/index.html.

Requires: python-markdown and Pygments (build-time only; the site ships plain
HTML and CSS). Run from the project root:

    python3 tools/build_writeups.py
"""

from __future__ import annotations

import html
import json
import math
import re
from datetime import date
from pathlib import Path

import markdown
from pygments.formatters import HtmlFormatter

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "writeups"

FRONT_MATTER = re.compile(r"^\s*---\s*\n(.*?)\n---\s*\n", re.S)
FENCE = re.compile(r"^```([\w+-]+)", re.M)
CODE_BLOCK = re.compile(
    r'<div class="codehilite"><pre><span></span><code>(.*?)</code></pre></div>',
    re.S,
)
IMAGE_P = re.compile(r'<p><img alt="([^"]*)" src="([^"]+)" /></p>')
ALERT = re.compile(r"^>\s*\[!(NOTE|TIP|WARNING|IMPORTANT)\]\s*$")

# Natural dimensions of the embedded screenshots, keyed by the Medium asset id.
# Emitting width/height lets the browser reserve the correct aspect ratio while
# the lazy-loaded image is still in flight, preventing layout shift (CLS).
IMAGE_DIMENSIONS = {
    "1*SncFnMXoOWJCuny2meycNw": (1400, 657),
    "1*WwgCXOvnWjm2pO237ForXg": (1400, 638),
    "1*ZqQ85HtMqO53zdNHxrpHUg": (690, 108),
    "1*wLTPWQHM3vSx_Ueg37IJ2A": (1400, 501),
    "1*AnVa7q1u0gi5A9tnX1edbg": (973, 306),
    "1*Ze2BcqycMjJH5dhHTjHVCw": (1359, 656),
    "1*IEMovOvc0USlh1z86R6XVQ": (1400, 790),
}


def image_dimensions(src: str) -> str:
    """Return width/height attributes for a known image, else an empty string."""
    asset = src.rsplit("/", 1)[-1].split(".", 1)[0]
    size = IMAGE_DIMENSIONS.get(asset)
    if not size:
        return ""
    return f' width="{size[0]}" height="{size[1]}"'

THEME_INIT = """<script>
    (function () {
      var theme = "dark";
      try {
        var forced = new URL(window.location.href).searchParams.get("theme");
        var stored = localStorage.getItem("ryuk0x01-theme");
        if (forced === "light" || forced === "dark") theme = forced;
        else if (stored === "light" || stored === "dark") theme = stored;
        else if (window.matchMedia("(prefers-color-scheme: light)").matches) theme = "light";
      } catch (err) {}
      document.documentElement.setAttribute("data-theme", theme);
    })();
  </script>"""

NAV_TOOLS = """<div class="nav__tools">
          <button class="nav__tool nav__tool--palette" type="button" data-palette-open aria-label="Open command palette" title="Search — ⌘K">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.6-3.6"></path></svg>
            <kbd>⌘K</kbd>
          </button>
          <button class="nav__tool theme-toggle" type="button" data-theme-toggle aria-pressed="false" aria-label="Switch to light theme" title="Switch to light theme">
            <svg class="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="3.5"></circle><path d="M12 2.4v3M12 18.6v3M2.4 12h3M18.6 12h3M5.21 5.21l2.12 2.12M18.79 5.21l-2.12 2.12M5.21 18.79l2.12-2.12M18.79 18.79l-2.12-2.12"></path></svg>
            <svg class="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"></path></svg>
          </button>
        </div>"""


def parse_front_matter(text: str) -> tuple[dict, str]:
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text

    meta: dict[str, object] = {}
    for line in match.group(1).splitlines():
        if ":" not in line:
            continue
        key, _, raw = line.partition(":")
        key = key.strip()
        raw = raw.strip()
        if not key:
            continue
        if raw.startswith("[") and raw.endswith("]"):
            meta[key] = [
                item.strip().strip("\"'")
                for item in raw[1:-1].split(",")
                if item.strip()
            ]
        elif raw.lower() in {"true", "false"}:
            meta[key] = raw.lower() == "true"
        else:
            meta[key] = raw.strip("\"'")
    return meta, text[match.end():]


def convert_alerts(text: str) -> str:
    """Turn GitHub-style alert blockquotes into raw callout HTML."""
    lines = text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        match = ALERT.match(lines[i])
        if not match:
            out.append(lines[i])
            i += 1
            continue

        kind = match.group(1).lower()
        body: list[str] = []
        i += 1
        while i < len(lines) and lines[i].lstrip().startswith(">"):
            body.append(re.sub(r"^\s*>\s?", "", lines[i]))
            i += 1

        label = {"note": "Note", "tip": "Tip", "warning": "Warning", "important": "Important"}[kind]
        out.append(f'<aside class="callout callout--{kind}" markdown="1">')
        out.append(f'<span class="callout__label">{label}</span>')
        out.append("")
        out.extend(body)
        out.append("")
        out.append("</aside>")
    return "\n".join(out)


def format_date(value: str) -> str:
    return date.fromisoformat(value).strftime("%d %b %Y")


def plain_text(rendered: str) -> str:
    text = re.sub(r"<[^>]+>", " ", rendered)
    return html.unescape(text)


def reading_time(rendered: str) -> int:
    words = len(plain_text(rendered).split())
    return max(1, math.ceil(words / 220))


def build_toc(tokens: list[dict]) -> str:
    items = []
    for token in tokens:
        if token["level"] != 2:
            continue
        name = re.sub(r"<[^>]+>", "", token["name"])
        items.append(f'<li><a href="#{token["id"]}">{name}</a></li>')
    return '<ol class="toc__list">' + "".join(items) + "</ol>"


def decorate(rendered: str, languages: list[str]) -> str:
    """Add code-block chrome, figures, table wrappers and heading anchors."""

    blocks = iter(languages)

    def code_block(match: re.Match) -> str:
        lang = next(blocks, "text")
        label = {"text": "plain", "http": "http", "json": "json", "sql": "sql"}.get(lang, lang)
        return (
            f'<div class="code-block" data-lang="{label}">'
            '<div class="code-block__bar">'
            f'<span class="code-block__lang">{label}</span>'
            '<button class="code-block__copy" type="button" data-copy>Copy</button>'
            "</div>"
            f'<div class="codehilite"><pre><span></span><code>{match.group(1)}</code></pre></div>'
            "</div>"
        )

    rendered = CODE_BLOCK.sub(code_block, rendered)

    rendered = IMAGE_P.sub(
        lambda m: (
            f'<figure><img src="{m.group(2)}" alt="{m.group(1)}"{image_dimensions(m.group(2))} loading="lazy" decoding="async" />'
            f"<figcaption>{m.group(1)}</figcaption></figure>"
        ),
        rendered,
    )

    rendered = rendered.replace("<table>", '<div class="table-scroll"><table>').replace(
        "</table>", "</table></div>"
    )

    def heading(match: re.Match) -> str:
        level, anchor, inner = match.group(1), match.group(2), match.group(3)
        return (
            f'<h{level} id="{anchor}">{inner}'
            f'<a class="h-anchor" href="#{anchor}" aria-label="Link to this section">#</a>'
            f"</h{level}>"
        )

    rendered = re.sub(r'<h([23]) id="([^"]+)">(.*?)</h\1>', heading, rendered, flags=re.S)
    return rendered


def article_page(meta: dict, body: str, toc: str, minutes: int, newer: dict | None, older: dict | None) -> str:
    slug = meta["slug"]
    title = html.escape(str(meta["title"]))
    description = html.escape(str(meta["description"]))
    category = html.escape(str(meta.get("category", "Writeup")))
    published = format_date(str(meta["published"]))
    tags = "".join(f"<li>{html.escape(str(tag))}</li>" for tag in meta.get("tags", []))
    toc_count = toc.count("<li>")
    tag_list = [str(tag) for tag in meta.get("tags", [])]

    article_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "TechArticle",
            "headline": str(meta["title"]),
            "description": str(meta["description"]),
            "datePublished": str(meta["published"]),
            "dateModified": str(meta.get("updated", meta["published"])),
            "articleSection": str(meta.get("category", "Writeup")),
            "keywords": ", ".join(tag_list),
            "image": "../../assets/images/avatar.webp",
            "author": {
                "@type": "Person",
                "name": "Soufiane Hachimi",
                "alternateName": "ryuk0x01",
            },
            "publisher": {
                "@type": "Person",
                "name": "Soufiane Hachimi",
                "alternateName": "ryuk0x01",
            },
        },
        indent=2,
        ensure_ascii=False,
    )
    tag_meta = "".join(
        f'\n  <meta property="article:tag" content="{html.escape(tag)}" />' for tag in tag_list
    )


    def pager(entry: dict | None, direction: str) -> str:
        if not entry:
            return f'<span class="pager__empty">{direction}</span>'
        label = "Newer" if direction == "newer" else "Older"
        return (
            f'<a class="pager__link pager__link--{direction}" href="../{entry["slug"]}/">'
            f'<span class="pager__label">{label}</span>'
            f'<span class="pager__title">{html.escape(str(entry["title"]))}</span>'
            "</a>"
        )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} — ryuk0x01</title>
  <meta name="description" content="{description}" />
  <meta name="color-scheme" content="dark light" />
  <meta name="theme-color" id="themeColor" content="#080808" />
  {THEME_INIT}
  <link rel="icon" href="../../assets/favicon.svg" type="image/svg+xml" />

  <meta property="og:type" content="article" />
  <meta property="og:site_name" content="ryuk0x01" />
  <meta property="og:title" content="{title} — ryuk0x01" />
  <meta property="og:description" content="{description}" />
  <meta property="og:image" content="../../assets/images/avatar.webp" />
  <meta property="article:published_time" content="{meta['published']}" />
  <meta property="article:section" content="{category}" />{tag_meta}
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{title} — ryuk0x01" />
  <meta name="twitter:description" content="{description}" />
  <meta name="twitter:image" content="../../assets/images/avatar.webp" />
  <meta name="twitter:creator" content="@Ryuk0x01" />

  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="../../styles.css" />
  <link rel="stylesheet" href="../../tools/pygments.css" />

  <script type="application/ld+json">
{article_ld}
  </script>
</head>
<body id="top" data-root="../../">
  <a class="skip-link" href="#main">Skip to content</a>
  <div class="progress" aria-hidden="true"><span id="progressBar"></span></div>

  <header class="nav" id="nav">
    <div class="container nav__inner">
      <a href="../../index.html" class="brand" aria-label="ryuk0x01 — home">
        <span class="brand__mark" aria-hidden="true"></span>
        <span class="brand__name">ryuk0x01</span>
      </a>
      <nav class="nav__links" id="navLinks" aria-label="Main">
        <a href="../../index.html#about" class="nav__link">About</a>
        <a href="../../index.html#expertise" class="nav__link">Expertise</a>
        <a href="../../index.html#work" class="nav__link">Work</a>
        <a href="../" class="nav__link is-current">Writeups</a>
        <a href="../../index.html#contact" class="nav__link">Contact</a>
        <div class="nav__foot">
          <a href="mailto:ryuk0x01@gmail.com">ryuk0x01@gmail.com</a>
          <span>Oujda, Morocco</span>
        </div>
      </nav>
      <div class="nav__end">
        {NAV_TOOLS}
        <a href="mailto:ryuk0x01@gmail.com" class="nav__mail">Email <span aria-hidden="true">↗</span></a>
        <button class="nav__burger" id="burger" aria-label="Open menu" aria-expanded="false" aria-controls="navLinks">
          <span></span><span></span>
        </button>
      </div>
    </div>
  </header>

  <main id="main" class="doc">
    <div class="container">
      <nav class="doc__crumbs" aria-label="Breadcrumb">
        <a href="../../index.html">Home</a><span aria-hidden="true">/</span>
        <a href="../">Writeups</a><span aria-hidden="true">/</span>
        <span aria-current="page">{category}</span>
      </nav>

      <header class="doc__head">
        <p class="doc__meta">
          <span class="doc__cat">{category}</span>
          <span><time datetime="{meta['published']}">{published}</time></span>
          <span>{minutes} min read</span>
        </p>
        <h1 class="doc__title">{title}</h1>
        <p class="doc__lede">{description}</p>
        <ul class="doc__tags">{tags}</ul>
      </header>

      <div class="doc__layout">
        <aside class="doc__aside">
          <nav class="toc" aria-label="Table of contents">
            <p class="toc__label">Contents</p>
            {toc}
          </nav>
          <a class="doc__back" href="../"><span aria-hidden="true">←</span> All writeups</a>
        </aside>

        <div class="doc__body">
          <details class="toc-mobile">
            <summary>Contents <span>{toc_count:02d} sections</span></summary>
            {toc}
          </details>

          <article class="prose">
{body}
          </article>

          <footer class="doc__foot">
            <div class="author">
              <span class="author__label">Written by</span>
              <p class="author__name"><a href="../../index.html#about">Soufiane Hachimi</a></p>
              <p class="author__bio">Offensive security researcher in Oujda, Morocco. Web application security, Active Directory and lab machines.</p>
            </div>
            <a class="btn btn--line" href="../">← All writeups</a>
          </footer>

          <nav class="pager" aria-label="More writeups">
            {pager(newer, "newer")}
            {pager(older, "older")}
          </nav>
        </div>
      </div>
    </div>
  </main>

  <footer class="footer">
    <div class="container footer__inner">
      <span>© <span id="year">2026</span> Soufiane Hachimi</span>
      <span class="footer__mid">Oujda, Morocco</span>
      <a href="#top">Back to top <span aria-hidden="true">↑</span></a>
    </div>
  </footer>
  <script src="../../script.js"></script>
</body>
</html>
"""


def main() -> None:
    entries = []
    for source in sorted(SOURCE_DIR.glob("*.md")):
        meta, text = parse_front_matter(source.read_text(encoding="utf-8"))
        if not meta or meta.get("draft"):
            continue
        entries.append({"meta": meta, "text": text, "source": source})

    entries.sort(key=lambda item: str(item["meta"]["published"]), reverse=True)

    summaries = []
    for index, entry in enumerate(entries):
        meta = entry["meta"]
        text = convert_alerts(entry["text"])
        languages = FENCE.findall(entry["text"])

        md = markdown.Markdown(
            extensions=["extra", "sane_lists", "toc", "codehilite", "md_in_html"],
            extension_configs={
                "codehilite": {"guess_lang": False, "css_class": "codehilite"},
                "toc": {"permalink": False},
            },
        )
        rendered = md.convert(text)
        rendered = decorate(rendered, languages)
        toc = build_toc(getattr(md, "toc_tokens", []))
        minutes = reading_time(rendered)

        newer = entries[index - 1] if index > 0 else None
        older = entries[index + 1] if index + 1 < len(entries) else None
        page = article_page(
            meta,
            rendered,
            toc,
            minutes,
            newer["meta"] if newer else None,
            older["meta"] if older else None,
        )

        target = SOURCE_DIR / str(meta["slug"]) / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page, encoding="utf-8")
        summaries.append((meta["slug"], minutes, len(toc.split("<li>")) - 1))

    print("Built", len(entries), "writeup pages")
    for slug, minutes, sections in summaries:
        print(f"  {slug:<20} {minutes:>2} min  {sections} sections")

    css = HtmlFormatter(style="monokai").get_style_defs(".codehilite")
    (ROOT / "tools" / "pygments.css").write_text(css + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
