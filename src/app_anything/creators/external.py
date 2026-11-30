import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app_anything.creators.base import (
    Artifact,
    CreateRequest,
    CreateResult,
    CreatorInfo,
    SigningCredentials,
    Toolchain,
)
from app_anything.kernel.errors import CreatorError
from app_anything.kernel.events import EventSink, ToolOutput
from app_anything.kernel.requirements import HostRequirement
from app_anything.spec.compat import CapabilitySupport, Support
from app_anything.spec.targets import Target
from app_anything.spec.values import CapabilityId

PROTOCOL_VERSION = 1


@dataclass(frozen=True, slots=True)
class ExternalCreator:
    executable: Path

    def describe(self) -> CreatorInfo:
        document = self._invoke(("describe",))
        return _creator_info(document)

    def requirements(self, target: Target) -> tuple[HostRequirement, ...]:
        document = self._invoke(("requirements", "--target", target.short))
        if not isinstance(document, list):
            raise CreatorError(f"{self.executable.name}: requirements must return an array")
        return tuple(_requirement(item) for item in document)

    def create(self, request: CreateRequest, tools: Toolchain, events: EventSink) -> CreateResult:
        payload = {
            "package": str(request.package_path),
            "target": request.target.short,
            "out_dir": str(request.out_dir),
            "options": request.options,
            "signing": dict(request.signing.values) if request.signing else None,
        }
        code, output = tools.run(
            (str(self.executable), "create"),
            None,
            json.dumps(payload, sort_keys=True),
        )
        if code != 0:
            raise CreatorError(f"{self.executable.name} exited with code {code}")
        return _parse_create_output(self.executable.name, output, events)

    def _invoke(self, argv: tuple[str, ...]) -> object:
        completed = subprocess.run(
            [str(self.executable), *argv],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if completed.returncode != 0:
            raise CreatorError(
                f"{self.executable.name} {argv[0]} failed with code {completed.returncode}: {completed.stderr.strip()}",
            )
        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as error:
            raise CreatorError(f"{self.executable.name}: invalid JSON from {argv[0]}: {error}") from error


def _creator_info(document: object) -> CreatorInfo:
    if not isinstance(document, dict):
        raise CreatorError("describe must return an object")
    offers: dict[CapabilityId, CapabilitySupport] = {}
    raw_offers = document.get("offers", {})
    if isinstance(raw_offers, dict):
        for capability, raw_level in raw_offers.items():
            level, note = _offer_entry(raw_level)
            identifier = CapabilityId(capability)
            offers[identifier] = CapabilitySupport(identifier, Support(level), note)
    targets = document.get("targets", [])
    return CreatorInfo(
        id=str(document.get("id", "")),
        version=str(document.get("version", "")),
        targets=tuple(str(item) for item in targets) if isinstance(targets, list) else (),
        capability_set=int(document.get("capability_set", 1)),
        offers=offers,
        protocol=int(document.get("protocol", PROTOCOL_VERSION)),
    )


def _offer_entry(raw_level: object) -> tuple[str, str]:
    if isinstance(raw_level, str):
        return raw_level, ""
    if isinstance(raw_level, dict):
        level = raw_level.get("level", "none")
        note = raw_level.get("note", "")
        return str(level), str(note)
    return "none", ""


def _requirement(item: object) -> HostRequirement:
    if not isinstance(item, dict):
        raise CreatorError("requirement entries must be objects")
    return HostRequirement(
        id=str(item.get("id", "")),
        title=str(item.get("title", "")),
        tool=str(item["tool"]) if isinstance(item.get("tool"), str) else None,
        when=str(item.get("when", "")),
    )


def _parse_create_output(name: str, output: str, events: EventSink) -> CreateResult:
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    for raw_line in output.splitlines():
        message = _parse_line(name, raw_line)
        if message is None:
            continue
        kind = message.get("type")
        if kind == "event":
            events.emit(ToolOutput(name, str(message.get("event", message))))
        elif kind == "result":
            result = message
        elif kind == "error":
            error = message
    if error is not None:
        raise CreatorError(f"{name}: {error.get('message', 'create failed')}")
    if result is None:
        raise CreatorError(f"{name}: create ended without a result message")
    return CreateResult(artifacts=_artifacts_of(result), notes=_notes_of(result))


def _parse_line(name: str, raw_line: str) -> dict[str, Any] | None:
    line = raw_line.strip()
    if not line:
        return None
    try:
        message = json.loads(line)
    except json.JSONDecodeError as error_info:
        raise CreatorError(f"{name}: invalid JSON line {line!r}: {error_info}") from error_info
    return message if isinstance(message, dict) else None


def _artifacts_of(result: dict[str, Any]) -> tuple[Artifact, ...]:
    artifacts: list[Artifact] = []
    raw_artifacts = result.get("artifacts", [])
    if isinstance(raw_artifacts, list):
        for item in raw_artifacts:
            if isinstance(item, dict):
                artifacts.append(
                    Artifact(
                        path=Path(str(item.get("path", ""))),
                        kind=str(item.get("kind", "artifact")),
                        target=str(item.get("target", "")),
                    )
                )
    return tuple(artifacts)


def _notes_of(result: dict[str, Any]) -> tuple[str, ...]:
    raw_notes = result.get("notes", [])
    if not isinstance(raw_notes, list):
        return ()
    return tuple(str(item) for item in raw_notes if isinstance(item, str))


def signing_from(values: dict[str, str]) -> SigningCredentials:
    return SigningCredentials(values)


__all__ = ["PROTOCOL_VERSION", "ExternalCreator", "signing_from"]
