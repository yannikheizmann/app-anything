from pathlib import Path
from typing import TYPE_CHECKING

from app_anything.docgen.pages import (
    capabilities,
    cli,
    contract,
    errors,
    events,
    manifest_schema,
    operations,
    package_schema,
    rules,
    sdk,
    support_matrix,
)
from app_anything.kernel.catalog import Catalog

if TYPE_CHECKING:
    from app_anything.operations.base import OperationSpec

PAGES = (
    capabilities,
    contract,
    errors,
    events,
    manifest_schema,
    package_schema,
    rules,
    sdk,
    support_matrix,
)

SPEC_PAGES = (
    cli,
    operations,
)


def generate(root: Path, catalog: Catalog, specs: tuple["OperationSpec", ...]) -> tuple[Path, ...]:
    written = [_write(root, page.PATH, page.render(catalog)) for page in PAGES]
    written += [_write(root, page.PATH, page.render(catalog, specs)) for page in SPEC_PAGES]
    return tuple(written)


def _write(root: Path, relative: str, content: str) -> Path:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


__all__ = ["PAGES", "SPEC_PAGES", "generate"]
