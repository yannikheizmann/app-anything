from dataclasses import dataclass
from enum import Enum

from app_anything.kernel.errors import ProjectError
from app_anything.spec.values import TargetTriple


class Platform(Enum):
    MACOS = "macos"
    WINDOWS = "windows"
    LINUX = "linux"
    WEB = "web"
    ANDROID = "android"
    IOS = "ios"


class Arch(Enum):
    X64 = "x64"
    ARM64 = "arm64"
    UNIVERSAL = "universal"


TRIPLES: dict[tuple[Platform, Arch], str] = {
    (Platform.MACOS, Arch.X64): "x86_64-apple-darwin",
    (Platform.MACOS, Arch.ARM64): "aarch64-apple-darwin",
    (Platform.WINDOWS, Arch.X64): "x86_64-pc-windows-msvc",
    (Platform.WINDOWS, Arch.ARM64): "aarch64-pc-windows-msvc",
    (Platform.LINUX, Arch.X64): "x86_64-unknown-linux-gnu",
    (Platform.LINUX, Arch.ARM64): "aarch64-unknown-linux-gnu",
}

TRIPLE_LOOKUP: dict[str, tuple[Platform, Arch]] = {triple: key for key, triple in TRIPLES.items()}


@dataclass(frozen=True, slots=True)
class Target:
    platform: Platform
    arch: Arch | None = None

    @property
    def triple(self) -> TargetTriple | None:
        if self.arch is None:
            return None
        return TargetTriple(TRIPLES[(self.platform, self.arch)])

    @property
    def short(self) -> str:
        if self.arch is None or self.platform in (Platform.WEB, Platform.ANDROID, Platform.IOS):
            return self.platform.value
        return f"{self.platform.value}-{self.arch.value}"


def parse_target(value: str) -> Target:
    lowered = value.lower()
    if lowered in ("web", "android", "ios"):
        return Target(Platform(lowered))
    platform_names = {"macos": Platform.MACOS, "windows": Platform.WINDOWS, "linux": Platform.LINUX}
    if lowered in TRIPLE_LOOKUP:
        platform, arch = TRIPLE_LOOKUP[lowered]
        return Target(platform, arch)
    parts = lowered.split("-")
    if parts[0] in platform_names:
        arch = _arch_from(parts[1]) if len(parts) == 2 else None
        if arch is not None or len(parts) == 1:
            return Target(platform_names[parts[0]], arch)
    raise ProjectError(
        f"unknown target {value!r}",
        hint=(
            "expected one of: macos, macos-arm64, macos-x64, windows, windows-x64, "
            "windows-arm64, linux, linux-x64, linux-arm64, web, android, ios, or a full triple"
        ),
    )


def _arch_from(value: str) -> Arch | None:
    arches = {"x64": Arch.X64, "arm64": Arch.ARM64, "universal": Arch.UNIVERSAL, "amd64": Arch.X64}
    return arches.get(value)


def host_target(platform: str, machine: str) -> Target:
    if platform == "darwin":
        arch = Arch.ARM64 if machine == "arm64" else Arch.X64
        return Target(Platform.MACOS, arch)
    if platform == "win32":
        return Target(Platform.WINDOWS, Arch.X64)
    if platform == "linux":
        arch = Arch.ARM64 if machine == "aarch64" else Arch.X64
        return Target(Platform.LINUX, arch)
    raise ProjectError(f"unsupported host platform {platform!r}")


__all__ = ["TRIPLES", "Arch", "Platform", "Target", "host_target", "parse_target"]
