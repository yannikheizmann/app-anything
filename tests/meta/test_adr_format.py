import re
from pathlib import Path

DECISIONS = Path(__file__).parent.parent.parent / "docs" / "decisions"
SECTIONS = ("## Context", "## Decision", "## Consequences")


def test_decisions_dir_exists() -> None:
    assert DECISIONS.is_dir(), "docs/decisions/ is missing"


def test_adr_files_are_numbered_without_gaps() -> None:
    files = sorted(DECISIONS.glob("ADR-*.md"))
    assert files, "no ADRs found"
    numbers = [int(_number_of(path)) for path in files]
    assert numbers == list(range(1, len(files) + 1)), f"ADR numbering has gaps: {numbers}"


def _number_of(path: Path) -> str:
    match = re.match(r"ADR-(\d{4})", path.name)
    assert match is not None, f"{path.name}: bad ADR file name"
    return match.group(1)


def test_adr_format() -> None:
    for path in sorted(DECISIONS.glob("ADR-*.md")):
        text = path.read_text(encoding="utf-8")
        number = _number_of(path)
        assert re.match(rf"ADR-{number}-[a-z0-9-]+\.md$", path.name), f"{path.name}: bad file name"
        assert text.startswith(f"# ADR-{number}:"), f"{path.name}: first line must be the ADR title"
        for section in SECTIONS:
            assert section in text, f"{path.name}: missing {section} section"
        assert re.search(r"^## Context$", text, re.M), f"{path.name}: missing Context section"
        assert re.search(r"^- Status: (Accepted|Superseded by ADR-\d{4})$", text, re.M), f"{path.name}: bad status"
        assert re.search(r"^- Date: \d{4}-\d{2}-\d{2}$", text, re.M), f"{path.name}: bad date"
        assert re.search(r"^- Deciders: .+$", text, re.M), f"{path.name}: missing deciders"
