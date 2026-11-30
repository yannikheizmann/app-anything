from collections.abc import Iterator

from app_anything.checks.engine import CheckContext
from app_anything.checks.rule import Finding, Phase, RuleMeta, Severity, has_backend, rule
from app_anything.host.probe import ProbeResult
from app_anything.spec.values import RuleId


@rule(
    RuleMeta(
        id=RuleId("AA301"),
        title="No writes inside the project tree during a run",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="The installed app folder is read-only; writes into it fail on every target (contract B4).",
        fix="Write under APP_DATA_DIR; treat the project tree as immutable.",
        contract="B4",
    )
)
def no_project_writes(ctx: CheckContext) -> Iterator[Finding]:
    probe = ctx.fact(ProbeResult)
    for relative in probe.project_writes:
        yield ctx.fail(None, f"backend wrote into the project tree: {relative}")


@rule(
    RuleMeta(
        id=RuleId("AA302"),
        title="No writes outside APP_DATA_DIR",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale=(
            "Writing into the user's home directory from nowhere breaks data hygiene and sandboxing (contract B4)."
        ),
        fix="Write only under APP_DATA_DIR and folders the user granted through config.",
        contract="B4",
    )
)
def no_home_writes(ctx: CheckContext) -> Iterator[Finding]:
    probe = ctx.fact(ProbeResult)
    if probe.home_writes:
        yield ctx.fail(None, f"backend wrote {probe.home_writes} files outside APP_DATA_DIR during the probe")


__all__ = ["no_home_writes", "no_project_writes"]
