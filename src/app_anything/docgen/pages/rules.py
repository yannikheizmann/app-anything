from app_anything.checks.engine import rule_entries
from app_anything.kernel.catalog import Catalog

PATH = "spec/generated/rules.md"

_HEADER = """# Rules

Generated from the rule catalogue; do not edit. Run `app-anything docs` to refresh.

| Id | Title | Severity | Phase | Contract | Applies |
|---|---|---|---|---|---|
"""


def render(catalog: Catalog) -> str:
    lines = [_HEADER]
    for meta, _fn in sorted(rule_entries(catalog).values(), key=lambda entry: str(entry[0].id)):
        contract = meta.contract or ""
        lines.append(
            f"| {meta.id} | {meta.title} | {meta.severity.value} | {meta.phase.value} | {contract} |"
            f" {meta.rationale} Fix: {meta.fix} |\n"
        )
    return "".join(lines)
