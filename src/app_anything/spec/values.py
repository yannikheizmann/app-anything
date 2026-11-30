import re
import shlex
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import ClassVar, Self

from app_anything.kernel.jsonvalue import JsonObject, JsonValue
from app_anything.spec.reflect.codecs import StrCodec, ValueCodec


class StrValue(str):
    pattern: ClassVar[str] = ".*"
    example: ClassVar[str] = ""
    message: ClassVar[str] = "expected a string"

    def __new__(cls, value: str) -> Self:
        if not re.fullmatch(cls.pattern, value):
            raise ValueError(f"{cls.message}, got {value!r}")
        return super().__new__(cls, value)


class AppId(StrValue):
    pattern = r"[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*)+"
    example = "com.example.app"
    message = "expected a reverse-dns id like 'com.example.app'"


class AppVersion(StrValue):
    pattern = r"\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?(\+[0-9A-Za-z.-]+)?"
    example = "1.2.3"
    message = "expected a semantic version like '1.2.3'"

    def build_number(self) -> int:
        core = str(self).split("-", maxsplit=1)[0].split("+", maxsplit=1)[0]
        major, minor, patch = (int(part) for part in core.split("."))
        return major * 1_000_000 + minor * 1_000 + patch


class CapabilityId(StrValue):
    pattern = r"(x-[a-z0-9]+(-[a-z0-9]+)*|[a-z][a-z0-9-]*)(\.[a-z][a-z0-9-]*)+"
    example = "ui.static"
    message = "expected a capability id like 'ui.static' or a vendor id like 'x-acme.bluetooth'"


class RuleId(StrValue):
    pattern = r"AA\d{3}"
    example = "AA110"
    message = "expected a rule id like 'AA110'"


class EnvName(StrValue):
    pattern = r"[A-Z][A-Z0-9_]*"
    example = "APP_DATA_DIR"
    message = "expected an environment variable name like 'APP_DATA_DIR'"


class UrlPath(StrValue):
    pattern = r"/[^\s?#]*"
    example = "/healthz"
    message = "expected an absolute url path like '/healthz'"


class FormatVersion(StrValue):
    pattern = r"\d+\.\d+"
    example = "0.1"
    message = "expected a format version like '0.1'"


class TargetTriple(StrValue):
    pattern = r"[a-z0-9_]+-[a-z0-9_]+-[a-z0-9_]+"
    example = "aarch64-apple-darwin"
    message = "expected a target triple like 'aarch64-apple-darwin'"


class Digest(StrValue):
    pattern = r"sha256:[0-9a-f]{64}"
    example = "sha256:0123abcd"
    message = "expected a digest like 'sha256:<64 hex digits>'"


class RelPath(StrValue):
    pattern = r"[^*\s:\\]+"
    example = "webapp"
    message = "expected a relative posix path without '..' parts"

    def __new__(cls, value: str) -> Self:
        path = PurePosixPath(value)
        forbidden = value == "" or value.startswith("/") or "\\" in value or ".." in path.parts
        if forbidden or not re.fullmatch(cls.pattern, value):
            raise ValueError(f"{cls.message}, got {value!r}")
        return super().__new__(cls, value)


class Glob(RelPath):
    pattern = r"[^:\s\\]+"
    example = "src/**"
    message = "expected a glob pattern relative to the project root"


@dataclass(frozen=True, slots=True)
class Command:
    argv: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RuntimeRequirement:
    name: str
    specifier: str = ""

    def render(self) -> str:
        return f"{self.name}{self.specifier}"


def _codec(cls: type[StrValue]) -> ValueCodec[StrValue]:
    return StrCodec(cls, cls.pattern, cls.example, cls.message)


def command_from_string(value: str) -> Command:
    return Command(tuple(shlex.split(value)))


def requirement_from_string(value: str) -> RuntimeRequirement:
    match = re.fullmatch(r"([a-z][a-z0-9-]*)((?:==|>=|<=|~=|>|<)[^\s]+)?", value)
    if match is None:
        raise ValueError(f"expected a runtime requirement like 'python>=3.11', got {value!r}")
    name, specifier = match.groups("")
    return RuntimeRequirement(name, specifier)


class CommandCodec(ValueCodec[Command]):
    def decode(self, value: object) -> Command:
        if isinstance(value, str):
            return command_from_string(value)
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return Command(tuple(value))
        raise ValueError("expected a shell string or an array of strings")

    def encode(self, obj: object) -> JsonValue:
        if not isinstance(obj, Command):
            raise ValueError(f"expected a Command, got {type(obj).__name__}")
        return list(obj.argv)

    def schema(self) -> JsonObject:
        return {
            "oneOf": [
                {"type": "string", "description": "a shell command"},
                {"type": "array", "items": {"type": "string"}, "description": "an argv array"},
            ]
        }


class RequirementCodec(ValueCodec[RuntimeRequirement]):
    def decode(self, value: object) -> RuntimeRequirement:
        if isinstance(value, str):
            return requirement_from_string(value)
        if isinstance(value, dict):
            name = value.get("name")
            specifier = value.get("specifier", "")
            if isinstance(name, str) and isinstance(specifier, str):
                return RuntimeRequirement(name, specifier)
        raise ValueError("expected a requirement like 'python>=3.11'")

    def encode(self, obj: object) -> JsonValue:
        if not isinstance(obj, RuntimeRequirement):
            raise ValueError(f"expected a RuntimeRequirement, got {type(obj).__name__}")
        return obj.render()

    def schema(self) -> JsonObject:
        return {
            "oneOf": [
                {
                    "type": "string",
                    "pattern": r"^[a-z][a-z0-9-]*(==|>=|<=|~=|>|<)?[^\s]*$",
                    "examples": ["python>=3.11", "node>=20"],
                },
                {
                    "type": "object",
                    "properties": {"name": {"type": "string"}, "specifier": {"type": "string"}},
                    "required": ["name"],
                    "additionalProperties": False,
                },
            ]
        }


command_codec = CommandCodec()
requirement_codec = RequirementCodec()

VALUE_CODECS: dict[type, ValueCodec[object]] = {
    AppId: _codec(AppId),
    AppVersion: _codec(AppVersion),
    CapabilityId: _codec(CapabilityId),
    RuleId: _codec(RuleId),
    EnvName: _codec(EnvName),
    UrlPath: _codec(UrlPath),
    FormatVersion: _codec(FormatVersion),
    TargetTriple: _codec(TargetTriple),
    Digest: _codec(Digest),
    RelPath: _codec(RelPath),
    Glob: _codec(Glob),
    Command: command_codec,
    RuntimeRequirement: requirement_codec,
}


__all__ = [
    "VALUE_CODECS",
    "AppId",
    "AppVersion",
    "CapabilityId",
    "Command",
    "CommandCodec",
    "Digest",
    "EnvName",
    "FormatVersion",
    "Glob",
    "RelPath",
    "RequirementCodec",
    "RuleId",
    "RuntimeRequirement",
    "StrValue",
    "TargetTriple",
    "UrlPath",
    "command_from_string",
    "requirement_from_string",
]
