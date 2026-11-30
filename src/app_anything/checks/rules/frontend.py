from collections.abc import Iterator

from app_anything.checks.engine import CheckContext
from app_anything.checks.facts.base import FrontendFiles
from app_anything.checks.facts.references import FrontendReferences
from app_anything.checks.rule import Finding, Phase, RuleMeta, Severity, always, location, rule
from app_anything.spec.manifest import ServedBy
from app_anything.spec.values import RuleId

_ASSET_KINDS = {"script", "img", "link", "css-url"}


@rule(
    RuleMeta(
        id=RuleId("AA101"),
        title="Frontend has index.html at its root",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale="Hosts and creators open the app by loading index.html from the dist folder (contract F1).",
        fix="Build the frontend first, or point frontend.dist at the folder that contains index.html.",
    )
)
def index_present(ctx: CheckContext) -> Iterator[Finding]:
    files = ctx.fact(FrontendFiles)
    if files.index_html is None:
        yield ctx.fail(location("index.html"), "index.html was not found in the frontend dist folder")


@rule(
    RuleMeta(
        id=RuleId("AA104"),
        title="Frontend serving mode matches the backend",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "A static frontend next to a process backend has no way to reach it with relative URLs; "
            "the backend must serve the frontend at /."
        ),
        fix="Serve the built frontend from your backend at / (set frontend.served_by to backend).",
        applies=always(),
    )
)
def serving_mode(ctx: CheckContext) -> Iterator[Finding]:
    manifest = ctx.manifest
    if manifest.backend is not None and manifest.frontend.served_by is not ServedBy.BACKEND:
        yield ctx.fail(None, "a backend is declared but the frontend is served by the host")
    if manifest.backend is None and manifest.frontend.served_by is ServedBy.BACKEND:
        yield ctx.fail(None, "frontend.served_by is backend but no backend is declared")


@rule(
    RuleMeta(
        id=RuleId("AA110"),
        title="Frontend uses relative URLs for assets",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "Root-absolute URLs break under file:// and when the app is hosted below the origin root (contract F2)."
        ),
        fix="Remove the leading slash: '/vendor/x.js' becomes 'vendor/x.js'.",
        contract="F2",
    )
)
def relative_urls(ctx: CheckContext) -> Iterator[Finding]:
    references = ctx.fact(FrontendReferences)
    served_by_host = ctx.manifest.frontend.served_by is not ServedBy.BACKEND
    for ref in references.root_absolute:
        if ref.kind in _ASSET_KINDS or (served_by_host and ref.kind == "fetch"):
            yield ctx.fail(location(ref.file, ref.line), f"root-absolute URL {ref.url!r}")


@rule(
    RuleMeta(
        id=RuleId("AA111"),
        title="No hard-coded host or port",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "The host picks the port; a hard-coded address works only by accident on the author's "
            "machine (contract F4)."
        ),
        fix="Read the port from the PORT environment variable and use relative URLs.",
        contract="F4",
    )
)
def no_hardcoded_hosts(ctx: CheckContext) -> Iterator[Finding]:
    references = ctx.fact(FrontendReferences)
    for ref in references.hardcoded_hosts:
        yield ctx.fail(location(ref.file, ref.line), f"hard-coded address {ref.url!r}")


@rule(
    RuleMeta(
        id=RuleId("AA112"),
        title="Nothing essential from the network",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "Installed apps must work offline; a script from a CDN fails the first time the machine "
            "is not online (contract F3)."
        ),
        fix="Vendor the file into the frontend dist and reference it relatively.",
        contract="F3",
    )
)
def offline_capable(ctx: CheckContext) -> Iterator[Finding]:
    references = ctx.fact(FrontendReferences)
    for ref in references.remote:
        yield ctx.fail(location(ref.file, ref.line), f"loads {ref.url!r} from the network")


@rule(
    RuleMeta(
        id=RuleId("AA113"),
        title="Strict-CSP compatible",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "Desktop shells apply a strict content security policy; inline handlers and eval are "
            "rejected (contract F5)."
        ),
        fix="Move handlers into script files; replace eval with JSON.parse or explicit logic.",
        contract="F5",
    )
)
def csp_compatible(ctx: CheckContext) -> Iterator[Finding]:
    references = ctx.fact(FrontendReferences)
    yield from (ctx.fail(location(ref.file, ref.line), f"uses {ref.url}") for ref in references.inline_handlers)
    yield from (ctx.fail(location(ref.file, ref.line), "uses eval()") for ref in references.evals)


@rule(
    RuleMeta(
        id=RuleId("AA114"),
        title="No references to files missing from dist",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale="A reference that does not resolve is a broken app on every target (contract F1).",
        fix="Run the frontend build before checking, or fix the reference.",
        contract="F1",
    )
)
def references_resolve(ctx: CheckContext) -> Iterator[Finding]:
    references = ctx.fact(FrontendReferences)
    for ref in references.missing_local:
        yield ctx.fail(location(ref.file, ref.line), f"references {ref.url!r} which is not in the dist folder")


__all__ = [
    "csp_compatible",
    "index_present",
    "no_hardcoded_hosts",
    "offline_capable",
    "references_resolve",
    "relative_urls",
    "serving_mode",
]
