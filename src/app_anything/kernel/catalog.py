from collections.abc import Iterable

from app_anything.kernel.marks import Contribution, ContributionKind
from app_anything.kernel.registry import Registry, contribution_registry


class Catalog:
    def __init__(self) -> None:
        self.rules = contribution_registry("rule")
        self.facts = contribution_registry("fact")
        self.detectors = contribution_registry("detector")
        self.sources = contribution_registry("source")
        self.runtimes = contribution_registry("runtime")
        self.creators = contribution_registry("creator")
        self.reporters = contribution_registry("reporter")
        self.migrations = contribution_registry("migration")

    @classmethod
    def empty(cls) -> "Catalog":
        return cls()

    def extend(self, contributions: Iterable[Contribution]) -> "Catalog":
        for contribution in contributions:
            self._registry_for(contribution.kind).add(contribution)
        return self

    def freeze(self) -> "Catalog":
        for registry in self._all_registries():
            registry.freeze()
        return self

    def all_contributions(self) -> tuple[Contribution, ...]:
        collected: list[Contribution] = []
        for registry in self._all_registries():
            collected.extend(registry.values())
        return tuple(collected)

    def _registry_for(self, kind: ContributionKind) -> Registry[str, Contribution]:
        registries: dict[ContributionKind, Registry[str, Contribution]] = {
            ContributionKind.RULE: self.rules,
            ContributionKind.FACT: self.facts,
            ContributionKind.DETECTOR: self.detectors,
            ContributionKind.SOURCE: self.sources,
            ContributionKind.RUNTIME: self.runtimes,
            ContributionKind.CREATOR: self.creators,
            ContributionKind.REPORTER: self.reporters,
            ContributionKind.MIGRATION: self.migrations,
        }
        return registries[kind]

    def _all_registries(self) -> tuple[Registry[str, Contribution], ...]:
        return (
            self.rules,
            self.facts,
            self.detectors,
            self.sources,
            self.runtimes,
            self.creators,
            self.reporters,
            self.migrations,
        )


__all__ = ["Catalog"]
