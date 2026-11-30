from pathlib import Path

from app_anything.builtin import build_catalog
from app_anything.docgen.generate import generate
from app_anything.operations.base import all_operations

REPO = Path(__file__).parent.parent.parent
GENERATED_ROOTS = ("spec/generated", "docs/reference")


def test_generated_reference_is_fresh(tmp_path: Path) -> None:
    generate(tmp_path, build_catalog(plugins=True), all_operations())
    for root in GENERATED_ROOTS:
        for path in (REPO / root).glob("**/*"):
            if not path.is_file():
                continue
            relative = path.relative_to(REPO)
            assert (tmp_path / relative).read_text(encoding="utf-8") == path.read_text(encoding="utf-8"), (
                f"{relative} is stale; run `app-anything docs`"
            )
        for path in (tmp_path / root).glob("**/*"):
            if path.is_file():
                assert (REPO / path.relative_to(tmp_path)).is_file(), (
                    f"{path.relative_to(tmp_path)} is missing from the repo"
                )
