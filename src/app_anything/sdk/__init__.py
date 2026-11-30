"""The stable, documented surface for plugin authors; import nothing else from the core."""

import importlib
from typing import TYPE_CHECKING

from app_anything.checks.engine import CheckContext, CheckOptions
from app_anything.checks.facts.base import FrontendFiles, fact
from app_anything.checks.report import Report
from app_anything.checks.reporters.base import Reporter, reporter
from app_anything.checks.rule import (
    Applicability,
    Finding,
    Location,
    Phase,
    PhaseSelection,
    RuleMeta,
    Severity,
    Status,
    always,
    has_backend,
    location,
    release_only,
    requires,
    rule,
    target_in,
)
from app_anything.creators.base import (
    Artifact,
    CreateRequest,
    CreateResult,
    Creator,
    CreatorInfo,
    SigningCredentials,
    Smokeable,
    SmokeResult,
    Toolchain,
    creator,
    offers_of,
    real_toolchain,
)
from app_anything.creators.selection import candidates, describe_all, select
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import (
    AppAnythingError,
    CreatorError,
    DecodeError,
    HostError,
    ManifestError,
    MigrationError,
    PackageError,
    PluginLoadError,
    ProjectError,
    RuntimeProviderError,
    ToolchainMissing,
    UnknownContribution,
    UsageError,
)
from app_anything.kernel.events import CollectingSink, Event, EventSink, ToolOutput
from app_anything.kernel.jsonvalue import JsonObject, JsonValue
from app_anything.kernel.marks import Contribution, ContributionKind, collect, marked
from app_anything.kernel.ports import (
    Clock,
    Environment,
    HttpProbe,
    Ports,
    ProcessHandle,
    ProcessLauncher,
)
from app_anything.kernel.requirements import HostRequirement
from app_anything.project.project import Project, Provenance
from app_anything.project.sources.base import SourceMeta, source
from app_anything.runtimes.provider import (
    CollectedBackend,
    LaunchSpec,
    RuntimeProvider,
    runtime,
)
from app_anything.spec.capabilities import (
    Capability,
    CapabilitySet,
    current_set,
    is_vendor,
    set_for,
)
from app_anything.spec.compat import CapabilitySupport, Compatibility, Support, assess
from app_anything.spec.constants import FORMAT_DIR, FORMAT_VERSION, ICON_NAME, MANIFEST_NAME
from app_anything.spec.contract import (
    CONTRACT_RULES,
    ENV_DATA_DIR,
    ENV_HOST,
    ENV_PORT,
    ENV_TOKEN,
    ContractRule,
    contract_data,
)
from app_anything.spec.manifest import Backend, Frontend, Manifest, ServedBy, Window
from app_anything.spec.migrations import Migration, migration
from app_anything.spec.package import PackageManifest
from app_anything.spec.reflect.fields import doc
from app_anything.spec.targets import Arch, Platform, Target, parse_target
from app_anything.spec.values import (
    AppId,
    AppVersion,
    CapabilityId,
    Command,
    Glob,
    RelPath,
    RuleId,
    RuntimeRequirement,
)

__all__ = [
    "CONTRACT_RULES",
    "ENV_DATA_DIR",
    "ENV_HOST",
    "ENV_PORT",
    "ENV_TOKEN",
    "FORMAT_DIR",
    "FORMAT_VERSION",
    "ICON_NAME",
    "MANIFEST_NAME",
    "AppAnythingError",
    "AppId",
    "AppVersion",
    "Applicability",
    "Arch",
    "Artifact",
    "Backend",
    "Capability",
    "CapabilityId",
    "CapabilitySet",
    "CapabilitySupport",
    "Catalog",
    "CheckContext",
    "CheckOptions",
    "Clock",
    "CollectedBackend",
    "CollectingSink",
    "Command",
    "Compatibility",
    "ContractRule",
    "Contribution",
    "ContributionKind",
    "CreateRequest",
    "CreateResult",
    "Creator",
    "CreatorContract",
    "CreatorError",
    "CreatorInfo",
    "DecodeError",
    "DetectorContract",
    "Environment",
    "Event",
    "EventSink",
    "Finding",
    "Frontend",
    "FrontendFiles",
    "Glob",
    "HostError",
    "HostRequirement",
    "HttpProbe",
    "JsonObject",
    "JsonValue",
    "LaunchSpec",
    "Location",
    "Manifest",
    "ManifestError",
    "ManifestSourceContract",
    "Migration",
    "MigrationError",
    "PackageError",
    "PackageManifest",
    "Phase",
    "PhaseSelection",
    "Platform",
    "PluginLoadError",
    "Ports",
    "ProcessHandle",
    "ProcessLauncher",
    "Project",
    "ProjectError",
    "Provenance",
    "RelPath",
    "Report",
    "Reporter",
    "ReporterContract",
    "RuleId",
    "RuleMeta",
    "RuntimeProvider",
    "RuntimeProviderContract",
    "RuntimeProviderError",
    "RuntimeRequirement",
    "ServedBy",
    "Severity",
    "SigningCredentials",
    "SmokeResult",
    "Smokeable",
    "SourceMeta",
    "Status",
    "Support",
    "Target",
    "ToolOutput",
    "Toolchain",
    "ToolchainMissing",
    "UnknownContribution",
    "UsageError",
    "Window",
    "always",
    "assess",
    "candidates",
    "collect",
    "contract_data",
    "creator",
    "current_set",
    "describe_all",
    "doc",
    "fact",
    "has_backend",
    "is_vendor",
    "location",
    "marked",
    "migration",
    "offers_of",
    "parse_target",
    "real_toolchain",
    "release_only",
    "reporter",
    "requires",
    "rule",
    "runtime",
    "select",
    "set_for",
    "source",
    "target_in",
    "testing",
]

_TESTING_EXPORTS = {
    "CreatorContract",
    "DetectorContract",
    "ManifestSourceContract",
    "ReporterContract",
    "RuntimeProviderContract",
}

if TYPE_CHECKING:
    from app_anything.sdk import testing
    from app_anything.sdk.testing import (
        CreatorContract,
        DetectorContract,
        ManifestSourceContract,
        ReporterContract,
        RuntimeProviderContract,
    )


def __getattr__(name: str) -> object:
    """Lazily import the pytest-based testing helpers so the sdk stays importable without pytest."""
    if name in _TESTING_EXPORTS or name == "testing":
        module = importlib.import_module("app_anything.sdk.testing")
        return module if name == "testing" else getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
