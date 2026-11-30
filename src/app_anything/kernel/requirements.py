from dataclasses import dataclass

from app_anything.kernel.ports import Environment


@dataclass(frozen=True, slots=True)
class HostRequirement:
    id: str
    title: str
    tool: str | None = None
    when: str = ""

    def satisfied(self, environment: Environment) -> bool:
        if self.tool is None:
            return True
        return environment.which(self.tool) is not None

    def render(self) -> str:
        suffix = f" (needed for {self.when})" if self.when else ""
        return f"{self.title}{suffix}"


__all__ = ["HostRequirement"]
