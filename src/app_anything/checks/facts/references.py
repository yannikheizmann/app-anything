import re
from dataclasses import dataclass
from html.parser import HTMLParser

from app_anything.checks.facts.base import FrontendFiles, fact
from app_anything.project.project import Project

_ESSENTIAL_ATTRS = {
    "img": {"src", "srcset"},
    "script": {"src"},
    "link": {"href"},
    "source": {"src", "srcset"},
}
_REMOTE = re.compile(r"^https?://")
_LOCALHOST = re.compile(r"((?:localhost|127\.0\.0\.1):\d+)")
_FETCH = re.compile(r"""(?:fetch|\.open)\(\s*["']([^"']+)["']""")
_CSS_URL = re.compile(r"""url\(\s*["']?([^)"']+)["']?\s*\)""")
_EVAL = re.compile(r"\beval\s*\(")


class _Reference:
    __slots__ = ("essential", "file", "kind", "line", "url")

    def __init__(self, url: str, file: str, line: int, essential: bool, kind: str) -> None:
        self.url = url
        self.file = file
        self.line = line
        self.essential = essential
        self.kind = kind


class _Scanner(HTMLParser):
    def __init__(self, file: str, out: list[_Reference]) -> None:
        super().__init__(convert_charrefs=True)
        self.file = file
        self.out = out
        self._inline_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        essential_attrs = _ESSENTIAL_ATTRS.get(tag, set())
        for name, value in attrs:
            if value is None:
                continue
            if name.startswith("on") and name not in ("once",):
                self.out.append(_Reference(f"inline handler {name}", self.file, self.getpos()[0], True, "inline"))
            if name in essential_attrs:
                for url in _srcset_urls(value) if name == "srcset" else [value]:
                    self.out.append(_Reference(url, self.file, self.getpos()[0], True, tag))
            elif name == "href" and tag == "a":
                self.out.append(_Reference(value, self.file, self.getpos()[0], False, "anchor"))
        if tag == "script" and not dict(attrs).get("src"):
            self._inline_depth = self.getpos()[0]

    def handle_data(self, data: str) -> None:
        if self._inline_depth:
            if _EVAL.search(data):
                self.out.append(_Reference("eval", self.file, self._inline_depth, True, "eval"))
            for match in _FETCH.finditer(data):
                self.out.append(_Reference(match.group(1), self.file, self._inline_depth, True, "fetch"))
            self._inline_depth = 0


def _srcset_urls(value: str) -> list[str]:
    urls = []
    for candidate in value.split(","):
        url = candidate.strip().split(" ")[0]
        if url:
            urls.append(url)
    return urls


def _scan_text(file: str, text: str, pattern: "re.Pattern[str]", kind: str, out: list[_Reference]) -> None:
    for match in pattern.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        out.append(_Reference(match.group(1), file, line, True, kind))


@dataclass(frozen=True)
class FrontendReferences:
    root_absolute: tuple[_Reference, ...]
    hardcoded_hosts: tuple[_Reference, ...]
    remote: tuple[_Reference, ...]
    missing_local: tuple[_Reference, ...]
    inline_handlers: tuple[_Reference, ...]
    evals: tuple[_Reference, ...]


@fact
def frontend_references(project: Project, files: FrontendFiles) -> FrontendReferences:
    references: list[_Reference] = []
    for rel in files.files:
        path = files.dist / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if rel.endswith(".html"):
            _Scanner(rel, references).feed(text)
        elif rel.endswith(".css"):
            _scan_text(rel, text, _CSS_URL, "css-url", references)
            _scan_text(rel, text, _FETCH, "fetch", references)
        elif rel.endswith(".js") or rel.endswith(".mjs"):
            _scan_text(rel, text, _FETCH, "fetch", references)
        _scan_text(rel, text, _LOCALHOST, "localhost", references)
        match = _EVAL.search(text)
        if rel.endswith((".js", ".mjs")) and match is not None:
            line = text.count("\n", 0, match.start()) + 1
            references.append(_Reference("eval", rel, line, True, "eval"))
    return _classify(references, files)


def _classify(references: list[_Reference], files: FrontendFiles) -> FrontendReferences:
    buckets = _Buckets()
    for ref in _unique(references):
        buckets.add(ref, files)
    return buckets.result()


def _unique(references: list[_Reference]) -> list[_Reference]:
    seen: set[tuple[str, str, int]] = set()
    result: list[_Reference] = []
    for ref in references:
        marker = (ref.url, ref.file, ref.line)
        if marker in seen:
            continue
        seen.add(marker)
        result.append(ref)
    return result


class _Buckets:
    def __init__(self) -> None:
        self.root_absolute: list[_Reference] = []
        self.hardcoded_hosts: list[_Reference] = []
        self.remote: list[_Reference] = []
        self.missing_local: list[_Reference] = []
        self.inline_handlers: list[_Reference] = []
        self.evals: list[_Reference] = []

    def add(self, ref: _Reference, files: FrontendFiles) -> None:
        if ref.kind == "inline":
            self.inline_handlers.append(ref)
        elif ref.kind == "eval":
            self.evals.append(ref)
        elif ref.kind == "localhost":
            self._hardcoded(ref)
        elif _REMOTE.match(ref.url):
            self._remote(ref)
        elif ref.url.startswith("/"):
            self._root_absolute(ref, files)
        else:
            self._local(ref, files)

    def _hardcoded(self, ref: _Reference) -> None:
        if ":" in ref.url.split("/")[0]:
            self.hardcoded_hosts.append(ref)

    def _remote(self, ref: _Reference) -> None:
        if ref.essential:
            self.remote.append(ref)

    def _root_absolute(self, ref: _Reference, files: FrontendFiles) -> None:
        self.root_absolute.append(ref)
        self._missing(ref, files)

    def _local(self, ref: _Reference, files: FrontendFiles) -> None:
        if not ref.url.startswith(("data:", "mailto:", "tel:", "#", "javascript:")):
            self._missing(ref, files)

    def _missing(self, ref: _Reference, files: FrontendFiles) -> None:
        if ref.kind != "fetch" and not _resolve_local(ref.url, files):
            self.missing_local.append(ref)

    def result(self) -> FrontendReferences:
        return FrontendReferences(
            root_absolute=tuple(self.root_absolute),
            hardcoded_hosts=tuple(self.hardcoded_hosts),
            remote=tuple(self.remote),
            missing_local=tuple(self.missing_local),
            inline_handlers=tuple(self.inline_handlers),
            evals=tuple(self.evals),
        )


def _resolve_local(url: str, files: FrontendFiles) -> bool:
    clean = url.split("#", maxsplit=1)[0].split("?", maxsplit=1)[0]
    if not clean:
        return True
    candidate = (files.dist / clean.lstrip("/")).resolve()
    try:
        candidate.relative_to(files.dist.resolve())
    except ValueError:
        return False
    if candidate.is_file():
        return True
    return (files.dist / clean.rstrip("/")).is_dir() or (files.dist / clean.rstrip("/") / "index.html").is_file()


__all__ = ["FrontendReferences", "frontend_references"]
