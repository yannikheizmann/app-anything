from dataclasses import dataclass
from typing import TypeVar


@dataclass(frozen=True, slots=True)
class Event:
    pass


_E = TypeVar("_E", bound=Event)


@dataclass(frozen=True, slots=True)
class StepStarted(Event):
    step: str


@dataclass(frozen=True, slots=True)
class StepFinished(Event):
    step: str
    seconds: float


@dataclass(frozen=True, slots=True)
class BackendSpawned(Event):
    argv: tuple[str, ...]
    pid: int


@dataclass(frozen=True, slots=True)
class HealthPolled(Event):
    attempt: int
    status: int | None
    error: str | None


@dataclass(frozen=True, slots=True)
class BackendReady(Event):
    url: str
    seconds: float


@dataclass(frozen=True, slots=True)
class BackendExited(Event):
    code: int | None
    seconds: float


@dataclass(frozen=True, slots=True)
class BackendFailed(Event):
    reason: str
    tail: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ToolOutput(Event):
    tool: str
    line: str


@dataclass(frozen=True, slots=True)
class ArtifactWritten(Event):
    path: str
    kind: str


@dataclass(frozen=True, slots=True)
class PluginLoadFailed(Event):
    entry_point: str
    error: str


EVENT_CLASSES: tuple[type[Event], ...] = (
    StepStarted,
    StepFinished,
    BackendSpawned,
    HealthPolled,
    BackendReady,
    BackendExited,
    BackendFailed,
    ToolOutput,
    ArtifactWritten,
    PluginLoadFailed,
)


class EventSink:
    def emit(self, event: Event) -> None:
        raise NotImplementedError


class CollectingSink(EventSink):
    def __init__(self) -> None:
        self.events: list[Event] = []

    def emit(self, event: Event) -> None:
        self.events.append(event)

    def of_type(self, cls: type[_E]) -> tuple[_E, ...]:
        return tuple(event for event in self.events if isinstance(event, cls))


__all__ = [
    "EVENT_CLASSES",
    "ArtifactWritten",
    "BackendExited",
    "BackendFailed",
    "BackendReady",
    "BackendSpawned",
    "CollectingSink",
    "Event",
    "EventSink",
    "HealthPolled",
    "PluginLoadFailed",
    "StepFinished",
    "StepStarted",
    "ToolOutput",
]
