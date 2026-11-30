from collections.abc import Mapping

from app_anything.kernel.jsonvalue import JsonObject


def doc(text: str) -> JsonObject:
    return {"doc": text}


def cli_positional(metadata: JsonObject) -> JsonObject:
    return {**metadata, "cli_positional": True}


def always(metadata: JsonObject) -> JsonObject:
    return {**metadata, "always": True}


def field_doc(metadata: Mapping[str, object]) -> str:
    value = metadata.get("doc")
    return str(value) if isinstance(value, str) else ""


def is_positional(metadata: Mapping[str, object]) -> bool:
    return metadata.get("cli_positional") is True


def is_always(metadata: Mapping[str, object]) -> bool:
    return metadata.get("always") is True


__all__ = ["always", "cli_positional", "doc", "field_doc", "is_always", "is_positional"]
