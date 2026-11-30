from collections.abc import Callable
from typing import Protocol, cast

from app_anything.checks.report import Report
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import UsageError
from app_anything.kernel.marks import ContributionKind, marked


class Reporter(Protocol):
    def render(self, report: Report) -> str: ...


def reporter(identifier: str) -> Callable[[type], object]:
    def apply(cls: type) -> object:
        instance = cls()
        return marked(ContributionKind.REPORTER, identifier)(instance)

    return apply


def reporter_for(catalog: Catalog, identifier: str) -> Reporter:
    for contribution in catalog.reporters:
        if contribution.key == identifier:
            return cast(Reporter, contribution.obj)
    known = ", ".join(sorted(str(contribution.key) for contribution in catalog.reporters))
    raise UsageError(f"unknown reporter {identifier!r}", hint=f"available reporters: {known}")


__all__ = ["Reporter", "reporter", "reporter_for"]
