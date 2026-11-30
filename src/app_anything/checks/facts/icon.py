import struct
import zlib
from dataclasses import dataclass

from app_anything.checks.facts.base import fact
from app_anything.checks.facts.png import (
    PngError,
    central_content,
    decode_png,
    has_any_transparency,
)
from app_anything.project.project import Project


@dataclass(frozen=True, slots=True)
class IconInfo:
    exists: bool
    width: int = 0
    height: int = 0
    has_alpha: bool = False
    central_content: bool = False
    decodable: bool = False
    reason: str = ""


def icon_info(project: Project) -> IconInfo:
    path = project.icon_path()
    if not path.is_file():
        return IconInfo(exists=False)
    try:
        image = decode_png(path.read_bytes())
    except (PngError, ValueError, zlib.error, struct.error) as error:
        return IconInfo(exists=True, decodable=False, reason=str(error))
    return IconInfo(
        exists=True,
        width=image.width,
        height=image.height,
        has_alpha=has_any_transparency(image),
        central_content=central_content(image),
        decodable=True,
    )


icon_info_fact = fact(icon_info)


__all__ = ["IconInfo", "icon_info", "icon_info_fact"]
