from dataclasses import dataclass

from app_anything.spec.values import CapabilityId


@dataclass(frozen=True, slots=True)
class Capability:
    id: CapabilityId
    summary: str
    since: int


@dataclass(frozen=True, slots=True)
class CapabilitySet:
    version: int
    members: tuple[Capability, ...]

    def get(self, identifier: CapabilityId) -> Capability | None:
        return next((member for member in self.members if member.id == identifier), None)

    def contains(self, identifier: CapabilityId) -> bool:
        return self.get(identifier) is not None

    def ids(self) -> tuple[CapabilityId, ...]:
        return tuple(member.id for member in self.members)


CAPABILITY_SET_1 = CapabilitySet(
    version=1,
    members=(
        Capability(CapabilityId("ui.static"), "Frontend folder rendered in a window", 1),
        Capability(CapabilityId("backend.process"), "Local process serving HTTP on the given port", 1),
        Capability(CapabilityId("backend.wasm"), "Backend logic running inside the webview", 1),
        Capability(CapabilityId("fs.app-data"), "Private writable data directory", 1),
        Capability(CapabilityId("fs.user-folder"), "Folder chosen by the user", 1),
        Capability(CapabilityId("net.outbound"), "Requests to the internet", 1),
        Capability(CapabilityId("os.file-associations"), "Open declared file types from the OS", 1),
        Capability(CapabilityId("os.url-schemes"), "Open scheme:// links", 1),
        Capability(CapabilityId("os.notifications"), "Native notifications", 1),
        Capability(CapabilityId("update.feed"), "Self-update from an author-run feed", 1),
    ),
)

CAPABILITY_SETS: tuple[CapabilitySet, ...] = (CAPABILITY_SET_1,)
RELEASED_SETS: tuple[int, ...] = ()


def current_set() -> CapabilitySet:
    return CAPABILITY_SETS[-1]


def current_version() -> int:
    return current_set().version


def set_for(version: int) -> CapabilitySet:
    for capability_set in CAPABILITY_SETS:
        if capability_set.version == version:
            return capability_set
    raise ValueError(f"unknown capability set {version}")


def is_vendor(identifier: CapabilityId) -> bool:
    return str(identifier).startswith("x-")


def capability_data() -> tuple[dict[str, object], ...]:
    return tuple(
        {"id": str(member.id), "summary": member.summary, "since": member.since} for member in current_set().members
    )


__all__ = [
    "CAPABILITY_SETS",
    "CAPABILITY_SET_1",
    "RELEASED_SETS",
    "Capability",
    "CapabilitySet",
    "capability_data",
    "current_set",
    "current_version",
    "is_vendor",
    "set_for",
]
