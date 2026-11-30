from pathlib import Path

from app_anything.project.sources.base import PartialManifest, source


@source("procfile", 10)
class ProcfileSource:
    def read(self, root: Path) -> PartialManifest | None:
        path = root / "Procfile"
        if not path.is_file():
            return None
        partial: PartialManifest = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            entry = _parse_line(line)
            if entry is not None:
                partial["backend.entry"] = (entry, "Procfile", "$.backend.entry")
        return partial if partial else None


def _parse_line(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    name, separator, command = stripped.partition(":")
    if not separator or name.strip() != "web":
        return None
    return command.strip() or None


__all__ = ["ProcfileSource"]
