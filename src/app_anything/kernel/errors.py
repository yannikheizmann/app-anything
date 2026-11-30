from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DecodeIssue:
    path: str
    message: str


class AppAnythingError(Exception):
    code: str = "E000"

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint

    @property
    def anchor(self) -> str:
        return type(self).__name__


class ManifestError(AppAnythingError):
    code = "E101"


class DecodeError(AppAnythingError):
    code = "E102"

    def __init__(self, issues: tuple[DecodeIssue, ...]) -> None:
        lines = [f"{issue.path}: {issue.message}" for issue in issues]
        super().__init__(
            f"invalid document: {'; '.join(lines)}",
            hint="run `app-anything explain` for the field reference",
        )
        self.issues = issues


class MigrationError(AppAnythingError):
    code = "E103"


class ProjectError(AppAnythingError):
    code = "E110"


class PackageError(AppAnythingError):
    code = "E120"


class HostError(AppAnythingError):
    code = "E130"


class ToolchainMissing(AppAnythingError):
    code = "E131"


class RuntimeProviderError(AppAnythingError):
    code = "E140"


class CreatorError(AppAnythingError):
    code = "E150"


class PluginLoadError(AppAnythingError):
    code = "E151"


class DuplicateContribution(AppAnythingError):
    code = "E152"

    def __init__(self, kind: str, key: str, reason: str) -> None:
        super().__init__(f"duplicate {kind} contribution {key!r}: {reason}")


class UnknownContribution(AppAnythingError):
    code = "E153"

    def __init__(self, kind: str, key: str, matches: list[str]) -> None:
        suffix = f" (did you mean {', '.join(matches)}?)" if matches else ""
        super().__init__(f"unknown {kind} {key!r}{suffix}")


class UsageError(AppAnythingError):
    code = "E160"


ERROR_CLASSES: tuple[type[AppAnythingError], ...] = (
    ManifestError,
    DecodeError,
    MigrationError,
    ProjectError,
    PackageError,
    HostError,
    ToolchainMissing,
    RuntimeProviderError,
    CreatorError,
    PluginLoadError,
    DuplicateContribution,
    UnknownContribution,
    UsageError,
)


def error_codes() -> dict[str, str]:
    return {cls.code: cls.__name__ for cls in ERROR_CLASSES}


__all__ = [
    "ERROR_CLASSES",
    "AppAnythingError",
    "DecodeError",
    "DecodeIssue",
    "DuplicateContribution",
    "HostError",
    "ManifestError",
    "MigrationError",
    "PackageError",
    "PluginLoadError",
    "ProjectError",
    "RuntimeProviderError",
    "ToolchainMissing",
    "UnknownContribution",
    "UsageError",
    "error_codes",
]
