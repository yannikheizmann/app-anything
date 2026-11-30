from collections.abc import Callable
from dataclasses import dataclass

from app_anything.kernel.jsonvalue import JsonObject
from app_anything.kernel.marks import ContributionKind, marked
from app_anything.spec.values import FormatVersion
from app_anything.spec.versions import current_format


@dataclass(frozen=True, slots=True)
class Migration:
    source: FormatVersion
    target: FormatVersion
    apply: Callable[[JsonObject], JsonObject]


def migration(
    source: str, target: str
) -> Callable[[Callable[[JsonObject], JsonObject]], Callable[[JsonObject], JsonObject]]:
    def apply(fn: Callable[[JsonObject], JsonObject]) -> Callable[[JsonObject], JsonObject]:
        return marked(
            ContributionKind.MIGRATION,
            Migration(FormatVersion(source), FormatVersion(target), fn),
        )(fn)

    return apply


def upgrade_document(raw: JsonObject, migrations: tuple[Migration, ...]) -> JsonObject:
    current = raw.get("format")
    if not isinstance(current, str):
        return raw
    version = FormatVersion(current)
    document = raw
    for _ in range(len(migrations) + 1):
        if _is_current(version):
            return document
        step = _next_step(version, migrations)
        if step is None:
            break
        document = step.apply(document)
        version = step.target
    return document


def _is_current(version: FormatVersion) -> bool:
    return version == current_format()


def _next_step(version: FormatVersion, migrations: tuple[Migration, ...]) -> Migration | None:
    return next((m for m in migrations if m.source == version), None)


__all__ = ["Migration", "migration", "upgrade_document"]
