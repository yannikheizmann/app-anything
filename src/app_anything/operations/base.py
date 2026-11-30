import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app_anything.creators.base import Toolchain
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import EventSink
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.kernel.ports import Ports

RESULT_SCHEMA = "app-anything/result@1"


@dataclass(frozen=True, slots=True)
class OperationContext:
    catalog: Catalog
    ports: Ports
    events: EventSink
    toolchain: Toolchain


@dataclass(frozen=True, slots=True)
class OperationResult:
    exit_code: int
    document: JsonValue
    text: str
    payload: object | None = None

    @property
    def ok(self) -> bool:
        return self.exit_code in (0, 1)

    def envelope(self, operation: str) -> dict[str, JsonValue]:
        return {
            "schema": RESULT_SCHEMA,
            "operation": operation,
            "ok": self.exit_code == 0,
            "result": self.document,
        }


@dataclass(frozen=True, slots=True)
class OperationSpec:
    name: str
    summary: str
    request: type
    run: Callable[[Any, OperationContext], OperationResult]
    mcp: bool = True


def operation(
    name: str, summary: str, *, mcp: bool = True
) -> Callable[
    [Callable[[Any, OperationContext], OperationResult]],
    Callable[[Any, OperationContext], OperationResult],
]:
    def apply(
        run: Callable[[Any, OperationContext], OperationResult],
    ) -> Callable[[Any, OperationContext], OperationResult]:
        run.operation_spec = OperationSpec(name, summary, _request_of(run), run, mcp)  # type: ignore[attr-defined]
        return run

    return apply


def _request_of(run: Callable[..., object]) -> type:
    signature = inspect.signature(run)
    first = next(iter(signature.parameters.values()))
    annotation = first.annotation
    if isinstance(annotation, str):
        module = inspect.getmodule(run)
        namespace = vars(module) if module is not None else {}
        return namespace.get(annotation, dict)
    return annotation if isinstance(annotation, type) else dict


def all_operations() -> tuple[OperationSpec, ...]:
    from app_anything.operations import (
        check,
        create,
        describe,
        dev,
        docs,
        doctor,
        explain,
        init,
        pack,
        probe,
        upgrade,
    )

    specs = []
    for module in (init, check, explain, dev, probe, pack, create, doctor, describe, upgrade, docs):
        for value in vars(module).values():
            spec = getattr(value, "operation_spec", None)
            if isinstance(spec, OperationSpec):
                specs.append(spec)
    return tuple(sorted(specs, key=lambda spec: spec.name))


__all__ = [
    "RESULT_SCHEMA",
    "OperationContext",
    "OperationResult",
    "OperationSpec",
    "all_operations",
    "operation",
]
