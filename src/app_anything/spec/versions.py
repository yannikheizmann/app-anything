from app_anything.kernel.errors import MigrationError
from app_anything.spec.values import FormatVersion

SUPPORTED_FORMATS: tuple[str, ...] = ("0.1",)


def current_format() -> FormatVersion:
    return FormatVersion(SUPPORTED_FORMATS[-1])


def is_supported(version: FormatVersion) -> bool:
    return str(version) in SUPPORTED_FORMATS


def order(version: FormatVersion) -> tuple[int, ...]:
    return tuple(int(part) for part in str(version).split("."))


def is_before(left: FormatVersion, right: FormatVersion) -> bool:
    return order(left) < order(right)


def ensure_supported(version: FormatVersion) -> None:
    if not is_supported(version):
        raise MigrationError(
            f"format version {version} is not supported",
            hint=f"supported formats: {', '.join(SUPPORTED_FORMATS)}; run `app-anything upgrade`",
        )


__all__ = [
    "SUPPORTED_FORMATS",
    "current_format",
    "ensure_supported",
    "is_before",
    "is_supported",
    "order",
]
