import os
import shutil
import subprocess
from pathlib import Path

import pytest

from app_anything.adapters.cli.main import main

REPO = Path(__file__).parent.parent.parent
EXAMPLES = REPO / "examples"
STATIC_ONLY = ["static-site"]
BACKEND_APPS = ["flask-notes", "express-api", "python-http"]
ANSWERS = {
    "id": "com.acme.app",
    "name": "App",
    "version": "1.0.0",
}


def _init_argv(root: Path) -> list[str]:
    argv = ["init"]
    for path, value in ANSWERS.items():
        argv += ["--answer", f"{path}={value}"]
    return [*argv, str(root)]


@pytest.fixture
def example(tmp_path: Path, request: pytest.FixtureRequest) -> Path:
    root = tmp_path / request.param
    shutil.copytree(EXAMPLES / request.param, root)
    return root


@pytest.mark.parametrize("example", [*STATIC_ONLY, *BACKEND_APPS], indirect=True)
def test_example_passes_init_check_and_pack(example: Path) -> None:
    assert main(_init_argv(example)) == 0
    assert main(["check", "--phase", "static", str(example)]) == 0
    assert main(["pack", str(example)]) == 0
    packages = list((example / "dist").glob("*.aapkg"))
    assert len(packages) == 1


@pytest.mark.parametrize("example", STATIC_ONLY, indirect=True)
def test_static_example_builds_for_the_web(example: Path) -> None:
    assert main(_init_argv(example)) == 0
    assert main(["check", "--target", "web", str(example)]) == 0
    assert main(["pack", str(example)]) == 0
    package = _package_dir(example)
    assert main(["create", str(package), "web", "web", "--out", str(example / "artifacts")]) == 0
    sites = list((example / "artifacts").glob("*-site"))
    assert len(sites) == 1
    assert (sites[0] / "index.html").is_file()


@pytest.mark.dynamic
@pytest.mark.parametrize("example", ["flask-notes", "python-http"], indirect=True)
def test_backend_example_passes_the_dynamic_phase(example: Path) -> None:
    assert main(_init_argv(example)) == 0
    assert main(["check", str(example)]) == 0


@pytest.mark.e2e
@pytest.mark.parametrize("example", ["express-api"], indirect=True)
def test_node_backend_passes_the_dynamic_phase_after_install(example: Path, tmp_path: Path) -> None:
    if shutil.which("npm") is None:
        pytest.skip("npm is not installed")
    environment = {**os.environ, "npm_config_cache": str(tmp_path / "npm-cache")}
    install = subprocess.run(
        ["npm", "ci", "--silent"],
        cwd=example,
        env=environment,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert install.returncode == 0, (
        f"npm ci failed (stdout): {install.stdout[-1000:]}\n(stderr): {install.stderr[-500:]}"
    )
    assert main(_init_argv(example)) == 0
    assert main(["check", str(example)]) == 0


@pytest.mark.parametrize("example", BACKEND_APPS, indirect=True)
def test_web_target_refuses_a_process_backend(example: Path) -> None:
    assert main(_init_argv(example)) == 0
    assert main(["check", "--target", "web", "--format", "json", str(example)]) == 1
    assert main(["pack", str(example)]) == 0
    assert main(["create", str(_package_dir(example)), "web", "web", "--out", str(example / "artifacts")]) == 1


@pytest.mark.parametrize("example", STATIC_ONLY, indirect=True)
def test_init_refuses_to_overwrite_a_manifest(example: Path) -> None:
    assert main(_init_argv(example)) == 0
    assert main(_init_argv(example)) == 1


def _package_dir(example: Path) -> Path:
    packages = list((example / "dist").glob("*.aapkg"))
    assert len(packages) == 1
    return packages[0]
