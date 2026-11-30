from typing import TYPE_CHECKING

from app_anything.kernel.catalog import Catalog
from app_anything.spec.reflect.fields import field_doc
from app_anything.spec.reflect.requests import positional_fields, request_fields

if TYPE_CHECKING:
    from app_anything.operations.base import OperationSpec

PATH = "docs/reference/cli.md"

_HEADER = """# Command line reference

Generated from the operation modules; do not edit. Run `app-anything docs` to refresh.

"""


def render(catalog: Catalog, specs: tuple["OperationSpec", ...]) -> str:
    lines = [_HEADER]
    for spec in specs:
        positionals = positional_fields(spec.request)
        usage = " ".join([f"app-anything {spec.name}", *[f"<{name}>" for name in positionals]])
        lines.append(f"## {usage}\n\n{spec.summary}\n\n")
        for name, _annotation, metadata in request_fields(spec.request):
            flag = name.replace("_", "-")
            description = field_doc(metadata)
            if name in positionals:
                lines.append(f"- `{name}`: {description}\n")
            else:
                lines.append(f"- `--{flag}`: {description}\n")
        lines.append("\n")
    return "".join(lines)
