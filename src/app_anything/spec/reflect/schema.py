import dataclasses
import types
import typing
from collections.abc import Mapping
from enum import Enum

from app_anything.kernel.jsonvalue import JsonObject
from app_anything.spec.reflect.fields import field_doc
from app_anything.spec.values import VALUE_CODECS

_PRIMITIVES: dict[object, JsonObject] = {
    str: {"type": "string"},
    int: {"type": "integer"},
    float: {"type": "number"},
    bool: {"type": "boolean"},
}


def schema(cls: type) -> JsonObject:
    result = _schema_type(cls)
    result.setdefault("title", cls.__name__)
    return result


def _schema_type(tp: object) -> JsonObject:
    if tp is object:
        return {}
    origin = typing.get_origin(tp)
    if origin in (typing.Union, types.UnionType):
        return {"anyOf": [_schema_type(arg) for arg in typing.get_args(tp)]}
    codec = VALUE_CODECS.get(typing.cast("type", tp))
    if codec is not None:
        return dict(codec.schema())
    if dataclasses.is_dataclass(tp):
        return _schema_dataclass(typing.cast(type, tp))
    if origin is tuple or origin in (dict, Mapping):
        return _schema_container(origin, tp)
    return _schema_plain(tp)


def _schema_container(origin: object, tp: object) -> JsonObject:
    args = typing.get_args(tp)
    if origin is tuple:
        return _schema_tuple(args)
    return {"type": "object", "additionalProperties": _schema_type(args[1])}


def _schema_tuple(args: tuple[object, ...]) -> JsonObject:
    if len(args) == 2 and args[1] is Ellipsis:
        return {"type": "array", "items": _schema_type(args[0])}
    return {
        "type": "array",
        "minItems": len(args),
        "maxItems": len(args),
        "items": _schema_type(args[0]),
    }


def _schema_plain(tp: object) -> JsonObject:
    if tp in _PRIMITIVES:
        return dict(_PRIMITIVES[tp])
    if isinstance(tp, type) and issubclass(tp, Enum):
        return {"type": "string", "enum": [member.value for member in tp]}
    return {}


def _schema_dataclass(cls: type) -> JsonObject:
    properties: dict[str, JsonObject] = {}
    required: list[str] = []
    for field in dataclasses.fields(cls):
        field_schema = _schema_type(field.type)
        description = field_doc(field.metadata)
        if description:
            field_schema["description"] = description
        properties[field.name] = field_schema
        if field.default is dataclasses.MISSING and field.default_factory is dataclasses.MISSING:  # type: ignore[misc]
            required.append(field.name)
    result: JsonObject = {"type": "object", "properties": properties, "additionalProperties": False}
    if required:
        result["required"] = required
    return result


__all__ = ["schema"]
