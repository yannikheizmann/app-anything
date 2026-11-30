import importlib
from importlib.metadata import entry_points

from app_anything.kernel.events import CollectingSink, EventSink, PluginLoadFailed
from app_anything.kernel.marks import Contribution, collect

ENTRY_POINT_GROUPS: tuple[str, ...] = (
    "app_anything.rules",
    "app_anything.facts",
    "app_anything.detectors",
    "app_anything.sources",
    "app_anything.runtimes",
    "app_anything.creators",
    "app_anything.reporters",
    "app_anything.migrations",
)


def entry_point_contributions(events: EventSink | None = None) -> tuple[Contribution, ...]:
    sink = events if events is not None else CollectingSink()
    contributions: list[Contribution] = []
    for group in ENTRY_POINT_GROUPS:
        for point in entry_points(group=group):
            try:
                module = importlib.import_module(point.module)
            except Exception as error:
                sink.emit(PluginLoadFailed(point.name, repr(error)))
                continue
            contributions.extend(collect(module))
    return tuple(contributions)


__all__ = ["ENTRY_POINT_GROUPS", "entry_point_contributions"]
