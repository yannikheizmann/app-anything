from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import ERROR_CLASSES

PATH = "docs/reference/errors.md"

_HEADER = """# Error codes

Generated from `kernel/errors.py`; do not edit. Run `app-anything docs` to refresh.

Exceptions mean the tool could not do its job; expected project problems are findings, not exceptions.

| Code | Exception | Anchor |
|---|---|---|
"""


def render(catalog: Catalog) -> str:
    lines = [_HEADER]
    for cls in ERROR_CLASSES:
        lines.append(f"| {cls.code} | `{cls.__name__}` | `docs/reference/errors.md#{cls.__name__}` |\n")
    return "".join(lines)
