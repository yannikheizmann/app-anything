import hashlib
from pathlib import Path

from app_anything.spec.values import Digest, RelPath


def file_digest(path: Path) -> Digest:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            hasher.update(chunk)
    return Digest(f"sha256:{hasher.hexdigest()}")


def tree_digest(files: dict[str, str]) -> Digest:
    hasher = hashlib.sha256()
    for relative in sorted(files):
        hasher.update(f"{relative}  {files[relative]}\n".encode())
    return Digest(f"sha256:{hasher.hexdigest()}")


def digest_directory(root: Path, skip: tuple[str, ...] = ()) -> tuple[dict[RelPath, Digest], Digest]:
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative in skip:
            continue
        files[relative] = str(file_digest(path))
    typed = {RelPath(key): Digest(value) for key, value in files.items()}
    return typed, tree_digest(files)


__all__ = ["digest_directory", "file_digest", "tree_digest"]
