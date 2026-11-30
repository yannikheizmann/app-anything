import dataclasses
import enum
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from app_anything.adapters.cli.arguments import kind_of
from app_anything.builtin import build_catalog
from app_anything.creators.base import real_toolchain
from app_anything.host.process import launcher_for
from app_anything.kernel.events import CollectingSink
from app_anything.kernel.ports import real_ports
from app_anything.operations.base import RESULT_SCHEMA, OperationContext, OperationSpec, all_operations
from app_anything.runtimes.cache import cache_dir
from app_anything.spec.reflect.requests import request_fields
from app_anything.spec.values import StrValue


def mcp_tools() -> list[dict[str, Any]]:
    return [_tool(spec) for spec in all_operations() if spec.mcp]


def _tool(spec: OperationSpec) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []
    for name, annotation, _metadata in request_fields(spec.request):
        properties[name] = _property(annotation)
        if _is_required(spec.request, name):
            required.append(name)
    return {
        "name": spec.name,
        "description": spec.summary,
        "inputSchema": {"type": "object", "properties": properties, "required": required},
        "fn": _runner(spec),
    }


def _is_required(request: type, name: str) -> bool:
    for field in dataclasses.fields(request):
        if field.name == name:
            return field.default is dataclasses.MISSING and field.default_factory is dataclasses.MISSING
    return False


def _property(annotation: object) -> dict[str, Any]:
    kind, item = kind_of(annotation)
    if kind == "flag":
        return {"type": "boolean"}
    if kind == "append":
        return {"type": "array", "items": {"type": "string"}}
    if isinstance(item, type) and issubclass(item, enum.Enum):
        return {"type": "string", "enum": [entry.value for entry in item]}
    if isinstance(item, type) and issubclass(item, StrValue):
        return {"type": "string", "example": item.example}
    return {"type": "string"}


def _runner(spec: OperationSpec):
    def run_tool(**arguments: object) -> str:
        kwargs = {name: coerce(_annotation_of(spec, name), value) for name, value in arguments.items()}
        request = spec.request(**kwargs)
        events = CollectingSink()
        context = OperationContext(
            catalog=build_catalog(events=events),
            ports=real_ports(launcher_for(sys.platform)),
            events=events,
            toolchain=real_toolchain(cache_dir()),
        )
        result = spec.run(request, context)
        envelope = {
            "schema": RESULT_SCHEMA,
            "operation": spec.name,
            "ok": result.exit_code == 0,
            "result": result.document,
        }
        return json.dumps(envelope, sort_keys=True, indent=2)

    return run_tool


def _annotation_of(spec: OperationSpec, name: str) -> object:
    for field_name, annotation, _metadata in request_fields(spec.request):
        if field_name == name:
            return annotation
    return str


def coerce(annotation: object, value: object) -> object:
    if value is None:
        return None
    kind, item = kind_of(annotation)
    if kind == "flag":
        return bool(value)
    if kind == "append":
        return _coerce_items(item, value)
    if item is Path:
        return Path(str(value))
    if _is_value_constructor(item):
        return cast(Callable[[str], object], item)(str(value))
    return value if isinstance(value, str) else str(value)


def _coerce_items(item: object, value: object) -> tuple[object, ...]:
    items = value if isinstance(value, list) else [value]
    if isinstance(item, type):
        return tuple(item(entry) if isinstance(entry, str) else entry for entry in items)
    return tuple(items)


def _is_value_constructor(item: object) -> bool:
    return isinstance(item, type) and (issubclass(item, StrValue) or issubclass(item, enum.Enum))


__all__ = ["coerce", "mcp_tools"]
