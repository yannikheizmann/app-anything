from dataclasses import dataclass, field
from pathlib import Path

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.project.detect.engine import manifest_tree, plan
from app_anything.project.detect.proposal import Question
from app_anything.spec.constants import FORMAT_DIR, MANIFEST_NAME
from app_anything.spec.manifest import Manifest, validate
from app_anything.spec.reflect.decode import decode
from app_anything.spec.reflect.encode import canonical_json, encode
from app_anything.spec.reflect.fields import cli_positional, doc


@dataclass(frozen=True, slots=True)
class InitRequest:
    project: Path = field(default=Path(), metadata=cli_positional(doc("Project root.")))
    answer: tuple[str, ...] = field(default=(), metadata=doc("Resolve a question, like 'id=com.example.app'."))


@operation("init", "Detect the project and write app-anything/manifest.json")
def run(request: InitRequest, context: OperationContext) -> OperationResult:
    root = request.project
    target_path = root / FORMAT_DIR / MANIFEST_NAME
    if target_path.is_file():
        return _exists(target_path)
    values, questions = plan(root, context.catalog, request.answer)
    if questions:
        return _questions(questions, values)
    manifest = decode(Manifest, manifest_tree(values))
    validate(manifest)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(canonical_json(manifest), encoding="utf-8")
    return OperationResult(
        exit_code=0,
        document={"written": True, "path": str(target_path), "manifest": encode(manifest)},
        text=f"wrote {target_path}",
    )


def _exists(target_path: Path) -> OperationResult:
    return OperationResult(
        exit_code=1,
        document={"written": False, "path": str(target_path), "exists": True},
        text=f"{target_path} already exists; delete it to re-run init",
    )


def _questions(questions: tuple[Question, ...], values: dict[str, JsonValue]) -> OperationResult:
    lines = ["answer these with --answer path=value:"]
    for question in questions:
        choices = " or ".join(f"'{value}'" for value, _evidence, _confidence in question.choices) or "any value"
        lines.append(f"  {question.path}: {choices}")
    return OperationResult(
        exit_code=0,
        document={
            "written": False,
            "questions": [question.render() for question in questions],
            "detected": dict(sorted(values.items())),
        },
        text="\n".join(lines),
    )


__all__ = ["InitRequest", "run"]
