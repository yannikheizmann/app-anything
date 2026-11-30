# SDK reference

Generated from `app_anything.sdk`; do not edit. Run `app-anything docs` to refresh.

Plugins import from `app_anything.sdk` only; every symbol below is re-exported and documented there.

| Symbol | Description |
|---|---|
| `AppAnythingError` | Common base class for all non-exit exceptions. |
| `AppId` | str(object='') -> str |
| `AppVersion` | str(object='') -> str |
| `Applicability` | Applicability(predicate: collections.abc.Callable[[app_anything.checks.rule.ApplicabilityInput], bool], reason: str) |
| `Arch` | Create a collection of name/value pairs. |
| `Artifact` | Artifact(path: pathlib._local.Path, kind: str, target: str) |
| `Backend` | Backend(runtime: app_anything.spec.values.RuntimeRequirement, entry: app_anything.spec.values.Command, sources: tuple[app_anything.spec.values.Glob, ...], lock: app_anything.spec.values.RelPath | None = None, health: app_anything.spec.values.UrlPath = '/healthz', start_timeout: float = 30.0, stop_timeout: float = 5.0, prebuilt: dict[str, app_anything.spec.values.RelPath] = <factory>) |
| `CONTRACT_RULES` | Built-in immutable sequence. |
| `Capability` | Capability(id: app_anything.spec.values.CapabilityId, summary: str, since: int) |
| `CapabilityId` | str(object='') -> str |
| `CapabilitySet` | CapabilitySet(version: int, members: tuple[app_anything.spec.capabilities.Capability, ...]) |
| `CapabilitySupport` | CapabilitySupport(capability: app_anything.spec.values.CapabilityId, level: app_anything.spec.compat.Support, note: str = '') |
| `Catalog` | type `Catalog` |
| `CheckContext` | type `CheckContext` |
| `CheckOptions` | CheckOptions(target: app_anything.spec.targets.Target | None = None, release: bool = False, phase: app_anything.checks.rule.PhaseSelection = <PhaseSelection.ALL: 'all'>, rules: tuple[app_anything.spec.values.RuleId, ...] = (), fail_on: app_anything.checks.rule.Severity = <Severity.ERROR: 'error'>) |
| `Clock` | Base class for protocol classes. |
| `CollectedBackend` | CollectedBackend(form: str, entry: tuple[str, ...], lock_file: str | None = None, files: tuple[str, ...] = ()) |
| `CollectingSink` | type `CollectingSink` |
| `Command` | Command(argv: tuple[str, ...]) |
| `Compatibility` | Compatibility(ok: bool, missing: tuple[app_anything.spec.values.CapabilityId, ...], partial: tuple[app_anything.spec.compat.CapabilitySupport, ...]) |
| `ContractRule` | ContractRule(id: str, applies_to: app_anything.spec.values.CapabilityId, statement: str) |
| `Contribution` | Contribution(kind: app_anything.kernel.marks.ContributionKind, meta: object, obj: object, key: str, origin: str) |
| `ContributionKind` | Create a collection of name/value pairs. |
| `CreateRequest` | CreateRequest(package_path: pathlib._local.Path, target: app_anything.spec.targets.Target, out_dir: pathlib._local.Path, options: dict[str, object] = <factory>, signing: app_anything.creators.base.SigningCredentials | None = None) |
| `CreateResult` | CreateResult(artifacts: tuple[app_anything.creators.base.Artifact, ...], notes: tuple[str, ...] = ()) |
| `Creator` | Base class for protocol classes. |
| `CreatorContract` | Base class for creator implementations. |
| `CreatorError` | Common base class for all non-exit exceptions. |
| `CreatorInfo` | CreatorInfo(id: str, version: str, targets: tuple[str, ...], capability_set: int, offers: dict[app_anything.spec.values.CapabilityId, app_anything.spec.compat.CapabilitySupport], protocol: int = 1) |
| `DecodeError` | Common base class for all non-exit exceptions. |
| `DetectorContract` | Base class for detector implementations. |
| `ENV_DATA_DIR` | EnvName |
| `ENV_HOST` | EnvName |
| `ENV_PORT` | EnvName |
| `ENV_TOKEN` | EnvName |
| `Environment` | Base class for protocol classes. |
| `Event` | Event() |
| `EventSink` | type `EventSink` |
| `FORMAT_DIR` | str(object='') -> str |
| `FORMAT_VERSION` | str(object='') -> str |
| `Finding` | Finding(rule: app_anything.spec.values.RuleId, severity: app_anything.checks.rule.Severity, status: app_anything.checks.rule.Status, message: str, location: app_anything.checks.rule.Location | None = None, fix: str = '', docs: str = '') |
| `Frontend` | Frontend(dist: app_anything.spec.values.RelPath, build: app_anything.spec.values.Command | None = None, served_by: app_anything.spec.manifest.ServedBy = <ServedBy.HOST: 'host'>) |
| `FrontendFiles` | FrontendFiles(dist: pathlib._local.Path, files: tuple[str, ...], index_html: str | None) |
| `Glob` | str(object='') -> str |
| `HostError` | Common base class for all non-exit exceptions. |
| `HostRequirement` | HostRequirement(id: str, title: str, tool: str | None = None, when: str = '') |
| `HttpProbe` | Base class for protocol classes. |
| `ICON_NAME` | str(object='') -> str |
| `JsonObject` | dict() -> new empty dictionary |
| `JsonValue` | Represent a PEP 604 union type |
| `LaunchSpec` | LaunchSpec(argv: tuple[str, ...], cwd: pathlib._local.Path | None = None, env: dict[str, str] | None = None) |
| `Location` | Location(file: str, line: int | None = None) |
| `MANIFEST_NAME` | str(object='') -> str |
| `Manifest` | Manifest(id: app_anything.spec.values.AppId, name: str, version: app_anything.spec.values.AppVersion, frontend: app_anything.spec.manifest.Frontend, *, format: app_anything.spec.values.FormatVersion = '0.1', capabilities_version: int = 1, requires: tuple[app_anything.spec.values.CapabilityId, ...] = <factory>, backend: app_anything.spec.manifest.Backend | None = None, config: dict[str, app_anything.spec.manifest.ConfigField] = <factory>, window: app_anything.spec.manifest.Window = <factory>, integration: app_anything.spec.manifest.Integration = <factory>, update: app_anything.spec.manifest.UpdateFeed | None = None, extensions: dict[str, dict[str, object]] = <factory>) |
| `ManifestError` | Common base class for all non-exit exceptions. |
| `ManifestSourceContract` | Base class for manifest source implementations. |
| `Migration` | Migration(source: app_anything.spec.values.FormatVersion, target: app_anything.spec.values.FormatVersion, apply: collections.abc.Callable[[dict[str, 'JsonValue']], dict[str, 'JsonValue']]) |
| `MigrationError` | Common base class for all non-exit exceptions. |
| `PackageError` | Common base class for all non-exit exceptions. |
| `PackageManifest` | PackageManifest(manifest: app_anything.spec.manifest.Manifest, backend_form: app_anything.spec.package.BackendForm, digest: app_anything.spec.values.Digest, created_with: str, checks: app_anything.spec.package.CheckSummary, *, package_format: int = 1, files: dict[app_anything.spec.values.RelPath, app_anything.spec.values.Digest] = <factory>) |
| `Phase` | Create a collection of name/value pairs. |
| `PhaseSelection` | Create a collection of name/value pairs. |
| `Platform` | Create a collection of name/value pairs. |
| `PluginLoadError` | Common base class for all non-exit exceptions. |
| `Ports` | Ports(launcher: app_anything.kernel.ports.ProcessLauncher, http: app_anything.kernel.ports.HttpProbe, clock: app_anything.kernel.ports.Clock, environment: app_anything.kernel.ports.Environment) |
| `ProcessHandle` | Base class for protocol classes. |
| `ProcessLauncher` | Base class for protocol classes. |
| `Project` | Project(root: pathlib._local.Path, manifest: app_anything.spec.manifest.Manifest, provenance: dict[str, app_anything.project.project.Provenance], document: dict[str, 'JsonValue']) |
| `ProjectError` | Common base class for all non-exit exceptions. |
| `Provenance` | Provenance(source: str, file: str, pointer: str) |
| `RelPath` | str(object='') -> str |
| `Report` | Report(project: app_anything.project.project.Project, results: tuple[app_anything.checks.rule.RuleResult, ...], options: app_anything.checks.report.CheckOptionsSnapshot) |
| `Reporter` | Base class for protocol classes. |
| `ReporterContract` | Base class for reporter implementations. |
| `RuleId` | str(object='') -> str |
| `RuleMeta` | RuleMeta(id: app_anything.spec.values.RuleId, title: str, severity: app_anything.checks.rule.Severity, phase: app_anything.checks.rule.Phase, applies: app_anything.checks.rule.Applicability = <factory>, rationale: str = '', fix: str = '', contract: str | None = None) |
| `RuntimeProvider` | Base class for protocol classes. |
| `RuntimeProviderContract` | Base class for runtime provider implementations. |
| `RuntimeProviderError` | Common base class for all non-exit exceptions. |
| `RuntimeRequirement` | RuntimeRequirement(name: str, specifier: str = '') |
| `ServedBy` | Create a collection of name/value pairs. |
| `Severity` | Create a collection of name/value pairs. |
| `SigningCredentials` | SigningCredentials(values: dict[str, str]) |
| `SmokeResult` | SmokeResult(ok: bool, detail: str) |
| `Smokeable` | Base class for protocol classes. |
| `SourceMeta` | SourceMeta(id: str, precedence: int) |
| `Status` | Create a collection of name/value pairs. |
| `Support` | Create a collection of name/value pairs. |
| `Target` | Target(platform: app_anything.spec.targets.Platform, arch: app_anything.spec.targets.Arch | None = None) |
| `ToolOutput` | ToolOutput(tool: str, line: str) |
| `Toolchain` | Toolchain(run: collections.abc.Callable[[tuple[str, ...], pathlib._local.Path | None, str | None], tuple[int, str]], cache_dir: pathlib._local.Path) |
| `ToolchainMissing` | Common base class for all non-exit exceptions. |
| `UnknownContribution` | Common base class for all non-exit exceptions. |
| `UsageError` | Common base class for all non-exit exceptions. |
| `Window` | Window(title: str | None = None, width: int = 1200, height: int = 800, min_width: int = 480, min_height: int = 320, resizable: bool = True) |
| `always` | function `always` |
| `assess` | function `assess` |
| `candidates` | function `candidates` |
| `collect` | function `collect` |
| `contract_data` | function `contract_data` |
| `creator` | function `creator` |
| `current_set` | function `current_set` |
| `describe_all` | function `describe_all` |
| `doc` | function `doc` |
| `fact` | function `fact` |
| `has_backend` | function `has_backend` |
| `is_vendor` | function `is_vendor` |
| `location` | function `location` |
| `marked` | function `marked` |
| `migration` | function `migration` |
| `offers_of` | function `offers_of` |
| `parse_target` | function `parse_target` |
| `real_toolchain` | function `real_toolchain` |
| `release_only` | function `release_only` |
| `reporter` | function `reporter` |
| `requires` | function `requires` |
| `rule` | function `rule` |
| `runtime` | function `runtime` |
| `select` | function `select` |
| `set_for` | function `set_for` |
| `source` | function `source` |
| `target_in` | function `target_in` |
| `testing` | Contract suites that every implementation of an sdk protocol must pass. |
