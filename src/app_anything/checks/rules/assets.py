from collections.abc import Iterator

from app_anything.checks.engine import CheckContext
from app_anything.checks.facts.icon import IconInfo
from app_anything.checks.rule import Finding, Phase, RuleMeta, Severity, location, rule
from app_anything.spec.constants import FORMAT_DIR, ICON_NAME
from app_anything.spec.values import RuleId

MIN_ICON_SIZE = 1024


@rule(
    RuleMeta(
        id=RuleId("AA501"),
        title="Icon is a square PNG of at least 1024 pixels",
        severity=Severity.WARNING,
        phase=Phase.STATIC,
        rationale="Stores and shells want a 1024 px master; smaller icons come out blurry on high-dpi screens.",
        fix=f"Put a square 1024x1024 PNG at {FORMAT_DIR}/{ICON_NAME}.",
    )
)
def icon_present(ctx: CheckContext) -> Iterator[Finding]:
    icon = ctx.fact(IconInfo)
    if not icon.exists:
        yield ctx.fail(
            location(f"{FORMAT_DIR}/{ICON_NAME}"),
            "icon is missing; creators will fall back to a generic icon",
        )
        return
    if not icon.decodable:
        yield ctx.fail(location(f"{FORMAT_DIR}/{ICON_NAME}"), f"icon cannot be read: {icon.reason}")
        return
    if icon.width != icon.height:
        yield ctx.fail(location(f"{FORMAT_DIR}/{ICON_NAME}"), f"icon is {icon.width}x{icon.height}, not square")
    if max(icon.width, icon.height) < MIN_ICON_SIZE:
        yield ctx.fail(
            location(f"{FORMAT_DIR}/{ICON_NAME}"),
            f"icon is {icon.width}x{icon.height}, smaller than {MIN_ICON_SIZE}",
        )


@rule(
    RuleMeta(
        id=RuleId("AA502"),
        title="Icon has transparency and content inside the central 80 percent",
        severity=Severity.INFO,
        phase=Phase.STATIC,
        rationale="OS masks crop icons to rounded shapes; content in the outer band is cut off.",
        fix="Keep the artwork inside the central 80 percent and keep the corners transparent.",
    )
)
def icon_shape(ctx: CheckContext) -> Iterator[Finding]:
    icon = ctx.fact(IconInfo)
    if not icon.decodable:
        return
    if not icon.has_alpha:
        yield ctx.fail(
            location(f"{FORMAT_DIR}/{ICON_NAME}"),
            "icon has no transparency; rounded masks will show black corners",
        )
    if not icon.central_content:
        yield ctx.fail(
            location(f"{FORMAT_DIR}/{ICON_NAME}"),
            "icon has no content inside the central 80 percent",
        )


__all__ = ["icon_present", "icon_shape"]
