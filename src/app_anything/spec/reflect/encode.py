import dataclasses
import json
import math
import typing
from collections.abc import Mapping
from enum import Enum
from typing import TYPE_CHECKING

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.spec.reflect.fields import is_always
from app_anything.spec.values import VALUE_CODECS

if TYPE_CHECKING:
    from _typeshed import DataclassInstance


def encode(obj: object) -> JsonValue:
    return _encode_value(obj)


def canonical_json(obj: object) -> str:
    return json.dumps(encode(obj), sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def _encode_value(obj: object) -> JsonValue:
    codec = VALUE_CODECS.get(type(obj))
    if codec is not None:
        return codec.encode(obj)
    if dataclasses.is_dataclass(obj):
        return _encode_dataclass(typing.cast("DataclassInstance", obj))
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, float) and not math.isfinite(obj):
        raise TypeError("non-finite float values are not representable in the app-anything format")
    if isinstance(obj, str | int | float | bool) or obj is None:
        return obj
    if isinstance(obj, Mapping):
        return {str(key): _encode_value(obj[key]) for key in sorted(obj, key=str)}
    if isinstance(obj, tuple | list):
        return [_encode_value(item) for item in obj]
    raise TypeError(f"cannot encode {type(obj).__name__}")


def _encode_dataclass(obj: "DataclassInstance") -> JsonValue:
    encoded: dict[str, JsonValue] = {}
    for field in dataclasses.fields(obj):
        value = getattr(obj, field.name)
        if _is_default(field, value) and not is_always(field.metadata):
            continue
        encoded[field.name] = _encode_value(value)
    return encoded


def _is_default(field: dataclasses.Field, value: object) -> bool:  # type: ignore[type-arg]
    if field.default is not dataclasses.MISSING:
        return value == field.default
    if field.default_factory is not dataclasses.MISSING:  # type: ignore[misc]
        return value == field.default_factory()  # type: ignore[misc]
    return False


__all__ = ["canonical_json", "encode"]
