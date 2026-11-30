from collections.abc import Iterator

from app_anything.checks.engine import CheckContext
from app_anything.checks.rule import Finding, Phase, RuleMeta, Severity, has_backend, rule
from app_anything.host.probe import ProbeResult
from app_anything.spec.values import RuleId


@rule(
    RuleMeta(
        id=RuleId("AA401"),
        title="API rejects requests without the token",
        severity=Severity.WARNING,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale=(
            "Any local process can reach a loopback backend; the token handshake keeps other apps out (contract B7)."
        ),
        fix=(
            "Read APP_TOKEN, expect it as a query parameter on the first request, answer with an "
            "HttpOnly SameSite=Strict cookie, then require the cookie or a Bearer header."
        ),
        contract="B7",
    )
)
def token_enforced(ctx: CheckContext) -> Iterator[Finding]:
    probe = ctx.fact(ProbeResult)
    if not probe.ready:
        return
    if probe.token_status == "absent":
        yield ctx.fail(
            None,
            "backend answers requests without any token; run with --release to make this an error",
        )


@rule(
    RuleMeta(
        id=RuleId("AA402"),
        title="No wildcard Access-Control-Allow-Origin",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="A wildcard CORS header on a loopback backend lets any local web page talk to the app.",
        fix="Do not set Access-Control-Allow-Origin: * on loopback responses.",
    )
)
def no_wildcard_cors(ctx: CheckContext) -> Iterator[Finding]:
    probe = ctx.fact(ProbeResult)
    if probe.wildcard_cors:
        yield ctx.fail(None, "health response carries Access-Control-Allow-Origin: *")


__all__ = ["no_wildcard_cors", "token_enforced"]
