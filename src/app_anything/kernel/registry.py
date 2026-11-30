import difflib
from collections.abc import Callable, Iterator
from typing import Generic, TypeVar

from app_anything.kernel.errors import DuplicateContribution, UnknownContribution
from app_anything.kernel.marks import Contribution

K = TypeVar("K")
T = TypeVar("T")


class Registry(Generic[K, T]):
    def __init__(self, kind: str, key: Callable[[T], K]) -> None:
        self.kind = kind
        self._key = key
        self._items: dict[K, T] = {}
        self._frozen = False

    def add(self, item: T) -> "Registry[K, T]":
        if self._frozen:
            raise DuplicateContribution(self.kind, "<frozen>", "registry is frozen")
        key = self._key(item)
        if key in self._items:
            raise DuplicateContribution(self.kind, str(key), "already registered")
        self._items[key] = item
        return self

    def get(self, key: K) -> T:
        item = self._items.get(key)
        if item is None:
            raise UnknownContribution(self.kind, str(key), self._close_matches(key))
        return item

    def find(self, key: K) -> T | None:
        return self._items.get(key)

    def keys(self) -> tuple[K, ...]:
        return tuple(sorted(self._items, key=self._sort_key))

    def values(self) -> tuple[T, ...]:
        return tuple(self._items[key] for key in self.keys())

    def __iter__(self) -> Iterator[T]:
        return iter(self.values())

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, key: object) -> bool:
        return key in self._items

    def freeze(self) -> None:
        self._frozen = True

    def _sort_key(self, key: K) -> str:
        return str(key)

    def _close_matches(self, key: K) -> list[str]:
        candidates = [str(existing) for existing in self._items]
        return difflib.get_close_matches(str(key), candidates, n=3, cutoff=0.5)


def contribution_registry(kind: str) -> Registry[str, Contribution]:
    return Registry(kind, lambda contribution: contribution.key)


__all__ = ["Registry", "contribution_registry"]
