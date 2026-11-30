from dataclasses import dataclass, field
from pathlib import Path

from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.project.loader import merged_document, migrations_of
from app_anything.spec.constants import FORMAT_DIR, MANIFEST_NAME
from app_anything.spec.migrations import upgrade_document
from app_anything.spec.reflect.encode import canonical_json
from app_anything.spec.reflect.fields import cli_positional, doc
from app_anything.spec.versions import current_format


@dataclass(frozen=True, slots=True)
class UpgradeRequest:
    project: Path = field(default=Path(), metadata=cli_positional(doc("Project root.")))
    dry_run: bool = field(default=False, metadata=doc("Show the target version without writing."))


@operation("upgrade", "Migrate the manifest to the current format version")
def run(request: UpgradeRequest, context: OperationContext) -> OperationResult:
    root = request.project
    tree, _provenance = merged_document(root, context.catalog)
    raw = tree.get("format")
    before = str(raw) if isinstance(raw, str) else "unknown"
    after = str(current_format())
    if before == after:
        return OperationResult(
            exit_code=0,
            document={"changed": False, "from": before, "to": after},
            text=f"manifest is already at format {after}",
        )
    upgraded = upgrade_document(tree, migrations_of(context.catalog))
    target_path = root / FORMAT_DIR / MANIFEST_NAME
    if not request.dry_run:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(canonical_json(upgraded), encoding="utf-8")
    return OperationResult(
        exit_code=0,
        document={"changed": True, "from": before, "to": after, "path": str(target_path)},
        text=f"upgraded format {before} to {after} at {target_path}",
    )


__all__ = ["UpgradeRequest", "run"]
