from collections.abc import Mapping
from dataclasses import fields as dataclass_fields
from typing import Any

from app_anything.spec.reflect.fields import is_positional


def request_fields(request: type) -> tuple[tuple[str, Any, Mapping[str, Any]], ...]:
    result: list[tuple[str, Any, Mapping[str, Any]]] = []
    for field in dataclass_fields(request):
        result.append((field.name, field.type, field.metadata))
    return tuple(result)


def positional_fields(request: type) -> tuple[str, ...]:
    return tuple(name for name, _type, metadata in request_fields(request) if is_positional(metadata))


__all__ = ["positional_fields", "request_fields"]
