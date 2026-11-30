from dataclasses import dataclass, field
from pathlib import Path

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.pack.pipeline import PackOptions, run_pack
from app_anything.project.loader import load
from app_anything.spec.reflect.fields import cli_positional, doc


@dataclass(frozen=True, slots=True)
class PackRequest:
    project: Path = field(default=Path(), metadata=cli_positional(doc("Project root.")))
    out: Path | None = field(default=None, metadata=doc("Package directory; defaults to dist/<id>-<version>.aapkg."))
    zip: bool = field(default=False, metadata=doc("Also write a deterministic .aapkg.zip archive."))
    allow_errors: bool = field(default=False, metadata=doc("Package even when checks find problems."))
    dynamic: bool = field(default=False, metadata=doc("Run dynamic rules before packing."))


@operation("pack", "Build a deterministic .aapkg package from the project")
def run(request: PackRequest, context: OperationContext) -> OperationResult:
    project = load(request.project, context.catalog)
    options = PackOptions(
        out=request.out,
        zip=request.zip,
        allow_errors=request.allow_errors,
        dynamic=request.dynamic,
    )
    out_dir = run_pack(project, context.catalog, options, context.ports, context.events)
    document: dict[str, JsonValue] = {"package": str(out_dir)}
    if request.zip:
        document["zip"] = str(out_dir.with_suffix(".aapkg.zip"))
    return OperationResult(
        exit_code=0,
        document=document,
        text=f"packed {out_dir}",
    )


__all__ = ["PackRequest", "run"]
