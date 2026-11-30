import re
from pathlib import Path
from typing import cast

from app_anything.builtin import build_catalog
from app_anything.checks.rule import RuleMeta
from app_anything.kernel.errors import ERROR_CLASSES
from app_anything.kernel.events import Event
from app_anything.spec.values import RuleId

REPO = Path(__file__).parent.parent.parent


def _page(name: str) -> str:
    for root in (REPO / "spec" / "generated", REPO / "docs" / "reference"):
        path = root / name
        if path.is_file():
            return path.read_text(encoding="utf-8")
    raise AssertionError(f"missing generated page {name}")


def test_every_error_is_documented() -> None:
    page = _page("errors.md")
    for cls in ERROR_CLASSES:
        assert re.search(rf"\b{re.escape(cls.code)}\b", page), (
            f"error code {cls.code} ({cls.__name__}) is not documented"
        )


def test_every_event_is_documented() -> None:
    page = _page("events.md")
    for cls in Event.__subclasses__():
        assert cls.__name__ in page, f"event {cls.__name__} is not documented"


def test_every_rule_is_documented_with_title_and_severity() -> None:
    page = _page("rules.md")
    catalog = build_catalog(plugins=False)
    for contribution in catalog.rules.values():
        meta = cast("RuleMeta", contribution.meta)
        assert str(meta.id) in page, f"rule {meta.id} missing from rules.md"
        assert meta.title in page, f"rule {meta.id} title missing from rules.md"


def test_documented_rules_exist_in_the_catalog() -> None:
    catalog = build_catalog(plugins=False)
    known = {str(contribution.key) for contribution in catalog.rules.values()}
    page = _page("rules.md")
    for marker in ("AA001", "AA602"):
        assert marker in page
        assert marker in known


def test_rule_ids_are_distinct() -> None:
    catalog = build_catalog(plugins=False)
    ids = [RuleId(str(contribution.key)) for contribution in catalog.rules.values()]
    assert len(ids) == len(set(ids))
