import types
import typing
from collections.abc import Callable
from typing import TypeVar, cast, get_type_hints

from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import UnknownContribution
from app_anything.kernel.marks import Contribution

T = TypeVar("T")

FactProvider = Callable[..., object]


class FactResolver:
    def __init__(self, providers: dict[type, FactProvider], bases: dict[type, object]) -> None:
        self._providers = providers
        self._cache: dict[type, object] = dict(bases)
        self._resolving: list[type] = []

    def provide(self, fact_type: type, value: object) -> None:
        self._cache[fact_type] = value

    def resolve(self, fact_type: type[T]) -> T:
        if fact_type in self._cache:
            return cast(T, self._cache[fact_type])
        provider = self._providers.get(fact_type)
        if provider is None:
            raise UnknownContribution("fact", getattr(fact_type, "__name__", str(fact_type)), [])
        if fact_type in self._resolving:
            chain = " -> ".join(item.__name__ for item in [*self._resolving, fact_type])
            raise UnknownContribution("fact", f"circular dependency {chain}", [])
        self._resolving.append(fact_type)
        try:
            kwargs = {name: self.resolve(param) for name, param in _parameters(provider).items()}
            value = provider(**kwargs)
        finally:
            self._resolving.pop()
        self._cache[fact_type] = value
        return cast(T, value)


def _parameters(provider: FactProvider) -> dict[str, type]:
    try:
        hints = get_type_hints(provider)
    except NameError:
        return {}
    return {name: annotation for name, annotation in hints.items() if name != "return"}


def fact_index(catalog: Catalog) -> dict[type, FactProvider]:
    index: dict[type, FactProvider] = {}
    for contribution in catalog.facts:
        provider = cast(FactProvider, contribution.obj)
        hints = _parameters_and_return(provider)
        if hints is not None:
            index[hints] = provider
    return index


def _parameters_and_return(provider: FactProvider) -> type | None:
    try:
        hints = get_type_hints(provider)
    except NameError:
        return None
    result = hints.get("return")
    if isinstance(result, type):
        return result
    origin = typing.get_origin(result) if result is not None else None
    if origin in (typing.Union, types.UnionType):
        members = [arg for arg in typing.get_args(result) if arg is not type(None)]
        if members and isinstance(members[0], type):
            return members[0]
    return None


def contributions_of(catalog: Catalog) -> tuple[Contribution, ...]:
    return tuple(catalog.facts)


__all__ = ["FactProvider", "FactResolver", "fact_index"]
