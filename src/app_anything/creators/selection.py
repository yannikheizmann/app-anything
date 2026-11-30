from typing import cast

from app_anything.creators.base import Creator, CreatorInfo
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import CreatorError
from app_anything.spec.compat import Compatibility, Support, assess
from app_anything.spec.targets import Target
from app_anything.spec.values import CapabilityId


def describe_all(catalog: Catalog) -> dict[str, CreatorInfo]:
    infos: dict[str, CreatorInfo] = {}
    for contribution in catalog.creators:
        creator = cast(Creator, contribution.obj)
        infos[contribution.key] = creator.describe()
    return infos


def entries(catalog: Catalog) -> tuple[tuple[str, Creator], ...]:
    return tuple((contribution.key, cast(Creator, contribution.obj)) for contribution in catalog.creators)


def candidates(
    catalog: Catalog,
    target: Target,
    requires: tuple[CapabilityId, ...],
) -> list[tuple[str, Creator, CreatorInfo, Compatibility]]:
    found: list[tuple[str, Creator, CreatorInfo, Compatibility]] = []
    for identifier, creator in entries(catalog):
        info = creator.describe()
        if target.short not in info.targets:
            continue
        compatibility = assess(requires, info.offers)
        found.append((identifier, creator, info, compatibility))
    return found


def select(
    catalog: Catalog,
    target: Target,
    requires: tuple[CapabilityId, ...],
    creator_id: str | None = None,
) -> tuple[str, Creator]:
    if creator_id is not None:
        for identifier, creator in entries(catalog):
            if identifier != creator_id:
                continue
            info = creator.describe()
            if target.short not in info.targets:
                raise CreatorError(
                    f"creator {creator_id} does not build {target.short}",
                    hint=f"targets offered: {', '.join(info.targets)}",
                )
            compatibility = assess(requires, info.offers)
            if not compatibility.ok:
                missing = ", ".join(str(capability) for capability in compatibility.missing)
                raise CreatorError(
                    f"creator {creator_id} cannot build {target.short}: missing {missing}",
                    hint=f"assess the target first: app-anything check --target {target.short}",
                )
            return identifier, creator
        known = ", ".join(identifier for identifier, _ in entries(catalog)) or "none"
        raise CreatorError(f"creator {creator_id!r} is not installed (known: {known})")
    eligible = [
        (identifier, creator)
        for identifier, creator, _info, compatibility in candidates(catalog, target, requires)
        if compatibility.ok
    ]
    if not eligible:
        _report_none(catalog, target, requires)
    if len(eligible) > 1:
        names = ", ".join(identifier for identifier, _ in eligible)
        raise CreatorError(f"several creators can build {target.short}: {names}; pick one with --creator")
    return eligible[0]


def _report_none(catalog: Catalog, target: Target, requires: tuple[CapabilityId, ...]) -> None:
    considered = candidates(catalog, target, requires)
    if not considered:
        installed = ", ".join(identifier for identifier, _ in entries(catalog)) or "none"
        raise CreatorError(
            f"no installed creator builds {target.short} (installed: {installed})",
            hint="install one of the reference creators: app-anything-create-web, -desktop, -mobile",
        )
    lines = []
    for identifier, _creator, _info, compatibility in considered:
        missing = ", ".join(str(capability) for capability in compatibility.missing) or "-"
        partial = "; ".join(f"{support.capability}: {support.note}" for support in compatibility.partial) or "-"
        lines.append(f"{identifier}: missing [{missing}], partial [{partial}]")
    raise CreatorError(
        f"no creator supports every capability {target.short} needs",
        hint=" | ".join(lines),
    )


def support_level(compatibility: Compatibility) -> Support:
    if compatibility.missing:
        return Support.NONE
    if compatibility.partial:
        return Support.PARTIAL
    return Support.FULL


__all__ = ["candidates", "describe_all", "entries", "select", "support_level"]
