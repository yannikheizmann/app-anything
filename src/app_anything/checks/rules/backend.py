from collections.abc import Iterator

from app_anything.checks.engine import CheckContext
from app_anything.checks.rule import Finding, Phase, RuleMeta, Severity, has_backend, rule
from app_anything.host.probe import ProbeResult
from app_anything.spec.values import RuleId


def _probe(ctx: CheckContext) -> ProbeResult:
    return ctx.fact(ProbeResult)


def _tail(probe: ProbeResult) -> str:
    joined = " | ".join(probe.stderr_tail[-3:])
    return f" ({joined})" if joined else ""


@rule(
    RuleMeta(
        id=RuleId("AA201"),
        title="Backend starts and answers the health path",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="An app whose backend cannot start under the contract is broken on every target (contract B2).",
        fix="Bind 127.0.0.1 on PORT, start within start_timeout, and return 2xx on the health path.",
        contract="B2",
    )
)
def backend_starts(ctx: CheckContext) -> Iterator[Finding]:
    probe = _probe(ctx)
    if not probe.ready:
        yield ctx.fail(None, f"backend did not become healthy on port {probe.port}{_tail(probe)}")


@rule(
    RuleMeta(
        id=RuleId("AA202"),
        title="Backend listens on the port from PORT",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="The host assigns the port; ignoring it collides with other apps and breaks restarts (contract B1).",
        fix="Read PORT from the environment and bind it; never use a fixed port number.",
        contract="B1",
    )
)
def backend_uses_port(ctx: CheckContext) -> Iterator[Finding]:
    probe = _probe(ctx)
    if not probe.ready:
        yield ctx.fail(None, f"backend did not answer on the assigned port {probe.port}")


@rule(
    RuleMeta(
        id=RuleId("AA203"),
        title="Backend is unreachable on non-loopback interfaces",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="A loopback backend reachable from the network leaks the app to other machines (contract B1).",
        fix="Bind 127.0.0.1 explicitly, not 0.0.0.0.",
        contract="B1",
    )
)
def backend_loopback_only(ctx: CheckContext) -> Iterator[Finding]:
    probe = _probe(ctx)
    if not probe.ready:
        return
    if probe.bound_external is None:
        yield ctx.note(None, "no non-loopback interface available on this machine; not measured")
    elif probe.bound_external:
        yield ctx.fail(None, "backend answered on a non-loopback address")


@rule(
    RuleMeta(
        id=RuleId("AA204"),
        title="Backend never opens a browser",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="In an installed app there is no browser to open; the attempt hangs or fails (contract B3).",
        fix="Remove webbrowser.open and similar calls; the host opens the window itself.",
        contract="B3",
    )
)
def backend_no_browser(ctx: CheckContext) -> Iterator[Finding]:
    probe = _probe(ctx)
    if probe.browser_opened:
        yield ctx.fail(None, "backend tried to open a browser during the probe")


@rule(
    RuleMeta(
        id=RuleId("AA205"),
        title="Backend exits after stdin closes or SIGTERM",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="A backend that ignores shutdown keeps ports busy and appears as a hung app (contract B5).",
        fix="Exit when stdin reaches EOF and handle SIGTERM; do not swallow them.",
        contract="B5",
    )
)
def backend_stops_cleanly(ctx: CheckContext) -> Iterator[Finding]:
    probe = _probe(ctx)
    if not probe.attempted:
        return
    if probe.stop_kind != "clean":
        yield ctx.fail(None, f"backend had to be {probe.stop_kind} instead of exiting on its own")


@rule(
    RuleMeta(
        id=RuleId("AA206"),
        title="No process survives the backend's exit",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="Orphaned children keep ports and files busy after the app is gone (contract B5).",
        fix="Make children die with the parent: process groups, or a parent-watch in the entry point.",
        contract="B5",
    )
)
def backend_no_orphans(ctx: CheckContext) -> Iterator[Finding]:
    probe = _probe(ctx)
    if probe.survivors:
        yield ctx.fail(None, f"processes still alive after shutdown: {probe.survivors}")


@rule(
    RuleMeta(
        id=RuleId("AA207"),
        title="Backend logs to stdout without blocking",
        severity=Severity.ERROR,
        phase=Phase.DYNAMIC,
        applies=has_backend(),
        rationale="A backend that blocks on a full stdout pipe freezes the whole app (contract B6).",
        fix="Log to stdout and stderr only; never wait on a full pipe.",
        contract="B6",
    )
)
def backend_logs_cleanly(ctx: CheckContext) -> Iterator[Finding]:
    probe = _probe(ctx)
    if not probe.attempted:
        return
    if probe.error:
        yield ctx.fail(None, probe.error)
    if probe.stdout_lines:
        yield ctx.note(None, f"drained {probe.stdout_lines} stdout lines without stalling")


__all__ = [
    "backend_logs_cleanly",
    "backend_loopback_only",
    "backend_no_browser",
    "backend_no_orphans",
    "backend_starts",
    "backend_stops_cleanly",
    "backend_uses_port",
]
