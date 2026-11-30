import ast
import sys
from pathlib import Path

REPO = Path(__file__).parent.parent.parent
STDLIB = set(sys.stdlib_module_names) | {"_typeshed"}
LIMIT = 300


def test_modules_stay_under_the_length_limit() -> None:
    offenders: list[str] = []
    for pattern in ("src/app_anything/**/*.py", "creators/*/src/**/*.py"):
        for path in REPO.glob(pattern):
            if not path.is_file():
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > LIMIT:
                offenders.append(f"{path.relative_to(REPO)}: {len(lines)} lines")
    assert not offenders, "modules over the length limit:\n" + "\n".join(offenders)


def test_core_has_no_third_party_imports() -> None:
    testing_helpers = {REPO / "src" / "app_anything" / "sdk" / "testing.py"}
    for path in (REPO / "src" / "app_anything").glob("**/*.py"):
        if not path.is_file():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for name in names:
                root_name = name.split(".")[0]
                allowed = root_name in STDLIB or root_name == "app_anything"
                if path in testing_helpers:
                    allowed = allowed or root_name == "pytest"
                assert allowed, (
                    f"{path.relative_to(REPO)} imports third-party module {root_name!r}; "
                    "the core must stay dependency-free"
                )


def test_only_the_testing_helper_imports_pytest() -> None:
    for path in (REPO / "src" / "app_anything").glob("**/*.py"):
        if not path.is_file() or (path.name == "testing.py" and path.parent.name == "sdk"):
            continue
        source = path.read_text(encoding="utf-8")
        assert "import pytest" not in source, f"{path.relative_to(REPO)} depends on pytest"
        assert "from pytest" not in source, f"{path.relative_to(REPO)} depends on pytest"
