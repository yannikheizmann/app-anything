from app_anything.kernel.catalog import Catalog
from app_anything.spec.capabilities import CAPABILITY_SETS

PATH = "spec/generated/capabilities.md"

_HEADER = """# Capability sets

Generated from `spec/capabilities.py`; do not edit. Run `app-anything docs` to refresh.

Released sets never change; new capabilities go into the next set.
"""


def render(catalog: Catalog) -> str:
    lines = [_HEADER]
    for capability_set in CAPABILITY_SETS:
        lines.append(f"\n## Set {capability_set.version}\n\n")
        lines.append("| Id | Summary | Since |\n|---|---|---|\n")
        for member in capability_set.members:
            lines.append(f"| `{member.id}` | {member.summary} | {member.since} |\n")
    return "".join(lines)
