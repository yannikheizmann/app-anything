from pathlib import Path
from typing import cast

from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import UsageError
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.project.detect.proposal import (
    REQUIRED_PATHS,
    Detector,
    Facet,
    Proposal,
    Question,
)
from app_anything.project.sources.base import build_tree


def detect(root: Path, catalog: Catalog) -> tuple[Proposal, ...]:
    proposals: list[Proposal] = []
    for contribution in catalog.detectors:
        found = cast(Detector, contribution.obj).detect(root)
        if found is not None:
            proposals.append(found)
    return tuple(proposals)


def winners(proposals: tuple[Proposal, ...]) -> dict[Facet, Proposal]:
    best: dict[Facet, Proposal] = {}
    for proposal in sorted(proposals, key=lambda item: (item.confidence, item.detector)):
        best[proposal.facet] = proposal
    return best


def parse_answers(answers: tuple[str, ...]) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for answer in answers:
        path, separator, value = answer.partition("=")
        if not separator or not path or not value:
            raise UsageError(f"answer {answer!r} must look like 'field.path=value'")
        parsed[path] = value
    return parsed


def plan(root: Path, catalog: Catalog, answers: tuple[str, ...]) -> tuple[dict[str, JsonValue], tuple[Question, ...]]:
    proposals = detect(root, catalog)
    chosen = winners(proposals)
    resolved = parse_answers(answers)
    values: dict[str, JsonValue] = {}
    for facet in REQUIRED_PATHS:
        proposal = chosen.get(facet)
        if proposal is not None:
            values.update(proposal.values)
    questions: list[Question] = []
    for facet, required in REQUIRED_PATHS.items():
        facet_answers = [path for path in resolved if path.startswith(f"{facet.value}.")]
        has_proposals = any(proposal.facet is facet for proposal in proposals)
        if facet is Facet.BACKEND and not has_proposals and not facet_answers:
            continue
        missing = [path for path in required if path not in values and path not in resolved]
        if not missing:
            continue
        choices = tuple(
            (str(proposal.values.get(missing[0], "")), _evidence_text(proposal), proposal.confidence)
            for proposal in proposals
            if proposal.facet is facet
        )
        questions.append(
            Question(
                path=missing[0],
                prompt=f"set {missing[0]} for the {facet.value} of {root.name}",
                choices=choices,
            )
        )
    for path, value in resolved.items():
        values[path] = _typed(value)
    return values, tuple(questions)


def _evidence_text(proposal: Proposal) -> str:
    return "; ".join(f"{item.path}: {item.detail}".rstrip(": ") for item in proposal.evidence)


def _typed(value: str) -> JsonValue:
    if value.startswith("[") and value.endswith("]"):
        return [item.strip() for item in value[1:-1].split(",") if item.strip()]
    if value in ("true", "false"):
        return value == "true"
    return value


def manifest_tree(values: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return build_tree(values)


__all__ = ["detect", "manifest_tree", "parse_answers", "plan", "winners"]
