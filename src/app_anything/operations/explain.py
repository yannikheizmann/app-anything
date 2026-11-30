import re
from dataclasses import dataclass, field

from app_anything.checks.engine import rule_entries
from app_anything.kernel.errors import ERROR_CLASSES, UsageError
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.spec.capabilities import current_set, is_vendor
from app_anything.spec.contract import CONTRACT_RULES
from app_anything.spec.reflect.fields import cli_positional, doc
from app_anything.spec.values import RuleId


@dataclass(frozen=True, slots=True)
class ExplainRequest:
    topic: str = field(metadata=cli_positional(doc("Rule id, capability id, error code or contract clause.")))


@operation("explain", "Explain a rule, capability, error code or contract clause")
def run(request: ExplainRequest, context: OperationContext) -> OperationResult:
    topic = request.topic
    for explain in (_rule, _capability, _error, _contract):
        document = explain(topic, context)
        if document is not None:
            return OperationResult(exit_code=0, document=document, text=_text(document))
    raise UsageError(
        f"nothing to explain for {topic!r}",
        hint=(
            "try a rule id like 'AA104', a capability like 'fs.app-data', "
            "an error code like 'E131' or a clause like 'B4'"
        ),
    )


def _rule(topic: str, context: OperationContext) -> dict[str, JsonValue] | None:
    if not re.fullmatch(r"AA\d{3}", topic):
        return None
    entries = rule_entries(context.catalog)
    key = RuleId(topic)
    if key not in entries:
        return None
    meta = entries[key][0]
    return {
        "kind": "rule",
        "id": str(meta.id),
        "title": meta.title,
        "severity": meta.severity.value,
        "phase": meta.phase.value,
        "rationale": meta.rationale,
        "fix": meta.fix,
        "contract": meta.contract,
    }


def _capability(topic: str, context: OperationContext) -> dict[str, JsonValue] | None:
    for member in current_set().members:
        if str(member.id) == topic:
            return {
                "kind": "capability",
                "id": str(member.id),
                "summary": member.summary,
                "since": member.since,
                "vendor": is_vendor(member.id),
            }
    return None


def _error(topic: str, context: OperationContext) -> dict[str, JsonValue] | None:
    for cls in ERROR_CLASSES:
        if cls.code == topic:
            return {"kind": "error", "code": cls.code, "name": cls.__name__}
    return None


def _contract(topic: str, context: OperationContext) -> dict[str, JsonValue] | None:
    for rule in CONTRACT_RULES:
        if rule.id == topic:
            return {
                "kind": "contract",
                "id": rule.id,
                "applies_to": str(rule.applies_to),
                "statement": rule.statement,
            }
    return None


def _text(document: dict[str, JsonValue]) -> str:
    return "\n".join(f"{key}: {value}" for key, value in document.items() if value)


__all__ = ["ExplainRequest", "run"]
