import hashlib
import os
import sys
from pathlib import Path


def cache_dir() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    directory = base / "app-anything"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def digest_file(path: Path) -> str:
    hasher = hashlib.sha256()
    hasher.update(path.read_bytes())
    return f"sha256:{hasher.hexdigest()}"


def verify(path: Path, expected: str) -> bool:
    if not path.is_file():
        return False
    return digest_file(path) == expected


__all__ = ["cache_dir", "digest_file", "verify"]
