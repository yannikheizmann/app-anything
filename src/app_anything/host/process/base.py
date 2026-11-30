from app_anything.kernel.ports import ProcessLauncher


def launcher_for(platform: str) -> ProcessLauncher:
    if platform == "win32":
        from app_anything.host.process.windows import WindowsLauncher

        return WindowsLauncher()
    from app_anything.host.process.posix import PosixLauncher

    return PosixLauncher()


__all__ = ["launcher_for"]
