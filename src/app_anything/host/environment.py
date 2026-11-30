import hashlib
import os
import socket
from pathlib import Path

from app_anything.spec.contract import (
    ENV_CONFIG_PREFIX,
    ENV_DATA_DIR,
    ENV_HOST,
    ENV_PARENT_PID,
    ENV_PORT,
    ENV_TOKEN,
)
from app_anything.spec.manifest import Manifest


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def stable_port(app_id: str) -> int:
    digest = hashlib.sha256(str(app_id).encode()).digest()
    candidate = 49152 + int.from_bytes(digest[:2], "big") % 16384
    return candidate if _is_free(candidate) else free_port()


def _is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def new_token() -> str:
    return hashlib.sha256(os.urandom(32)).hexdigest()


def contract_environment(
    manifest: Manifest,
    port: int,
    data_dir: Path,
    token: str,
    parent_pid: int,
) -> dict[str, str]:
    env: dict[str, str] = {
        str(ENV_PORT): str(port),
        str(ENV_HOST): "127.0.0.1",
        str(ENV_DATA_DIR): str(data_dir),
        str(ENV_TOKEN): token,
        str(ENV_PARENT_PID): str(parent_pid),
    }
    for name, field in manifest.config.items():
        variable = str(field.env) if field.env is not None else f"{ENV_CONFIG_PREFIX}{name.upper()}"
        env[variable] = str(data_dir / "config" / name)
    return env


def child_environment(base: dict[str, str], *additions: dict[str, str]) -> dict[str, str]:
    merged = dict(base)
    for addition in additions:
        merged.update(addition)
    return merged


__all__ = [
    "child_environment",
    "contract_environment",
    "free_port",
    "new_token",
    "stable_port",
]
