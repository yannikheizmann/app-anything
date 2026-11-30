from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from types import ModuleType
from typing import Generic, TypeVar

T = TypeVar("T")
F = TypeVar("F", bound=Callable[..., object])

MARK = "__app_anything_mark__"


class ContributionKind(Enum):
    RULE = "rule"
    FACT = "fact"
    DETECTOR = "detector"
    SOURCE = "source"
    RUNTIME = "runtime"
    CREATOR = "creator"
    REPORTER = "reporter"
    MIGRATION = "migration"


@dataclass(frozen=True, slots=True)
class Mark(Generic[T]):
    kind: ContributionKind
    value: T


@dataclass(frozen=True, slots=True)
class Contribution:
    kind: ContributionKind
    meta: object
    obj: object
    key: str
    origin: str


def marked(kind: ContributionKind, value: object) -> Callable[[F], F]:
    def apply(target: F) -> F:
        setattr(target, MARK, Mark(kind, value))
        return target

    return apply


def contribution_key(kind: ContributionKind, meta: object, obj: object) -> str:
    if kind is ContributionKind.FACT:
        return getattr(obj, "__qualname__", repr(obj))
    if kind is ContributionKind.MIGRATION:
        source = str(getattr(meta, "source", ""))
        target = str(getattr(meta, "target", ""))
        return f"{source}->{target}"
    if isinstance(meta, str):
        return meta
    identifier = getattr(meta, "id", None)
    return str(identifier) if identifier is not None else getattr(obj, "__qualname__", repr(obj))


def contribution_origin(obj: object) -> str:
    module = getattr(obj, "__module__", "?")
    qualname = getattr(obj, "__qualname__", "?")
    return f"{module}.{qualname}"


def collect(module: ModuleType) -> tuple[Contribution, ...]:
    contributions: list[Contribution] = []
    seen: set[int] = set()
    for name in dir(module):
        obj = getattr(module, name)
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        mark = getattr(obj, MARK, None)
        if isinstance(mark, Mark):
            contributions.append(
                Contribution(
                    mark.kind,
                    mark.value,
                    obj,
                    contribution_key(mark.kind, mark.value, obj),
                    contribution_origin(obj),
                )
            )
    return tuple(contributions)


__all__ = [
    "MARK",
    "Contribution",
    "ContributionKind",
    "Mark",
    "collect",
    "contribution_key",
    "marked",
]
