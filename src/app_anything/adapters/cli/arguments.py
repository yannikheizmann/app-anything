import argparse
import dataclasses
import types
import typing
from dataclasses import fields as dataclass_fields
from enum import Enum
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from app_anything.operations.base import OperationSpec
from app_anything.spec.reflect.fields import field_doc
from app_anything.spec.reflect.requests import positional_fields, request_fields
from app_anything.spec.values import StrValue

FORMATS = ("text", "json", "markdown", "sarif")


def build_parser(operations: tuple[OperationSpec, ...]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="app-anything",
        description="Turn any web app into an installable app: one shared app format, a porting kit, and app creators.",
    )
    _global_flags(parser)
    subparsers = parser.add_subparsers(dest="operation", required=True)
    for spec in operations:
        sub = subparsers.add_parser(spec.name, help=spec.summary)
        _global_flags(sub, inherited=True)
        positionals = positional_fields(spec.request)
        defaults = {field.name: _default_of(field) for field in dataclass_fields(spec.request)}
        for name, annotation, metadata in request_fields(spec.request):
            description = field_doc(metadata)
            kind, item = kind_of(annotation)
            default = _argument_default(kind, defaults[name])
            if name in positionals:
                optional = defaults[name] is not dataclasses.MISSING
                sub.add_argument(
                    name,
                    help=description,
                    nargs="?" if optional else None,
                    default=default,
                    **_kwargs(kind, item),
                )
            else:
                flag = f"--{name.replace('_', '-')}"
                sub.add_argument(
                    flag,
                    dest=name,
                    help=description,
                    default=default,
                    **_kwargs(kind, item),
                )
    return parser


def _argument_default(kind: str, default: object) -> object:
    if default is dataclasses.MISSING:
        return None if kind != "append" else []
    if kind == "append":
        return list(default) if isinstance(default, tuple) else default
    if kind == "flag":
        return bool(default)
    return default


def _global_flags(parser: argparse.ArgumentParser, *, inherited: bool = False) -> None:
    default = argparse.SUPPRESS if inherited else "text"
    parser.add_argument("--format", choices=FORMATS, default=default, help="Output format.")
    parser.add_argument(
        "--no-plugins",
        action="store_true",
        default=argparse.SUPPRESS if inherited else False,
        help="Skip entry-point plugin discovery.",
    )
    if not inherited:
        parser.add_argument("--version", action="version", version=f"app-anything {_tool_version()}")


def _tool_version() -> str:
    try:
        return version("app-anything")
    except PackageNotFoundError:
        return "dev"


def _default_of(field: dataclasses.Field[object]) -> object:
    if field.default is not dataclasses.MISSING:
        return field.default
    if field.default_factory is not dataclasses.MISSING:
        return field.default_factory()
    return dataclasses.MISSING


def kind_of(annotation: object) -> tuple[str, object]:
    if annotation is bool:
        return "flag", None
    if annotation is Path or _is_optional_path(annotation):
        return "value", Path
    origin = typing.get_origin(annotation)
    if origin is tuple:
        return "append", typing.get_args(annotation)[0]
    if isinstance(annotation, type) and issubclass(annotation, StrValue):
        return "value", annotation
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return "value", annotation
    return "value", str


def _is_optional_path(annotation: object) -> bool:
    origin = typing.get_origin(annotation)
    if origin not in (typing.Union, types.UnionType):
        return False
    return Path in typing.get_args(annotation)


def _kwargs(kind: str, item: object) -> dict[str, Any]:
    if kind == "flag":
        return {"action": "store_true"}
    if kind == "append":
        return {"action": "append", "type": item if callable(item) else str}
    return {"type": item if callable(item) else str}


__all__ = ["FORMATS", "build_parser"]
