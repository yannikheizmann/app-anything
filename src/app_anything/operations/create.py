from dataclasses import dataclass, field
from pathlib import Path

from app_anything.creators.base import CreateRequest as CreatorRequest
from app_anything.creators.base import real_toolchain
from app_anything.creators.selection import select
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.pack.reader import open_package
from app_anything.runtimes.cache import cache_dir
from app_anything.spec.reflect.fields import cli_positional, doc
from app_anything.spec.targets import parse_target


@dataclass(frozen=True, slots=True)
class CreateRequest:
    package: Path = field(metadata=cli_positional(doc("Package directory built by pack.")))
    creator: str = field(default="", metadata=cli_positional(doc("Creator id, like 'web'.")))
    target: str = field(default="web", metadata=cli_positional(doc("Target to build for.")))
    out: Path = field(default=Path("dist"), metadata=doc("Directory that receives the artifacts."))


@operation("create", "Build installable artifacts from a package")
def run(request: CreateRequest, context: OperationContext) -> OperationResult:
    target = parse_target(request.target)
    package = open_package(request.package)
    identifier, creator = select(context.catalog, target, package.manifest.requires, request.creator or None)
    result = creator.create(
        CreatorRequest(
            package_path=package.root,
            target=target,
            out_dir=request.out,
        ),
        real_toolchain(cache_dir()),
        context.events,
    )
    artifacts: list[JsonValue] = [
        {"path": str(artifact.path), "kind": artifact.kind, "target": artifact.target} for artifact in result.artifacts
    ]
    return OperationResult(
        exit_code=0,
        document={"creator": identifier, "artifacts": artifacts, "notes": list(result.notes)},
        text="\n".join([f"built {artifact.path}" for artifact in result.artifacts] + list(result.notes)),
    )


__all__ = ["CreateRequest", "run"]
