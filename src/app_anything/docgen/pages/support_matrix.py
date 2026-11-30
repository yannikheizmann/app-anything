from app_anything.creators.selection import describe_all
from app_anything.kernel.catalog import Catalog
from app_anything.spec.capabilities import current_set
from app_anything.spec.compat import Support

PATH = "docs/reference/support-matrix.md"

_HEADER = """# Support matrix

Generated from the registered creators; do not edit. Run `app-anything docs` to refresh.

"""


def render(catalog: Catalog) -> str:
    creators = sorted(describe_all(catalog).items())
    members = current_set().members
    lines = [_HEADER]
    header = "| capability | " + " | ".join(identifier for identifier, _info in creators) + " |"
    lines.append(header + "\n")
    lines.append("|---" * (len(creators) + 1) + "|\n")
    for member in members:
        cells = []
        for _identifier, info in creators:
            support = info.offers.get(member.id)
            cells.append(support.level.value if support is not None else Support.NONE.value)
        lines.append(f"| {member.id} | " + " | ".join(cells) + " |\n")
    lines.append("\n")
    for identifier, info in creators:
        lines.append(f"## {identifier}\n\n")
        lines.append(f"version {info.version}, capability set {info.capability_set}, targets: ")
        lines.append(", ".join(sorted(info.targets)) + "\n\n")
        for capability, support in sorted(info.offers.items(), key=lambda item: str(item[0])):
            note = f" — {support.note}" if support.note else ""
            lines.append(f"- `{capability}`: {support.level.value}{note}\n")
        lines.append("\n")
    return "".join(lines)
