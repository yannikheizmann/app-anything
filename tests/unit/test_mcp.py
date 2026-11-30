import io
import json
import sys
from pathlib import Path
from typing import Any

from app_anything.adapters.cli.arguments import kind_of
from app_anything.adapters.mcp.protocol import serve_stdio
from app_anything.adapters.mcp.tools import coerce, mcp_tools
from app_anything.operations.check import CheckRequest
from app_anything.spec.reflect.requests import request_fields


def test_only_mcp_operations_become_tools() -> None:
    names = [tool["name"] for tool in mcp_tools()]
    assert "dev" not in names
    assert "docs" not in names
    assert "check" in names
    assert "create" in names
    assert "probe" in names


def test_tool_schemas_describe_their_requests() -> None:
    tools = {tool["name"]: tool for tool in mcp_tools()}
    create = tools["create"]
    assert create["inputSchema"]["required"] == ["package"]
    assert set(create["inputSchema"]["properties"]) == {"package", "creator", "target", "out"}


def test_coerce_converts_json_arguments() -> None:
    assert coerce(Path, "somewhere") == Path("somewhere")
    annotations = {name: annotation for name, annotation, _metadata in request_fields(CheckRequest)}
    coerced = coerce(annotations["rule"], ["AA001", "AA002"])
    assert coerced == ("AA001", "AA002")
    assert coerce(bool, True) is True
    assert coerce(str, "plain") == "plain"


def _session(lines: list[str], tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    stdin = io.StringIO("\n".join(lines) + "\n")
    stdout = io.StringIO()
    old_stdin, old_stdout = sys.stdin, sys.stdout
    sys.stdin, sys.stdout = stdin, stdout
    try:
        serve_stdio(tools)
    finally:
        sys.stdin, sys.stdout = old_stdin, old_stdout
    return [json.loads(line) for line in stdout.getvalue().splitlines()]


def test_protocol_answers_the_standard_methods() -> None:
    replies = _session(
        [
            '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}',
            '{"jsonrpc":"2.0","id":2,"method":"ping"}',
            '{"jsonrpc":"2.0","id":3,"method":"tools/list"}',
            '{"jsonrpc":"2.0","id":4,"method":"bogus"}',
            '{"jsonrpc":"2.0","method":"notifications/initialized"}',
        ],
        mcp_tools(),
    )
    by_id = {reply["id"]: reply for reply in replies}
    assert by_id[1]["result"]["serverInfo"]["name"] == "app-anything"
    assert by_id[2]["result"] == {}
    assert by_id[3]["result"]["tools"]
    assert by_id[4]["error"]["code"] == -32601


def test_protocol_reports_unknown_tools_and_arguments() -> None:
    replies = _session(
        [
            '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"nope","arguments":{}}}',
            '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"describe","arguments":{"nonsense":1}}}',
        ],
        mcp_tools(),
    )
    assert replies[0]["error"]["code"] == -32602
    assert replies[1]["result"]["isError"] is True


def test_kind_of_classifies_request_annotations() -> None:
    annotations = {name: annotation for name, annotation, _metadata in request_fields(CheckRequest)}
    assert kind_of(annotations["release"])[0] == "flag"
    assert kind_of(annotations["rule"])[0] == "append"
    assert kind_of(annotations["project"])[1] is Path
