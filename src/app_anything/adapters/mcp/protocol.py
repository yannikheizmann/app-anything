import json
import sys
import traceback
from collections.abc import Callable
from typing import Any, cast

from app_anything.kernel.errors import AppAnythingError

PROTOCOL = "2025-06-18"
SERVER_INFO = {"name": "app-anything", "version": "0.1.0"}


def _result(req_id: object, result: object) -> None:
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result}) + "\n")
    sys.stdout.flush()


def _error(req_id: object, code: int, message: str) -> None:
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}) + "\n")
    sys.stdout.flush()


def _tool_result(text: str, is_error: bool = False) -> dict[str, object]:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def serve_stdio(tools: list[dict[str, Any]]) -> None:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            message: dict[str, object] = json.loads(line)
        except ValueError:
            _error(None, -32700, "parse error")
            continue
        if "id" not in message:
            continue
        req_id = message["id"]
        method = message.get("method")
        params = message.get("params") or {}
        if not isinstance(params, dict):
            params = {}
        _dispatch(req_id, method, params, tools)


def _dispatch(req_id: object, method: object, params: dict[str, Any], tools: list[dict[str, Any]]) -> None:
    if method == "initialize":
        _result(
            req_id,
            {
                "protocolVersion": params.get("protocolVersion", PROTOCOL),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        )
    elif method == "ping":
        _result(req_id, {})
    elif method == "tools/list":
        _result(req_id, {"tools": [_tool_entry(tool) for tool in tools]})
    elif method == "tools/call":
        _call(req_id, params, tools)
    elif method == "resources/list":
        _result(req_id, {"resources": []})
    elif method == "prompts/list":
        _result(req_id, {"prompts": []})
    else:
        _error(req_id, -32601, f"method not found: {method!r}")


def _tool_entry(tool: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": tool["name"],
        "description": tool["description"],
        "inputSchema": tool["inputSchema"],
    }


def _call(req_id: object, params: dict[str, Any], tools: list[dict[str, Any]]) -> None:
    name = params.get("name")
    tool = next((entry for entry in tools if entry["name"] == name), None)
    if tool is None:
        _error(req_id, -32602, f"unknown tool: {name!r}")
        return
    arguments = params.get("arguments") or {}
    if not isinstance(arguments, dict):
        _error(req_id, -32602, "arguments must be an object")
        return
    schema = tool["inputSchema"]
    assert isinstance(schema, dict)
    properties = schema.get("properties", {})
    unknown = set(arguments) - set(properties)
    if unknown:
        _result(
            req_id,
            _tool_result(
                f"unknown argument(s): {', '.join(sorted(unknown))} — schema: {json.dumps(schema)}",
                True,
            ),
        )
        return
    try:
        run = cast("Callable[..., str]", tool["fn"])
        _result(req_id, _tool_result(run(**arguments)))
    except AppAnythingError as error:
        detail = f"{error}" + (f"\nhint: {error.hint}" if error.hint else "")
        _result(req_id, _tool_result(detail, True))
    except Exception:
        _result(
            req_id, _tool_result(f"{traceback.format_exc(limit=4)}\nthe request may not match the tool schema", True)
        )


__all__ = ["serve_stdio"]
