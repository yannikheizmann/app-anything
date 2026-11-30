from dataclasses import dataclass

from app_anything.checks.engine import CheckOptions
from app_anything.checks.facts.base import fact
from app_anything.creators.selection import candidates as find_candidates
from app_anything.kernel.catalog import Catalog
from app_anything.project.project import Project


@dataclass(frozen=True, slots=True)
class CreatorCandidate:
    creator: str
    ok: bool
    missing: tuple[str, ...]
    partial: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TargetAssessment:
    target: str
    candidates: tuple[CreatorCandidate, ...]

    @property
    def any_ok(self) -> bool:
        return any(candidate.ok for candidate in self.candidates)


def target_assessment(project: Project, catalog: Catalog, options: CheckOptions) -> TargetAssessment:
    if options.target is None:
        return TargetAssessment(target="", candidates=())
    found = []
    for identifier, _creator, _info, compatibility in find_candidates(
        catalog, options.target, project.manifest.requires
    ):
        found.append(
            CreatorCandidate(
                creator=identifier,
                ok=compatibility.ok,
                missing=tuple(str(capability) for capability in compatibility.missing),
                partial=tuple(f"{support.capability}: {support.note}" for support in compatibility.partial),
            )
        )
    return TargetAssessment(target=options.target.short, candidates=tuple(found))


target_assessment_fact = fact(target_assessment)


__all__ = ["CreatorCandidate", "TargetAssessment", "target_assessment", "target_assessment_fact"]
