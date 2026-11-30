from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Protocol

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.kernel.marks import ContributionKind, marked


class Facet(Enum):
    FRONTEND = "frontend"
    BACKEND = "backend"
    IDENTITY = "identity"


@dataclass(frozen=True, slots=True)
class Evidence:
    path: str
    detail: str = ""


@dataclass(frozen=True, slots=True)
class Proposal:
    detector: str
    facet: Facet
    values: dict[str, JsonValue]
    confidence: float
    evidence: tuple[Evidence, ...] = ()


@dataclass(frozen=True, slots=True)
class DetectorMeta:
    id: str
    facet: Facet


class Detector(Protocol):
    def detect(self, root: Path) -> Proposal | None: ...


def detector(identifier: str, facet: Facet) -> Callable[[type], object]:
    def apply(cls: type) -> object:
        instance = cls()
        return marked(ContributionKind.DETECTOR, DetectorMeta(identifier, facet))(instance)

    return apply


REQUIRED_PATHS: dict[Facet, tuple[str, ...]] = {
    Facet.FRONTEND: ("frontend.dist",),
    Facet.BACKEND: ("backend.runtime", "backend.entry", "backend.sources"),
    Facet.IDENTITY: ("id", "name", "version"),
}


@dataclass(frozen=True, slots=True)
class Question:
    path: str
    prompt: str
    choices: tuple[tuple[str, str, float], ...] = field(default_factory=tuple)

    def render(self) -> dict[str, JsonValue]:
        return {
            "path": self.path,
            "prompt": self.prompt,
            "choices": [
                {"value": value, "evidence": evidence, "confidence": confidence}
                for value, evidence, confidence in self.choices
            ],
        }


__all__ = [
    "REQUIRED_PATHS",
    "Detector",
    "DetectorMeta",
    "Evidence",
    "Facet",
    "Proposal",
    "Question",
    "detector",
]
