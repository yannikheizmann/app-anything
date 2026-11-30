import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent.parent
TUTORIALS = {
    "port-your-first-app.md": "python-http",
    "web-and-desktop-from-one-package.md": "static-site",
}
MARKER = ".console-cwd"


def _console_blocks(markdown: str) -> list[str]:
    blocks: list[str] = []
    lines: list[str] = []
    inside = False
    for line in markdown.splitlines():
        if line.strip() == "```console":
            inside = True
            lines = []
            continue
        if inside and line.strip() == "```":
            inside = False
            commands = [entry[2:] for entry in lines if entry.startswith("$ ")]
            if commands:
                blocks.append("\n".join(commands))
            continue
        if inside:
            lines.append(line)
    assert not inside, "unterminated console block"
    return blocks


def _expected_exit(script: str) -> tuple[str, tuple[int, ...]]:
    match = re.search(r"\s*# expects: (\d+)(?:\.\.(\d+))?$", script, re.M)
    if match is None:
        return script, (0,)
    start = int(match.group(1))
    end = int(match.group(2)) if match.group(2) else start
    return script[: match.start()], tuple(range(start, end + 1))


def _package_in(workspace: Path) -> str | None:
    candidates = sorted(path for path in workspace.rglob("*.aapkg") if path.is_dir())
    return str(candidates[-1]) if candidates else None


@pytest.mark.dynamic
@pytest.mark.skipif(sys.platform == "win32", reason="tutorials use bash console blocks")
@pytest.mark.parametrize("name", sorted(TUTORIALS), ids=str)
def test_tutorial_console_blocks_run(name: str, tmp_path: Path) -> None:
    markdown = (REPO / "docs" / "tutorials" / name).read_text(encoding="utf-8")
    blocks = _console_blocks(markdown)
    assert blocks, f"{name} has no console blocks"
    workspace = tmp_path / "workspace"
    shutil.copytree(REPO / "examples", workspace / "examples")
    environment = {
        **os.environ,
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
    }
    cwd = workspace
    for index, block in enumerate(blocks):
        script, expected = _expected_exit(block)
        package = _package_in(workspace)
        if package is not None:
            environment["PACKAGE"] = package
        wrapped = (
            f"cd {shlex.quote(str(cwd))}\n{script}\n_rc=$?\npwd > {shlex.quote(str(workspace / MARKER))}\nexit $_rc"
        )
        result = subprocess.run(
            ["/bin/bash", "-c", wrapped],
            cwd=workspace,
            env=environment,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        marker = workspace / MARKER
        if marker.is_file():
            cwd = Path(marker.read_text(encoding="utf-8").strip())
        assert result.returncode in expected, (
            f"{name} block {index} exited {result.returncode}, expected {expected}\n"
            f"script:\n{script}\nstdout:\n{result.stdout[-800:]}\nstderr:\n{result.stderr[-800:]}"
        )
