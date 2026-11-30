from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

from app_anything.spec.values import CapabilityId


class Support(Enum):
    FULL = "full"
    PARTIAL = "partial"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class CapabilitySupport:
    capability: CapabilityId
    level: Support
    note: str = ""


@dataclass(frozen=True, slots=True)
class Compatibility:
    ok: bool
    missing: tuple[CapabilityId, ...]
    partial: tuple[CapabilitySupport, ...]


def assess(
    requires: tuple[CapabilityId, ...],
    offered: Mapping[CapabilityId, CapabilitySupport],
) -> Compatibility:
    missing: list[CapabilityId] = []
    partial: list[CapabilitySupport] = []
    for capability in requires:
        support = offered.get(capability)
        if support is None or support.level is Support.NONE:
            missing.append(capability)
        elif support.level is Support.PARTIAL:
            partial.append(support)
    return Compatibility(ok=not missing and not partial, missing=tuple(missing), partial=tuple(partial))


def full(identifiers: tuple[str, ...]) -> dict[CapabilityId, CapabilitySupport]:
    return {
        CapabilityId(identifier): CapabilitySupport(CapabilityId(identifier), Support.FULL)
        for identifier in identifiers
    }


__all__ = ["CapabilitySupport", "Compatibility", "Support", "assess", "full"]
