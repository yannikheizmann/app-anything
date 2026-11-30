import dataclasses
import json
import sys
import traceback
from collections.abc import Sequence

from app_anything.adapters.cli.arguments import build_parser
from app_anything.builtin import build_catalog
from app_anything.checks.report import Report
from app_anything.checks.reporters.base import reporter_for
from app_anything.creators.base import real_toolchain
from app_anything.host.process import launcher_for
from app_anything.kernel.errors import (
    AppAnythingError,
    PluginLoadError,
    ToolchainMissing,
    UsageError,
)
from app_anything.kernel.events import CollectingSink, Event
from app_anything.kernel.ports import real_ports
from app_anything.operations.base import RESULT_SCHEMA, OperationContext, OperationSpec, all_operations
from app_anything.runtimes.cache import cache_dir
from app_anything.spec.reflect.requests import request_fields

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2
EXIT_ENVIRONMENT = 3
EXIT_INTERNAL = 4


def main(argv: Sequence[str] | None = None) -> int:
    operations = all_operations()
    parser = build_parser(operations)
    args = parser.parse_args(argv)
    spec = _spec_for(operations, str(args.operation))
    request = _request(spec, args)
    events = CollectingSink()
    try:
        context = OperationContext(
            catalog=build_catalog(plugins=not args.no_plugins, events=events),
            ports=real_ports(launcher_for(sys.platform)),
            events=events,
            toolchain=real_toolchain(cache_dir()),
        )
        result = spec.run(request, context)
    except AppAnythingError as error:
        return _fail(args, events, error)
    except Exception:
        return _crash(args, events)
    _render(args, context, result.exit_code, result.document, result.text, result.payload)
    return result.exit_code


def _spec_for(operations: tuple[OperationSpec, ...], name: str) -> OperationSpec:
    for spec in operations:
        if spec.name == name:
            return spec
    raise UsageError(f"unknown operation {name!r}")


def _request(spec: OperationSpec, args: object) -> object:
    names = {field for field, _annotation, _metadata in request_fields(spec.request)}
    kwargs = {}
    for name in names:
        value = getattr(args, name)
        if isinstance(value, list):
            value = tuple(value)
        kwargs[name] = value
    return spec.request(**kwargs)


def _render(
    args: object, context: OperationContext, exit_code: int, document: object, text: str, payload: object
) -> None:
    output_format = getattr(args, "format", "text")
    if output_format == "json":
        envelope = {
            "schema": RESULT_SCHEMA,
            "operation": _operation_name(args),
            "ok": exit_code == EXIT_OK,
            "result": document,
            "events": [_event_document(event) for event in _collected(context)],
        }
        print(json.dumps(envelope, sort_keys=True, indent=2))
        return
    if isinstance(payload, Report) and output_format in ("markdown", "sarif", "text"):
        print(reporter_for(context.catalog, output_format).render(payload))
        return
    if text:
        print(text)


def _event_document(event: object) -> dict[str, object]:
    return {"type": type(event).__name__, **dataclasses.asdict(event)}  # type: ignore[arg-type]


def _operation_name(args: object) -> str:
    return str(getattr(args, "operation", ""))


def _collected(context: OperationContext) -> tuple[Event, ...]:
    sink = context.events
    return tuple(sink.events) if isinstance(sink, CollectingSink) else ()


def _fail(args: object, events: CollectingSink, error: AppAnythingError) -> int:
    code = _exit_code(error)
    if getattr(args, "format", "text") == "json":
        envelope = {
            "schema": RESULT_SCHEMA,
            "operation": _operation_name(args),
            "ok": False,
            "error": {"code": error.code, "message": error.message, "hint": error.hint},
            "events": [_event_document(event) for event in events.events],
        }
        print(json.dumps(envelope, sort_keys=True, indent=2))
    else:
        print(f"error {error.code}: {error.message}", file=sys.stderr)
        if error.hint:
            print(f"hint: {error.hint}", file=sys.stderr)
    return code


def _crash(args: object, events: CollectingSink) -> int:
    trace = traceback.format_exc()
    if getattr(args, "format", "text") == "json":
        envelope = {
            "schema": RESULT_SCHEMA,
            "operation": _operation_name(args),
            "ok": False,
            "error": {"code": "E000", "message": "internal error", "traceback": trace},
            "events": [_event_document(event) for event in events.events],
        }
        print(json.dumps(envelope, sort_keys=True, indent=2))
    else:
        print(trace, file=sys.stderr)
    return EXIT_INTERNAL


def _exit_code(error: AppAnythingError) -> int:
    if isinstance(error, UsageError):
        return EXIT_USAGE
    if isinstance(error, ToolchainMissing | PluginLoadError):
        return EXIT_ENVIRONMENT
    return EXIT_FINDINGS


if __name__ == "__main__":
    raise SystemExit(main())
