import inspect

from app_anything import sdk
from app_anything.kernel.catalog import Catalog

PATH = "docs/reference/sdk.md"

_HEADER = """# SDK reference

Generated from `app_anything.sdk`; do not edit. Run `app-anything docs` to refresh.

Plugins import from `app_anything.sdk` only; every symbol below is re-exported and documented there.

| Symbol | Description |
|---|---|
"""


def render(catalog: Catalog) -> str:
    lines = [_HEADER]
    for name in sorted(sdk.__all__):
        member = getattr(sdk, name, None)
        description = _description(member)
        lines.append(f"| `{name}` | {description} |\n")
    return "".join(lines)


def _description(member: object) -> str:
    document = inspect.getdoc(member)
    if document is not None:
        # why: python 3.13 renders pathlib types as pathlib._local.Path in
        # why: synthesized dataclass docstrings, which would make the generated
        # why: page version-dependent
        first = document.splitlines()[0].replace("pathlib._local.", "pathlib.")
        # why: python 3.14 dropped the "PEP 604" from the union type docstring
        return first.replace("Represent a union type", "Represent a PEP 604 union type")
    if member is None:
        return "missing re-export"
    if inspect.isclass(member):
        return f"type `{member.__name__}`"
    if inspect.isfunction(member):
        return f"function `{member.__name__}`"
    return type(member).__name__
