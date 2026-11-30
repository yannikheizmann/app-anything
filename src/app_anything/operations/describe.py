from dataclasses import dataclass, field

from app_anything.checks.engine import rule_entries
from app_anything.creators.selection import describe_all
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.spec.capabilities import CAPABILITY_SETS
from app_anything.spec.manifest import Manifest
from app_anything.spec.reflect.fields import doc
from app_anything.spec.reflect.schema import schema
from app_anything.spec.versions import SUPPORTED_FORMATS


@dataclass(frozen=True, slots=True)
class DescribeRequest:
    section: str = field(default="all", metadata=doc("capabilities, creators, rules, schema or formats."))


@operation("describe", "Describe capabilities, creators, rules, schema and format versions")
def run(request: DescribeRequest, context: OperationContext) -> OperationResult:
    sections = {
        "capabilities": _capabilities(),
        "creators": _creators(context),
        "rules": _rules(context),
        "schema": _schema(),
        "formats": _formats(),
    }
    if request.section != "all":
        if request.section not in sections:
            return OperationResult(
                exit_code=1,
                document={"unknown_section": request.section, "sections": sorted(sections)},
                text=f"unknown section {request.section!r}; available: {', '.join(sorted(sections))}",
            )
        document = {"section": request.section, request.section: sections[request.section]}
        return OperationResult(exit_code=0, document=document, text=str(sections[request.section]))
    return OperationResult(
        exit_code=0,
        document={"section": "all", **sections},
        text="\n".join(f"{name}: {_entry_count(value)} entries" for name, value in sections.items()),
    )


def _entry_count(value: JsonValue) -> int:
    if isinstance(value, dict):
        return len(value)
    if isinstance(value, list):
        return len(value)
    return 1


def _capabilities() -> JsonValue:
    return {
        str(capability_set.version): [
            {"id": str(member.id), "summary": member.summary, "since": member.since}
            for member in capability_set.members
        ]
        for capability_set in CAPABILITY_SETS
    }


def _creators(context: OperationContext) -> JsonValue:
    return {
        identifier: {
            "version": info.version,
            "targets": list(info.targets),
            "capability_set": info.capability_set,
            "offers": {str(capability): support.level.value for capability, support in info.offers.items()},
        }
        for identifier, info in sorted(describe_all(context.catalog).items())
    }


def _rules(context: OperationContext) -> JsonValue:
    return [
        {
            "id": str(meta.id),
            "title": meta.title,
            "severity": meta.severity.value,
            "phase": meta.phase.value,
            "contract": meta.contract,
        }
        for meta, _fn in sorted(rule_entries(context.catalog).values(), key=lambda entry: str(entry[0].id))
    ]


def _schema() -> JsonValue:
    return schema(Manifest)


def _formats() -> JsonValue:
    return {"supported": list(SUPPORTED_FORMATS)}


__all__ = ["DescribeRequest", "run"]
