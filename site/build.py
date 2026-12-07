# why: markdown-it-py is installed only by the Pages workflow; app-anything keeps zero runtime dependencies

from __future__ import annotations

import html
import posixpath
import re
import shutil
import sys
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
GITHUB = "https://github.com/yannikheizmann/app-anything"
BASE = "https://yannikheizmann.github.io/app-anything"
SKIP_FROM_SITE = {"build.py", "__pycache__"}
SPRITE = re.search(r'<svg class="sprite".*?</svg>', (SITE / "index.html").read_text(encoding="utf-8"), re.S)[0]

GROUPS = [
    ("docs/tutorials", "all-tutorials", "Tutorials"),
    ("docs/how-to", "all-how-to", "How-to guides"),
    ("docs/explanation", "all-explanation", "Explanation"),
    ("docs/reference", "all-reference", "Reference"),
    ("spec", "all-spec", "Specification"),
    ("spec/generated", "all-spec-generated", "Specification, generated"),
]


class BuildError(Exception):
    pass


def out_path(src: str) -> str:
    """Repo-relative source path to artifact-relative output path."""
    if src == "docs/README.md":
        return "docs/index.html"
    if src.startswith("spec/"):
        src = "docs/" + src
    return src[:-3] + ".html" if src.endswith(".md") else src


def collect() -> tuple[list[str], list[str]]:
    pages, files = [], []
    for top in ("docs", "spec"):
        for path in sorted((ROOT / top).rglob("*")):
            if path.is_dir() or path.name.startswith("."):
                continue
            rel = path.relative_to(ROOT).as_posix()
            (pages if path.suffix == ".md" else files).append(rel)
    return pages, files


def group_of(src: str) -> str | None:
    folder = posixpath.dirname(src)
    for prefix, _, _ in GROUPS:
        if folder == prefix:
            return prefix
    return None


def slugify(text: str, seen: dict[str, int]) -> str:
    slug = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
    count = seen.get(slug, 0)
    seen[slug] = count + 1
    return slug if count == 0 else f"{slug}-{count}"


def inline_text(token) -> str:
    return "".join(child.content for child in token.children or [] if child.type in ("text", "code_inline"))


class Renderer:
    def __init__(self, pages: list[str], files: list[str]) -> None:
        self.targets = {src: out_path(src) for src in pages + files}
        self.dirs = {"docs": "docs/index.html", "spec": "docs/index.html#all-spec"}
        for prefix, anchor, _ in GROUPS:
            self.dirs[prefix] = f"docs/index.html#{anchor}"
        self.md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
        self.github_links: list[tuple[str, str]] = []

    def rewrite(self, href: str, src: str) -> str:
        if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("#"):
            return href
        path, _, fragment = href.partition("#")
        target = posixpath.normpath(posixpath.join(posixpath.dirname(src), path))
        if target.startswith(".."):
            raise BuildError(f"{src}: link {href!r} leaves the repository")
        here = posixpath.dirname(out_path(src))
        anchor = f"#{fragment}" if fragment else ""
        if target in self.targets:
            return posixpath.relpath(self.targets[target], here) + anchor
        if target in self.dirs:
            mapped, _, dir_anchor = self.dirs[target].partition("#")
            return posixpath.relpath(mapped, here) + (anchor or (f"#{dir_anchor}" if dir_anchor else ""))
        on_disk = ROOT / target
        if not on_disk.exists():
            raise BuildError(f"{src}: link {href!r} points to {target}, which does not exist")
        kind = "tree" if on_disk.is_dir() else "blob"
        self.github_links.append((src, target))
        return f"{GITHUB}/{kind}/main/{target}{anchor}"

    def render(self, src: str) -> tuple[str, str]:
        text = (ROOT / src).read_text(encoding="utf-8")
        tokens = self.md.parse(text)
        seen: dict[str, int] = {}
        title = None
        for index, token in enumerate(tokens):
            if token.type == "heading_open":
                heading = inline_text(tokens[index + 1])
                token.attrSet("id", slugify(heading, seen))
                if title is None and token.tag == "h1":
                    title = heading
            if token.children:
                for child in token.children:
                    if child.type == "link_open":
                        child.attrSet("href", self.rewrite(child.attrGet("href") or "", src))
                    elif child.type == "image":
                        child.attrSet("src", self.rewrite(child.attrGet("src") or "", src))
        body = self.md.renderer.render(tokens, self.md.options, {})
        return title or posixpath.basename(src), body


def nav(pages: list[str], titles: dict[str, str], current: str, here: str) -> str:
    def item(src: str) -> str:
        cls = ' class="is-current"' if src == current else ""
        href = posixpath.relpath(out_path(src), here)
        return f'<li><a{cls} href="{href}">{html.escape(titles[src])}</a></li>'

    parts = ['<p class="docnav__k">Start</p><ul>', item("docs/README.md"), "</ul>"]
    for prefix, _, label in GROUPS:
        members = [src for src in pages if group_of(src) == prefix]
        if members:
            parts.append(f'<p class="docnav__k">{html.escape(label)}</p><ul>')
            parts.extend(item(src) for src in members)
            parts.append("</ul>")
    others = ungrouped(pages)
    if others:
        parts.append('<p class="docnav__k">Other</p><ul>')
        parts.extend(item(src) for src in others)
        parts.append("</ul>")
    return "".join(parts)


def ungrouped(sources: list[str]) -> list[str]:
    return [src for src in sources if src != "docs/README.md" and group_of(src) is None]


def tree(pages: list[str], files: list[str], titles: dict[str, str]) -> str:
    here = "docs"
    parts = [
        '<section class="doctree"><h2 id="every-page">Every page</h2>',
        "<p>Rendered from <code>docs/</code> and <code>spec/</code> on <code>main</code>.</p>",
    ]
    for prefix, anchor, label in GROUPS:
        members = [src for src in pages + files if posixpath.dirname(src) == prefix]
        if not members:
            continue
        parts.append(f'<h3 id="{anchor}">{html.escape(label)} <small>{prefix}/</small></h3><ul>')
        for src in members:
            href = posixpath.relpath(out_path(src), here)
            name = titles.get(src, posixpath.basename(src))
            raw = "" if src in titles else " <small>raw file</small>"
            gh = f'<a class="doctree__gh" href="{GITHUB}/blob/main/{src}">source</a>'
            parts.append(f'<li><a href="{href}">{html.escape(name)}</a>{raw} {gh}</li>')
        parts.append("</ul>")
    others = ungrouped(pages + files)
    if others:
        parts.append('<h3 id="all-other">Other</h3><ul>')
        for src in others:
            href = posixpath.relpath(out_path(src), here)
            parts.append(f'<li><a href="{href}">{html.escape(titles.get(src, src))}</a> <small>{src}</small></li>')
        parts.append("</ul>")
    parts.append(
        '<h3 id="on-github">On GitHub</h3><ul>'
        f'<li><a href="{GITHUB}/blob/main/README.md">README</a>, including the honest limits</li>'
        f'<li><a href="{GITHUB}/blob/main/skills/app-anything-port/SKILL.md">Porting skill</a> for agents</li>'
        f'<li><a href="{GITHUB}/tree/main/demos">Demos</a>: the five recipes</li>'
        "</ul></section>"
    )
    return "".join(parts)


def page(title: str, body: str, sidebar: str, src: str, here: str) -> str:
    root = posixpath.relpath(".", here)

    home, styles, docs_css = (posixpath.join(root, name) for name in ("index.html", "styles.css", "docs.css"))
    favicon, trailer = posixpath.join(root, "assets/favicon.svg"), posixpath.join(root, "trailer.html")
    docs_home = posixpath.relpath("docs/index.html", here)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="google-site-verification" content="_iFYA-hwaVcg2gfrTExQ4PJ3Ib7UqwWA1s3osXHpQj8">
  <title>{html.escape(title)} · app-anything docs</title>
  <meta name="description" content="{html.escape(title)} in the app-anything documentation: turn any web app into an app — one format, conformance rules, and creators for desktop, web and mobile.">
  <meta name="theme-color" content="#FFFFFF">
  <meta property="og:title" content="{html.escape(title)} · app-anything docs">
  <meta property="og:description" content="Turn any web app into an app: one versioned app format, a conformance rule catalogue, and creators for desktop, web and mobile.">
  <meta property="og:type" content="website">
  <meta property="og:image" content="{BASE}/assets/social-preview.png">
  <meta property="og:image:width" content="1280">
  <meta property="og:image:height" content="640">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="{posixpath.join(root, 'favicon.ico')}" sizes="48x48">
  <link rel="icon" href="{favicon}" type="image/svg+xml">
  <link rel="stylesheet" href="{styles}">
  <link rel="stylesheet" href="{docs_css}">
</head>
<body class="docs">
{SPRITE}
<header class="bar">
  <div class="bar__inner">
    <a class="brand" href="{home}" aria-label="app-anything, home">
      <svg class="mark" aria-hidden="true"><use href="#mark"/></svg>
      <span class="wordmark">app-anything</span>
    </a>
    <nav class="bar__links" aria-label="Site">
      <a href="{home}">Home</a>
      <a class="is-current" href="{docs_home}">Docs</a>
      <a href="{trailer}">Trailer</a>
    </nav>
    <a class="bar__gh" href="{GITHUB}">GitHub<svg class="icon"><use href="#i-arrow"/></svg></a>
  </div>
</header>
<div class="docwrap">
  <nav class="docnav" aria-label="Documentation">{sidebar}</nav>
  <main class="prose">
{body}
    <p class="docsrc">Rendered from <a href="{GITHUB}/blob/main/{src}"><code>{src}</code></a> on <code>main</code>.</p>
  </main>
</div>
</body>
</html>
"""


def build(out: Path) -> None:
    if ROOT.is_relative_to(out) or out.is_relative_to(SITE) or out.is_relative_to(ROOT / "docs"):
        raise BuildError(f"refusing to write the artifact to {out}; pick an empty output directory")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE, out, ignore=lambda _dir, names: [n for n in names if n in SKIP_FROM_SITE])

    pages, files = collect()
    renderer = Renderer(pages, files)
    rendered = {src: renderer.render(src) for src in pages}
    titles = {src: title for src, (title, _) in rendered.items()}
    titles["docs/README.md"] = "Overview"

    for src, (title, body) in rendered.items():
        target = out / out_path(src)
        here = posixpath.dirname(out_path(src))
        full = body + tree(pages, files, titles) if src == "docs/README.md" else body
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page(title, full, nav(pages, titles, src, here), src, here), encoding="utf-8")
    for src in files:
        target = out / out_path(src)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / src, target)

    others = ungrouped(pages + files)

    urls = [BASE + "/", BASE + "/trailer.html"] + [f"{BASE}/{out_path(src)}" for src in pages]
    entries = "".join(f"  <url><loc>{url}</loc></url>\n" for url in sorted(urls))
    (out / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{entries}</urlset>\n',
        encoding="utf-8",
    )
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
        encoding="utf-8",
    )

    print(f"rendered {len(pages)} markdown pages, copied {len(files)} raw files into {out}")
    for src in pages + files:
        print(f"  {src} -> {out_path(src)}")
    print(f"{len(renderer.github_links)} links point to GitHub (outside docs/ and spec/)")
    if others:
        print("note: listed under Other (no folder group):", ", ".join(others))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python site/build.py OUT_DIR")
    try:
        build(Path(sys.argv[1]).resolve())
    except BuildError as error:
        sys.exit(f"error: {error}")
