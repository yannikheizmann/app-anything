import dataclasses
from dataclasses import fields as dataclass_fields
from typing import TYPE_CHECKING

from app_anything.kernel.catalog import Catalog
from app_anything.spec.reflect.fields import field_doc
from app_anything.spec.reflect.requests import request_fields

if TYPE_CHECKING:
    from app_anything.operations.base import OperationSpec

PATH = "docs/reference/operations.md"

_HEADER = """# Operations

Generated from the operation modules; do not edit. Run `app-anything docs` to refresh.

Every operation takes a frozen request dataclass; the CLI flags, MCP tools and this page
derive from the same metadata.

"""


def render(catalog: Catalog, specs: tuple["OperationSpec", ...]) -> str:
    lines = [_HEADER]
    for spec in specs:
        lines.append(f"## {spec.name}\n\n{spec.summary}\n\n")
        lines.append("```\n")
        for name, _annotation, metadata in request_fields(spec.request):
            suffix = "" if _is_required(spec.request, name) else " (optional)"
            lines.append(f"{name}: {field_doc(metadata)}{suffix}\n")
        lines.append("```\n\n")
    return "".join(lines)


def _is_required(request: type, name: str) -> bool:
    for field in dataclass_fields(request):
        if field.name == name:
            return field.default is dataclasses.MISSING and field.default_factory is dataclasses.MISSING
    return True
