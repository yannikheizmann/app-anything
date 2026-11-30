import dataclasses
import types
import typing
from collections.abc import Mapping
from enum import Enum
from typing import Any, TypeVar, cast

from app_anything.kernel.errors import DecodeError, DecodeIssue
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.spec.reflect.codecs import ValueCodec
from app_anything.spec.values import VALUE_CODECS

T = TypeVar("T")

MISSING: Any = object()


def decode(cls: type[T], data: JsonValue) -> T:
    issues: list[DecodeIssue] = []
    result = _decode_type(cls, data, "$", issues)
    if issues:
        raise DecodeError(tuple(issues))
    if result is MISSING:
        raise DecodeError((DecodeIssue("$", f"expected a {cls.__name__}"),))
    return cast(T, result)


def _decode_type(tp: Any, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    if tp is object:
        return value
    origin = typing.get_origin(tp)
    if origin in (typing.Union, types.UnionType):
        return _decode_union(tp, value, path, issues)
    if tp in VALUE_CODECS:
        return _decode_codec(tp, value, path, issues)
    if dataclasses.is_dataclass(tp):
        return _decode_dataclass(typing.cast("type", tp), value, path, issues)
    if origin is tuple or origin in (dict, Mapping):
        return _decode_container(origin, tp, value, path, issues)
    return _decode_plain(tp, value, path, issues)


def _decode_container(origin: object, tp: Any, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    if origin is tuple:
        return _decode_tuple(tp, value, path, issues)
    return _decode_mapping(tp, value, path, issues)


def _decode_plain(tp: Any, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    if isinstance(tp, type) and issubclass(tp, Enum):
        return _decode_enum(tp, value, path, issues)
    if isinstance(tp, type) and tp in (str, int, float, bool):
        return _decode_primitive(tp, value, path, issues)
    issues.append(DecodeIssue(path, f"unsupported type {tp!r}"))
    return MISSING


def _decode_union(tp: Any, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    args = [arg for arg in typing.get_args(tp) if arg is not type(None)]
    if value is None:
        return None
    scratch: list[DecodeIssue] = []
    for arg in args:
        result = _decode_type(arg, value, path, scratch)
        if result is not MISSING and not scratch:
            return result
        scratch.clear()
    issues.extend(scratch or [DecodeIssue(path, "value matches no member of the union")])
    return MISSING


def _decode_codec(tp: Any, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    codec = cast(ValueCodec[Any], VALUE_CODECS[tp])
    try:
        return codec.decode(value)
    except ValueError as error:
        issues.append(DecodeIssue(path, str(error)))
        return MISSING


def _decode_dataclass(tp: type, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    if not isinstance(value, dict):
        issues.append(DecodeIssue(path, f"expected an object, got {_type_name(value)}"))
        return MISSING
    issues_before = len(issues)
    kwargs: dict[str, Any] = {}
    for field in dataclasses.fields(tp):
        decoded = _decode_field(field, value, f"{path}.{field.name}", issues)
        if decoded is not MISSING:
            kwargs[field.name] = decoded
    if len(issues) > issues_before:
        return MISSING
    return tp(**kwargs)


def _decode_field(
    field: dataclasses.Field,  # type: ignore[type-arg]
    value: Mapping[str, object],
    path: str,
    issues: list[DecodeIssue],
) -> Any:
    raw = value.get(field.name, MISSING)
    if raw is MISSING:
        return _decode_default(field, path, issues)
    return _decode_type(field.type, raw, path, issues)


def _decode_default(
    field: dataclasses.Field,  # type: ignore[type-arg]
    path: str,
    issues: list[DecodeIssue],
) -> Any:
    if field.default is not dataclasses.MISSING:
        return field.default
    if field.default_factory is not dataclasses.MISSING:  # type: ignore[misc]
        return field.default_factory()  # type: ignore[misc]
    issues.append(DecodeIssue(path, "required field is missing"))
    return MISSING


def _decode_enum(tp: type, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    try:
        return tp(value)
    except ValueError:
        allowed = [member.value for member in cast("type[Enum]", tp)]
        issues.append(DecodeIssue(path, f"expected one of {allowed}, got {_type_name(value)}"))
        return MISSING


def _decode_primitive(tp: type, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    if tp is bool and isinstance(value, bool):
        return value
    if tp is float and isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    if tp in (int, str) and isinstance(value, tp) and not isinstance(value, bool):
        return value
    issues.append(DecodeIssue(path, f"expected {_type_name_of(tp)}, got {_type_name(value)}"))
    return MISSING


def _decode_tuple(tp: Any, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    args = typing.get_args(tp)
    if not isinstance(value, list):
        issues.append(DecodeIssue(path, f"expected an array, got {_type_name(value)}"))
        return MISSING
    if len(args) == 2 and args[1] is Ellipsis:
        return tuple(_decode_type(args[0], item, f"{path}[{index}]", issues) for index, item in enumerate(value))
    if len(args) == len(value):
        return tuple(
            _decode_type(arg, item, f"{path}[{index}]", issues)
            for index, (arg, item) in enumerate(zip(args, value, strict=True))
        )
    issues.append(DecodeIssue(path, f"expected {len(args)} items, got {len(value)}"))
    return MISSING


def _decode_mapping(tp: Any, value: object, path: str, issues: list[DecodeIssue]) -> Any:
    args = typing.get_args(tp)
    if not isinstance(value, dict) or len(args) != 2:
        issues.append(DecodeIssue(path, f"expected an object, got {_type_name(value)}"))
        return MISSING
    key_type = args[0]
    if key_type is str:
        return {key: _decode_type(args[1], item, f"{path}.{key}", issues) for key, item in value.items()}
    if key_type in VALUE_CODECS:
        return _decode_keyed_mapping(key_type, args[1], value, path, issues)
    issues.append(DecodeIssue(path, "object keys must be strings"))
    return MISSING


def _decode_keyed_mapping(
    key_type: Any,
    value_type: Any,
    value: dict[str, object],
    path: str,
    issues: list[DecodeIssue],
) -> Any:
    codec = cast(ValueCodec[Any], VALUE_CODECS[key_type])
    decoded: dict[Any, Any] = {}
    for key, item in value.items():
        try:
            decoded_key = codec.decode(key)
        except ValueError as error:
            issues.append(DecodeIssue(path, f"object key {key!r}: {error}"))
            continue
        decoded[decoded_key] = _decode_type(value_type, item, f"{path}.{key}", issues)
    return decoded


def _type_name(value: object) -> str:
    return type(value).__name__


def _type_name_of(tp: type) -> str:
    return tp.__name__


__all__ = ["MISSING", "decode"]
