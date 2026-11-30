from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar, cast

from app_anything.kernel.jsonvalue import JsonObject, JsonValue

T_co = TypeVar("T_co", covariant=True)


class ValueCodec(Protocol[T_co]):
    def decode(self, value: object) -> T_co: ...

    def encode(self, obj: object) -> JsonValue: ...

    def schema(self) -> JsonObject: ...


@dataclass(frozen=True, slots=True)
class StrCodec(Generic[T_co]):
    cls: type
    pattern: str
    example: str
    message: str

    def decode(self, value: object) -> T_co:
        if not isinstance(value, str):
            raise ValueError(f"expected a string, got {type(value).__name__}")
        return cast(T_co, self.cls(value))

    def encode(self, obj: object) -> JsonValue:
        if not isinstance(obj, str):
            raise ValueError(f"expected a string, got {type(obj).__name__}")
        return obj

    def schema(self) -> JsonObject:
        return {
            "type": "string",
            "pattern": f"^{self.pattern}$",
            "examples": [self.example],
            "description": self.message,
        }


__all__ = ["StrCodec", "ValueCodec"]
