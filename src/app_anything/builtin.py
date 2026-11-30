from app_anything.creators.discovery import external_contributions
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import CollectingSink, EventSink
from app_anything.kernel.marks import Contribution, collect
from app_anything.kernel.plugins import entry_point_contributions


def builtin_contributions() -> tuple[Contribution, ...]:
    from app_anything.checks import facts, reporters, rules
    from app_anything.project import detect, sources
    from app_anything.runtimes import binary, node, python
    from app_anything.spec import migrations

    contributions: list[Contribution] = []
    for module in (
        sources.app_anything,
        sources.package_json,
        sources.procfile,
        sources.pyproject,
        sources.web_manifest,
        detect.backend,
        detect.frontend,
        detect.identity,
        facts.base,
        facts.icon,
        facts.probe,
        facts.references,
        facts.target,
        rules.manifest,
        rules.frontend,
        rules.backend,
        rules.files,
        rules.security,
        rules.assets,
        rules.targets,
        reporters.text,
        python,
        node,
        binary,
        migrations,
    ):
        contributions.extend(collect(module))
    return tuple(contributions)


def build_catalog(*, plugins: bool = True, events: EventSink | None = None) -> Catalog:
    sink = events if events is not None else CollectingSink()
    catalog = Catalog.empty()
    catalog = catalog.extend(builtin_contributions())
    if plugins:
        catalog = catalog.extend(entry_point_contributions(sink))
        catalog = catalog.extend(external_contributions(sink))
    return catalog.freeze()


__all__ = ["build_catalog", "builtin_contributions"]
