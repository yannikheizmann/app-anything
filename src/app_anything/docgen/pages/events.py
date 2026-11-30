import dataclasses
import inspect

from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import Event

PATH = "docs/reference/events.md"

_HEADER = """# Events

Generated from `kernel/events.py`; do not edit. Run `app-anything docs` to refresh.

Events are typed, frozen dataclasses emitted into an `EventSink`;
sinks: `ConsoleSink`, `JsonLinesSink`, `CollectingSink`.

| Event | Fields |
|---|---|
"""


def render(catalog: Catalog) -> str:
    lines = [_HEADER]
    for cls in _event_classes():
        fields = ", ".join(field.name for field in dataclasses.fields(cls))
        lines.append(f"| `{cls.__name__}` | {fields} |\n")
    return "".join(lines)


def _event_classes() -> tuple[type[Event], ...]:
    members = inspect.getmembers(
        inspect.getmodule(Event),
        lambda member: inspect.isclass(member) and issubclass(member, Event) and member is not Event,
    )
    return tuple(cls for _name, cls in sorted(members, key=lambda pair: pair[1].__name__))
