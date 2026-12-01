import ast
import tokenize
from pathlib import Path

REPO = Path(__file__).parent.parent.parent
PYTHON = [*REPO.glob("src/app_anything/**/*.py"), *REPO.glob("creators/*/src/**/*.py"), *REPO.glob("tests/**/*.py")]
PRAGMAS = ("noqa", "type:", "pragma:", "ruff:")


def _line_of(node: ast.AST) -> int:
    return getattr(node, "lineno", 0)


def _files() -> list[Path]:
    return [path for path in PYTHON if path.is_file()]


def test_no_comments_outside_the_policy() -> None:
    for path in _files():
        with path.open("rb") as handle:
            for token in tokenize.tokenize(handle.readline):
                if token.type is not tokenize.COMMENT:
                    continue
                text = token.string.strip()
                assert text.startswith("# why:") or any(f"# {pragma}" in text for pragma in PRAGMAS), (
                    f"{path}:{token.start[0]} comment outside the policy: {text!r}"
                )


def test_docstrings_only_in_sdk() -> None:
    for path in _files():
        if "src/app_anything/sdk" in path.as_posix():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.Module):
                continue
            assert not ast.get_docstring(node), f"{path}:{_line_of(node)} docstring outside the sdk"


def test_sdk_docstrings_are_one_line() -> None:
    for path in (REPO / "src" / "app_anything" / "sdk").glob("**/*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.Module):
                doc = ast.get_docstring(node)
                if doc is not None:
                    assert len(doc.splitlines()) == 1, f"{path}:{_line_of(node)} docstring must be one line"
                    assert doc, f"{path}:{_line_of(node)} empty docstring"


def test_sdk_defined_symbols_have_docstrings() -> None:
    for path in (REPO / "src" / "app_anything" / "sdk").glob("**/*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                assert ast.get_docstring(node), f"{path}:{node.lineno} sdk symbol without a docstring"
