from dataclasses import dataclass, field
from pathlib import Path

from app_anything.docgen import generate
from app_anything.operations.base import OperationContext, OperationResult, all_operations, operation
from app_anything.spec.reflect.fields import cli_positional, doc


@dataclass(frozen=True, slots=True)
class DocsRequest:
    project: Path = field(default=Path(), metadata=cli_positional(doc("Repository root to write docs into.")))


@operation("docs", "Regenerate the generated documentation", mcp=False)
def run(request: DocsRequest, context: OperationContext) -> OperationResult:
    written = generate(request.project, context.catalog, all_operations())
    names = sorted(str(path) for path in written)
    return OperationResult(
        exit_code=0,
        document={"written": names},
        text="\n".join(f"wrote {name}" for name in names),
    )


__all__ = ["DocsRequest", "run"]
