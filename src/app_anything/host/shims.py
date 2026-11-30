import os
import stat
from pathlib import Path

SHIM_NAMES = ("open", "xdg-open", "osascript")

SHIM_SCRIPT = """#!/bin/sh
echo "$@" >> "{log}"
exit 0
"""


def write_shims(bin_dir: Path) -> tuple[Path, Path]:
    bin_dir.mkdir(parents=True, exist_ok=True)
    log = bin_dir / "browser-open.log"
    for name in SHIM_NAMES:
        path = bin_dir / name
        path.write_text(SHIM_SCRIPT.format(log=log), encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    browser = bin_dir / "browser"
    browser.write_text(SHIM_SCRIPT.format(log=log), encoding="utf-8")
    browser.chmod(browser.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir, log


def browser_opened(log: Path) -> bool:
    if not log.is_file():
        return False
    return log.read_text(encoding="utf-8", errors="replace").strip() != ""


def shim_path_env(bin_dir: Path, original: str) -> str:
    return os.pathsep.join([str(bin_dir), original])


__all__ = ["SHIM_NAMES", "browser_opened", "shim_path_env", "write_shims"]
