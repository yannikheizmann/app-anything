from collections.abc import Iterator

from app_anything.checks.engine import CheckContext
from app_anything.checks.facts.target import TargetAssessment
from app_anything.checks.rule import Finding, Phase, RuleMeta, Severity, rule, target_requested
from app_anything.spec.values import RuleId


@rule(
    RuleMeta(
        id=RuleId("AA601"),
        title="A creator can build the requested target with every required capability",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        applies=target_requested(),
        rationale=(
            "Like an ONNX runtime without an operator: mismatches must be reported before any build work happens."
        ),
        fix="Drop the unsupported capability, or install a creator that offers it for this target.",
    )
)
def target_buildable(ctx: CheckContext) -> Iterator[Finding]:
    assessment = ctx.fact(TargetAssessment)
    if not assessment.target:
        return
    if not assessment.candidates:
        yield ctx.fail(None, f"no installed creator builds {assessment.target}")
        return
    if not assessment.any_ok:
        for candidate in assessment.candidates:
            detail = ", ".join(candidate.missing) or ", ".join(candidate.partial) or "unknown"
            yield ctx.fail(None, f"{candidate.creator} cannot build {assessment.target}: missing {detail}")


@rule(
    RuleMeta(
        id=RuleId("AA602"),
        title="Partial capability support is reported",
        severity=Severity.INFO,
        phase=Phase.STATIC,
        applies=target_requested(),
        rationale=(
            "A creator that supports a capability only partially builds a degraded app; the author "
            "must know before building."
        ),
        fix="Read the notes and decide whether the degradation is acceptable for this target.",
    )
)
def partial_support_visible(ctx: CheckContext) -> Iterator[Finding]:
    assessment = ctx.fact(TargetAssessment)
    if not assessment.target:
        return
    for candidate in assessment.candidates:
        for detail in candidate.partial:
            yield ctx.note(None, f"{candidate.creator}: {detail}")


__all__ = ["partial_support_visible", "target_buildable"]
