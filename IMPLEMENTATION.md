# app-anything — Implementation plan

*30 November 2026. The end-to-end plan for building the repository described in [README.md](README.md). It fixes the architecture, the patterns, every component and its interface, the test suite, the documentation layer, the tooling and the order of work. Names and signatures are proposals precise enough to start coding from; anything still open is listed in section 19.*

## Contents

1. [Quality bar and how it is enforced](#1-quality-bar-and-how-it-is-enforced)
2. [Architecture](#2-architecture)
3. [Repository layout](#3-repository-layout)
4. [Kernel: registries, catalog, errors, events, ports](#4-kernel)
5. [Spec: the format as code](#5-spec-the-format-as-code)
6. [Project: loading and detection](#6-project-loading-and-detection)
7. [Checks: rules, facts, engine, reporters](#7-checks)
8. [Host: the Python reference host](#8-host-the-python-reference-host)
9. [Runtime providers](#9-runtime-providers)
10. [Packer and package](#10-packer-and-package)
11. [Creators](#11-creators)
12. [Operations and adapters](#12-operations-and-adapters)
13. [Agent layer](#13-agent-layer)
14. [Test suite](#14-test-suite)
15. [Documentation layer](#15-documentation-layer)
16. [Tooling, CI and release](#16-tooling-ci-and-release)
17. [Phases](#17-phases)
18. [Feature scope: v0.1 and later](#18-feature-scope)
19. [Spikes and open questions](#19-spikes-and-open-questions)

---

## 1. Quality bar and how it is enforced

A principle that is not enforced by a tool or a test drifts. Every principle below names its enforcement.

| Principle | Concretely | Enforced by |
|---|---|---|
| **One source of truth** | The manifest schema, rule catalogue, capability tables, CLI reference, MCP tool list and error codes are all generated from code | Docs-freshness test: regenerate into a temp dir, diff against committed files |
| **No drifting comments** | Code explains *what* through names and types, tests explain *behaviour*, docs explain *why*. Inline comments only for external constraints, prefixed `# why:` with a link | `tests/meta/test_comment_policy.py` tokenises every source file and rejects other comments |
| **Small, explicit public surface** | Plugins import only `app_anything.sdk`; every package declares `__all__` | import-linter contract; meta-test that `sdk.__all__` symbols each have a one-line docstring |
| **Layered architecture** | Domain never imports I/O; adapters never contain logic | import-linter layer contracts |
| **Registries only at real extension points** | Rules, facts, detectors, manifest sources, runtime providers, creators, reporters, migrations. Nothing else is pluggable | Architecture review; a meta-test lists the registry kinds and fails when one is added without an ADR |
| **No global mutable state** | Decorators *mark* objects; a composition root *collects* them into a `Catalog` passed down explicitly | No module-level registries exist; tests construct their own catalogs |
| **Immutability by default** | Domain objects are frozen, slotted dataclasses; collections are tuples and `Mapping`s | ruff rules + pyright strict |
| **Typed throughout** | No `Any` in `spec`, `sdk`, `checks` | pyright strict in CI |
| **Small units** | Cyclomatic complexity ≤ 8, ≤ 40 statements per function, modules under ~300 lines | ruff `C901`, `PLR0915`; module-length meta-test |
| **Deterministic output** | Sorted iteration, canonical JSON, reproducible archives | Golden tests; double-run equality test for `pack` |
| **Stdlib-only core** | `app_anything` has zero runtime dependencies (like reach). Creators may depend on what they need | A test reads the core `pyproject.toml` and asserts `dependencies = []` |
| **Every extension is tested the same way** | Each interface ships an abstract contract test that every implementation, built-in or third-party, must pass | Contract test suites in `app_anything.sdk.testing` |
| **Validate the real thing** | Dynamic checks spawn the real backend; creator conformance launches the real built artifact | Conformance suites in CI |

Two habits complete the list. **Decisions are recorded, not remembered:** every choice with an alternative gets a short ADR, which by design never changes after acceptance. **Examples are fixtures:** every example project in the repository is exercised by tests, so examples cannot rot.

---

## 2. Architecture

### Layers

```mermaid
flowchart TB
  subgraph AD["adapters"]
    CLI["cli"]
    MCP["mcp"]
  end
  OPS["operations<br/>init · check · dev · pack · create · doctor · describe · explain · upgrade · docs"]
  subgraph SV["services"]
    PRJ["project"]
    CHK["checks"]
    HST["host"]
    RT["runtimes"]
    PK["pack"]
    CR["creators"]
    DG["docgen"]
  end
  SPEC["spec<br/>manifest · capabilities · contract · package · targets · versions"]
  KER["kernel<br/>registry · catalog · errors · events · ports"]
  SDK["sdk<br/>curated façade for plugins"]
  PLUG["plugins<br/>creators · rules · runtimes · detectors"]
  AD --> OPS --> SV --> SPEC --> KER
  SDK --> SPEC
  SDK --> KER
  PLUG --> SDK
```

| Layer | Owns | May import |
|---|---|---|
| `kernel` | Generic machinery: registry, catalog, error base, events, port protocols | stdlib |
| `spec` | The format as pure data: manifest model, codec and schema reflection, capabilities, contract, package model, targets, versions, migrations | `kernel` |
| services (`project`, `checks`, `host`, `runtimes`, `pack`, `creators`, `docgen`) | Behaviour over the spec | `spec`, `kernel`, and each other only along the arrows in the next table |
| `operations` | Use cases: one function per user-visible action, typed request and result | services |
| `adapters` | Translation only: CLI arguments and MCP JSON to operation requests, results to output | `operations` |
| `sdk` | The stable, documented surface for plugin authors | re-exports from `spec`, `kernel`, selected service types |

Allowed dependencies between services (anything else fails import-linter):

| Service | May use |
|---|---|
| `project` | — |
| `checks` | `project`, `host` (for dynamic facts), `creators` (for target assessment) |
| `host` | `runtimes` |
| `runtimes` | — |
| `pack` | `project`, `checks`, `runtimes` |
| `creators` | `runtimes` |
| `docgen` | everything read-only, through the catalog |

### Composition root

One function builds the world; nothing else wires dependencies.

```python
def build_catalog(*, plugins: bool = True) -> Catalog:
    catalog = Catalog.empty()
    catalog = catalog.extend(builtin.contributions())
    if plugins:
        catalog = catalog.extend(entry_point_contributions())
    return catalog.freeze()
```

`adapters/cli` and `adapters/mcp` call `build_catalog()` once and pass an `OperationContext` (catalog, ports, event sink) into operations. Tests build catalogs containing exactly what they need.

### Patterns used, and where

| Pattern | Where | Why here |
|---|---|---|
| **Mark-and-collect registration** | Rules, facts, detectors, sources, reporters, migrations | Declaration stays next to the code; registration has no side effects |
| **Plugin discovery** (entry points + external executables) | Creators, runtime providers, rules, detectors | Third parties extend without forking |
| **Strategy** behind `Protocol`s | Runtime providers, creators, reporters, manifest sources, process control per OS | Swap behaviour without conditionals |
| **Dependency injection by type** | Fact resolver in checks | Rules declare what they need; expensive facts (a backend probe) are computed once and shared |
| **Pipeline** | Packer steps; check stages | Ordered, individually testable steps |
| **Adapter** | External creators over a JSON protocol; CLI and MCP over operations | One interface, many transports |
| **Value objects** | `AppId`, `AppVersion`, `CapabilityId`, `RuleId`, `Target` | Validation at construction; invalid states unrepresentable |
| **Ports and adapters** for nondeterminism | Process launching, HTTP probing, clock, environment | Fakes in tests; no filesystem abstraction (tests use real temp dirs, which is simpler and faithful) |
| **Observer** | Typed events from long operations | Progress reaches CLI, MCP and tests without printing from services |
| **State machine** | Host session lifecycle | Explicit, testable transitions |
| **Version converter chain** | Manifest migrations between format versions | Same idea as ONNX's version converter |
| **Builder** (tests only) | `ProjectBuilder` for fixture projects | Readable, minimal fixtures in code |

Deliberately avoided: inheritance hierarchies (protocols and composition instead), a service locator (explicit passing instead), a generic event bus with string topics (typed events instead), a filesystem abstraction (real temp dirs instead).

### Data flow end to end

```mermaid
flowchart LR
  P["Project on disk"] --> L["project.load<br/>sources + provenance"]
  L --> EM["EffectiveManifest"]
  EM --> C["checks.run<br/>static + dynamic"]
  C --> R["Report"]
  EM --> K["pack.run<br/>pipeline"]
  R --> K
  K --> PKG["Package (.aapkg)"]
  PKG --> S["creators.select<br/>capabilities vs target"]
  S --> CR["Creator.create"]
  CR --> ART["Artifacts<br/>.app · .dmg · .msi · AppImage · web folder · Xcode project"]
```

---

## 3. Repository layout

A uv workspace: the core package plus one package per reference creator, so that the built-in creators reach the core through exactly the same `sdk` path as third-party ones.

```
app-anything/
├─ README.md                      what and why, quickstart (executed in tests)
├─ IMPLEMENTATION.md              this file, until the code supersedes it
├─ AGENTS.md                      rules for coding agents working on this repo
├─ CHANGELOG.md
├─ LICENSE                        Apache-2.0
├─ pyproject.toml                 workspace root: dev tools, ruff, pyright, pytest, import-linter
├─ uv.lock
│
├─ spec/                          normative specification, versioned with the format
│  ├─ format.md                   MUST/SHOULD prose; links into generated tables
│  ├─ contract.md                 runtime contract and handshake
│  ├─ package.md                  package layout
│  ├─ creator-protocol.md         external creator JSON protocol
│  └─ generated/                  written by `app-anything docs`, committed, freshness-tested
│     ├─ manifest.schema.json
│     ├─ package.schema.json
│     ├─ capabilities.md
│     ├─ contract.json            consumed by the Rust runner's tests
│     ├─ rules.md
│     └─ support-matrix.md
│
├─ src/app_anything/
│  ├─ __init__.py                 __version__ only
│  ├─ kernel/                     registry.py catalog.py errors.py events.py ports.py marks.py
│  ├─ spec/
│  │  ├─ reflect/                 decode.py encode.py schema.py fields.py
│  │  ├─ manifest.py  values.py  capabilities.py  contract.py
│  │  ├─ package.py  targets.py  versions.py  compat.py
│  │  └─ migrations/              __init__.py v0_1.py
│  ├─ project/
│  │  ├─ loader.py  provenance.py  project.py
│  │  ├─ sources/                 app_anything.py web_manifest.py package_json.py pyproject.py procfile.py
│  │  └─ detect/                  engine.py proposal.py detectors/ (static.py vite.py next.py flask.py fastapi.py express.py http_server.py …)
│  ├─ checks/
│  │  ├─ rule.py  finding.py  facts.py  resolver.py  engine.py  report.py
│  │  ├─ facts/                   frontend.py references.py icon.py probe.py target.py
│  │  ├─ rules/                   manifest.py frontend.py backend.py files.py security.py assets.py targets.py
│  │  └─ reporters/               text.py json.py sarif.py markdown.py
│  ├─ host/
│  │  ├─ session.py  states.py  environment.py  ports.py  health.py  logs.py  probe.py  shims.py
│  │  └─ process/                 base.py posix.py windows.py
│  ├─ runtimes/                   provider.py python.py node.py binary.py cache.py
│  ├─ pack/                       pipeline.py steps.py digest.py archive.py reader.py
│  ├─ creators/                   discovery.py external.py selection.py doctor.py
│  ├─ operations/                 base.py init.py check.py dev.py pack.py create.py doctor.py describe.py explain.py upgrade.py docs.py
│  ├─ adapters/
│  │  ├─ cli/                     main.py arguments.py render.py
│  │  └─ mcp/                     server.py protocol.py tools.py
│  ├─ docgen/                     generate.py pages/ (one module per generated page)
│  ├─ builtin.py                  the list of built-in contributions
│  └─ sdk/                        __init__.py (re-exports) testing/ (contract suites, pytest plugin)
│
├─ creators/
│  ├─ web/                        package app-anything-create-web (Python, Pillow)
│  ├─ desktop/                    package app-anything-create-desktop (Python orchestrator)
│  │  ├─ src/app_anything_create_desktop/
│  │  └─ runner/                  Rust crate aa-runner (Tauri 2)
│  └─ mobile/                     package app-anything-create-mobile (Capacitor), later phase
│
├─ conformance/
│  ├─ host/                       cases/*.json + backends/*.py (misbehaving backends)
│  └─ creators/                   sample projects, one per capability profile
│
├─ examples/                      ported projects: static-site, vite-react, flask-notes, express-api, python-http (reach-like)
│
├─ skills/
│  └─ app-anything-port/          SKILL.md + references/
│
├─ docs/
│  ├─ tutorials/  how-to/  explanation/
│  ├─ reference/                  generated: cli.md operations.md errors.md events.md sdk.md
│  └─ decisions/                  ADR-0001 … (immutable once accepted)
│
└─ tests/
   ├─ unit/                       mirrors src/app_anything
   ├─ contract/                   built-ins run the sdk contract suites
   ├─ rules/                      per-rule pass/fail fixtures + meta-test
   ├─ conformance/                runs conformance/host against the Python host
   ├─ integration/                operation-level tests across services
   ├─ e2e/                        real creators, real artifacts (marked)
   ├─ meta/                       architecture, comment policy, docs freshness, public surface
   ├─ fakes/                      fake ports: launcher, clock, http, environment
   └─ builders/                   ProjectBuilder, PackageBuilder
```

Naming: the format folder is `app-anything/`, the manifest `app-anything/manifest.json`, the package extension `.aapkg`. All three are constants in `spec/constants.py`, so renaming is one edit.

---

## 4. Kernel

### Marks and the generic registry

Decorators attach metadata; they do not register. That keeps imports free of side effects and lets tests compose arbitrary subsets.

```python
MARK = "__app_anything_mark__"


@dataclass(frozen=True, slots=True)
class Mark(Generic[T]):
    kind: ContributionKind
    value: T


def marked(kind: ContributionKind, value: T) -> Callable[[F], F]:
    def apply(target: F) -> F:
        setattr(target, MARK, Mark(kind, value))
        return target
    return apply


def collect(module: ModuleType) -> tuple[Contribution, ...]:
    return tuple(
        Contribution(mark.kind, mark.value, obj)
        for obj in vars(module).values()
        if (mark := getattr(obj, MARK, None)) is not None
    )
```

```python
class Registry(Generic[K, T]):
    def __init__(self, kind: str, key: Callable[[T], K]) -> None: ...
    def add(self, item: T) -> Self: ...
    def get(self, key: K) -> T: ...
    def find(self, key: K) -> T | None: ...
    def __iter__(self) -> Iterator[T]: ...
    def __len__(self) -> int: ...
```

- `add` on a duplicate key raises `DuplicateContribution` naming both origins.
- `get` on a missing key raises `UnknownContribution` with close matches from `difflib`, so a typo in `--creator deskop` answers "did you mean `desktop`?".
- Iteration is sorted by key: deterministic output everywhere.

### Catalog

```python
@dataclass(frozen=True, slots=True)
class Catalog:
    rules: Registry[RuleId, Rule]
    facts: Registry[type, FactProvider]
    detectors: Registry[str, Detector]
    sources: Registry[str, ManifestSource]
    runtimes: Registry[str, RuntimeProvider]
    creators: Registry[str, Creator]
    reporters: Registry[str, Reporter]
    migrations: Registry[FormatVersion, Migration]
    capabilities: CapabilityCatalog

    @classmethod
    def empty(cls) -> Catalog: ...
    def extend(self, contributions: Iterable[Contribution]) -> Catalog: ...
    def freeze(self) -> Catalog: ...
```

Plugin discovery, in `kernel/plugins.py`: for each entry-point group (`app_anything.rules`, `.facts`, `.detectors`, `.sources`, `.runtimes`, `.creators`, `.reporters`) load the target module and `collect` it. A plugin that fails to import becomes a `PluginLoadError` event and a `doctor` finding, never a crash of an unrelated command.

### Errors

```python
class AppAnythingError(Exception):
    code: ClassVar[ErrorCode]
    def __init__(self, message: str, *, hint: str | None = None) -> None: ...
```

One subclass per failure family: `ManifestError`, `PackageError`, `HostError`, `RuntimeProviderError`, `CreatorError`, `PluginLoadError`, `ToolchainMissing`. Each has a stable code (`E101` …) and a docs anchor; `docs/reference/errors.md` is generated from the subclasses. Expected problems in a project are **findings**, not exceptions: exceptions mean "the tool could not do its job".

### Events

Typed, frozen dataclasses with a common base; services accept an `EventSink`.

```python
class EventSink(Protocol):
    def emit(self, event: Event) -> None: ...
```

Examples: `StepStarted(step)`, `StepFinished(step, seconds)`, `BackendSpawned(argv, pid)`, `HealthPolled(attempt, status)`, `BackendReady(url, seconds)`, `ArtifactWritten(path, kind)`, `PluginLoadFailed(entry_point, error)`. Sinks: `ConsoleSink` (CLI), `JsonLinesSink` (`--format json`), `CollectingSink` (MCP replies and tests). `docs/reference/events.md` is generated.

### Ports

Only what is slow, nondeterministic or OS-specific gets a port.

| Port | Real | Fake (tests) |
|---|---|---|
| `ProcessLauncher` | `host/process/posix.py`, `windows.py` | `FakeLauncher` scripting exits, output, survivors |
| `HttpProbe` | `urllib` with timeouts | `FakeHttp` with scripted responses |
| `Clock` | `time.monotonic`, `time.sleep` | `FakeClock` advancing virtually |
| `Environment` | `os.environ`, `sys.platform`, `shutil.which` | `FakeEnvironment` |

---

## 5. Spec: the format as code

The spec package *is* the format. JSON Schema, reference docs and the Rust runner's test data are generated from it.

### Reflection: one model, three outputs

A small reflection layer (`spec/reflect/`, ~400 lines in total) walks frozen dataclasses and their type hints:

| Function | Produces |
|---|---|
| `decode(cls, data, path="$")` | A typed instance, or `DecodeError` listing every problem with its JSON path (`$.backend.runtime: expected "<name><specifier>", got 3`) |
| `encode(obj)` | Canonical JSON-compatible data: sorted keys, defaults omitted |
| `schema(cls)` | JSON Schema (draft 2020-12) with `description` from field metadata |

Field documentation lives in field metadata, the one place it is rendered from:

```python
@dataclass(frozen=True, slots=True)
class Frontend:
    dist: RelPath = field(metadata=doc("Folder containing index.html, relative to the project root."))
    build: Command | None = field(default=None, metadata=doc("Command that produces `dist`."))
    served_by: ServedBy = field(default=ServedBy.HOST, metadata=doc("`host` serves files itself; `backend` means the backend serves them."))
```

Supported types are deliberately limited: dataclasses, `str`, `int`, `float`, `bool`, enums, `tuple[T, ...]`, `Mapping[str, T]`, `T | None`, and value objects registered with a codec. Pydantic is not used, so the core stays dependency-free and the reflection stays small enough to read in one sitting.

### Value objects

| Type | Rule |
|---|---|
| `AppId` | Reverse-DNS, ≥ 2 segments, `[a-z0-9-]` per segment |
| `AppVersion` | SemVer; `build_number()` derives the numeric form MSI and `CFBundleVersion` need |
| `CapabilityId` | `domain.name`, or `x-vendor.name` for vendor extensions |
| `RuleId` | `AA` + three digits |
| `RelPath` | Relative, no `..`, POSIX separators |
| `Command` | `tuple[str, ...]` argv; a string form is accepted and split with `shlex` at decode time |
| `RuntimeRequirement` | `name` + PEP 440-style specifier (`python>=3.9`, `node>=20`) |

### Manifest model

```python
@dataclass(frozen=True, slots=True)
class Manifest:
    format: FormatVersion
    capabilities_version: int
    id: AppId
    name: str
    version: AppVersion
    requires: tuple[CapabilityId, ...]
    frontend: Frontend
    backend: Backend | None = None
    config: Mapping[str, ConfigField] = field(default_factory=dict)
    window: Window = Window()
    integration: Integration = Integration()
    update: UpdateFeed | None = None
    extensions: Mapping[str, JsonObject] = field(default_factory=dict)
```

| Type | Fields |
|---|---|
| `Backend` | `runtime: RuntimeRequirement`, `entry: Command`, `sources: tuple[Glob, ...]`, `lock: RelPath \| None`, `health: UrlPath = "/healthz"`, `start_timeout: Seconds = 30`, `stop_timeout: Seconds = 5`, `prebuilt: Mapping[TargetTriple, RelPath]` |
| `ConfigField` | `type: directory \| file \| string \| boolean`, `title`, `required`, `env: EnvName`, `access: read \| read-write` (directories) |
| `Window` | `title`, `width`, `height`, `min_width`, `min_height`, `resizable` |
| `Integration` | `file_types: tuple[FileType, ...]`, `url_schemes: tuple[str, ...]` |
| `UpdateFeed` | `url`, `public_key`, `channel` |

`extensions` holds `x-<creator>` blocks as opaque JSON; the core validates only that keys start with `x-`.

Signing has no field. Credentials reach creators only at `create` time.

### Capabilities

```python
@dataclass(frozen=True, slots=True)
class Capability:
    id: CapabilityId
    summary: str
    since: int


CAPABILITY_SET_1 = CapabilitySet(
    version=1,
    members=(
        Capability(CapabilityId("ui.static"), "Frontend folder rendered in a window", 1),
        Capability(CapabilityId("backend.process"), "Local process serving HTTP on the given port", 1),
        Capability(CapabilityId("backend.wasm"), "Backend logic running inside the webview", 1),
        Capability(CapabilityId("fs.app-data"), "Private writable data directory", 1),
        Capability(CapabilityId("fs.user-folder"), "Folder chosen by the user", 1),
        Capability(CapabilityId("net.outbound"), "Requests to the internet", 1),
        Capability(CapabilityId("os.file-associations"), "Open declared file types from the OS", 1),
        Capability(CapabilityId("os.url-schemes"), "Open scheme:// links", 1),
        Capability(CapabilityId("os.notifications"), "Native notifications", 1),
        Capability(CapabilityId("update.feed"), "Self-update from an author-run feed", 1),
    ),
)
```

Published capability sets are frozen: a snapshot test fails if a released set changes. New capabilities go into the next set. Vendor capabilities (`x-acme.bluetooth`) are allowed; creators may support them; the core never interprets them.

### Support levels and compatibility

```python
class Support(Enum):
    FULL = "full"
    PARTIAL = "partial"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class CapabilitySupport:
    capability: CapabilityId
    level: Support
    note: str = ""


def assess(requires: Iterable[CapabilityId], offered: Mapping[CapabilityId, CapabilitySupport]) -> Compatibility: ...
```

`Compatibility` holds `missing`, `partial` (with notes) and `ok`. It is pure, so it is property-tested.

### Runtime contract as data

```python
@dataclass(frozen=True, slots=True)
class ContractRule:
    id: str
    applies_to: CapabilityId
    statement: str


ENV_PORT = EnvName("PORT")
ENV_HOST = EnvName("HOST")
ENV_DATA_DIR = EnvName("APP_DATA_DIR")
ENV_TOKEN = EnvName("APP_TOKEN")
ENV_PARENT_PID = EnvName("APP_PARENT_PID")
```

| ID | Statement |
|---|---|
| B1 | Bind `127.0.0.1` on `PORT`, no other address |
| B2 | Answer `backend.health` with 2xx once ready |
| B3 | Never open a browser |
| B4 | Write own state only under `APP_DATA_DIR`; user files only inside granted config folders |
| B5 | Exit within `stop_timeout` after stdin closes or SIGTERM |
| B6 | Log to stdout and stderr |
| B7 | Reject non-asset requests without the token (required for `--release` checks) |
| F1 | `index.html` at the root of `frontend.dist` |
| F2 | Relative URLs for assets and API calls |
| F3 | Nothing essential from the network |
| F4 | No hard-coded host or port |
| F5 | Strict-CSP compatible: no inline handlers, no `eval` |

Token handshake (B7): the host opens the first page as `/?app_token=<token>`; the backend answers with a `Set-Cookie: app_token=…; HttpOnly; SameSite=Strict; Path=/` and a redirect, and from then on requires the cookie or an `Authorization: Bearer` header. This is the Jupyter approach and needs no shell-side proxy. `contract.json` in `spec/generated/` carries the env names, rule IDs and token parameter names for the Rust runner.

### Package model

```python
@dataclass(frozen=True, slots=True)
class PackageManifest:
    package_format: int
    manifest: Manifest
    backend_form: BackendForm
    files: Mapping[RelPath, Digest]
    digest: Digest
    created_with: str
    checks: CheckSummary
```

### Versions and migrations

```python
@dataclass(frozen=True, slots=True)
class Migration:
    source: FormatVersion
    target: FormatVersion
    apply: Callable[[JsonObject], JsonObject]
```

`upgrade(raw)` follows the chain from the document's version to the current one; `app-anything upgrade` rewrites a project's manifest. Each migration ships golden before/after fixtures.

### Targets

`Target(platform: Platform, arch: Arch)` with `triple` (`aarch64-apple-darwin` …) and short names (`macos`, `macos-arm64`, `windows-x64`, `linux-x64`, `web`, `android`, `ios`). Parsing accepts both forms.

---

## 6. Project: loading and detection

### Manifest sources and provenance

```python
class ManifestSource(Protocol):
    id: str
    precedence: int
    def read(self, root: Path) -> PartialManifest | None: ...


@dataclass(frozen=True, slots=True)
class Provenance:
    source: str
    file: RelPath
    pointer: str
```

`PartialManifest` maps field paths (`name`, `window.title`, `version`) to `(value, Provenance)`.

| Source | Precedence | Provides |
|---|---|---|
| `app-anything/manifest.json` | 100 | everything; always wins |
| `manifest.webmanifest` | 50 | `name`, `short_name` → `window.title`, `file_handlers` → `integration.file_types`, `protocol_handlers` → `integration.url_schemes` |
| `package.json` | 40 | `name`, `version`, `scripts.build` → `frontend.build` |
| `pyproject.toml` | 40 | `name`, `version`, `requires-python` → `backend.runtime` |
| `Procfile` | 10 | `web:` → `backend.entry` |

`project.load(root, catalog) -> Project` merges by precedence, decodes into a `Manifest` and keeps the provenance map. `check --effective-config` prints every field with its source, so nothing is hidden. Merge is pure and property-tested (precedence order, idempotence, provenance completeness).

### Detection (only in `init`)

```python
class Detector(Protocol):
    id: str
    facet: Facet
    def detect(self, root: Path) -> Proposal | None: ...


@dataclass(frozen=True, slots=True)
class Proposal:
    detector: str
    facet: Facet
    values: Mapping[FieldPath, JsonValue]
    confidence: float
    evidence: tuple[Evidence, ...]
```

Facets: `frontend`, `backend`, `identity`. `init` runs all detectors, picks the strongest proposal per facet, and:

- writes an explicit manifest when every facet is unambiguous;
- otherwise returns a list of `Question`s (with candidate answers and evidence) and writes nothing. Answers come back as `init --answer frontend.dist=build`. An agent can work through this loop without guessing.

Built-in detectors: plain static (`index.html` at root or `public/`), Vite, Next.js static export, Create React App, SvelteKit static adapter, Python `http.server`, Flask, FastAPI, Express, generic Node `http`. Each detector has a positive and a negative fixture.

---

## 7. Checks

### Rules

```python
@dataclass(frozen=True, slots=True)
class RuleMeta:
    id: RuleId
    title: str
    severity: Severity
    phase: Phase
    applies: Applicability
    rationale: str
    fix: str
    contract: str | None = None


def rule(meta: RuleMeta) -> Callable[[RuleFn], RuleFn]:
    return marked(ContributionKind.RULE, meta)
```

A rule is a function taking a `CheckContext` and yielding findings. It declares the facts it needs by asking the context; it never does I/O itself.

```python
@rule(RuleMeta(
    id=RuleId("AA110"),
    title="Frontend uses relative URLs",
    severity=Severity.ERROR,
    phase=Phase.STATIC,
    applies=Applicability.always(),
    rationale="The app's origin is chosen by the host and differs per target.",
    fix="Remove the leading slash: `/vendor/x.js` becomes `vendor/x.js`.",
    contract="F2",
))
def relative_urls(ctx: CheckContext) -> Iterator[Finding]:
    for ref in ctx.fact(FrontendReferences).root_absolute:
        yield ctx.fail(ref.location, f"root-absolute URL {ref.url!r}")
```

`Applicability` is a small combinator set: `always()`, `requires(cap)`, `has_backend()`, `target_in(...)`, `release_only()`, joined with `&` and `|`. Inapplicable rules produce a `skipped` result with the reason, so the report shows what was *not* checked.

### Facts and the resolver

```python
def fact(provider: Callable[..., T]) -> Callable[..., T]:
    return marked(ContributionKind.FACT, provider)


@fact
def frontend_references(project: Project, files: FrontendFiles) -> FrontendReferences: ...


@fact
def backend_probe(project: Project, host: HostServices) -> BackendProbe: ...
```

The resolver inspects a provider's parameter annotations, resolves each dependency (recursively, memoised per check run), and detects cycles. Tests override any fact: `resolver.provide(BackendProbe, canned_probe)`. Dynamic rules therefore share one backend run, and every rule is testable without spawning anything.

| Fact | Computed from | Used by |
|---|---|---|
| `Project`, `EffectiveManifest` | loader | everything |
| `FrontendFiles` | walk of `frontend.dist` | frontend rules |
| `FrontendReferences` | HTML and JS/CSS URL scan (tokeniser-based, not regex soup) | AA110–AA114 |
| `IconInfo` | PNG header and pixels (stdlib decoder for 8-bit RGBA PNG) | AA5xx |
| `BackendProbe` | one host session in probe mode | AA2xx, AA3xx, AA4xx |
| `TargetAssessment` | `compat.assess` against creators offering the target | AA6xx |

### Engine and report

```python
def run_checks(project: Project, catalog: Catalog, options: CheckOptions, ports: Ports, events: EventSink) -> Report: ...
```

Stages: select rules (by phase, `--rule`, `--target`, `--release`) → resolve facts lazily → run rules → sort findings → summarise. A rule that raises becomes an `internal` finding with the traceback in JSON output; the engine never aborts.

```python
@dataclass(frozen=True, slots=True)
class Finding:
    rule: RuleId
    status: Status
    severity: Severity
    message: str
    location: Location | None
    fix: str
    docs: str
```

Exit code: 1 if any finding at or above `--fail-on` (default `error`) failed.

### Reporters

| Reporter | Use |
|---|---|
| `text` | Humans: grouped by file, colour when a TTY |
| `json` | Agents and tools: stable schema `app-anything/check@1`, generated and documented |
| `sarif` | GitHub code scanning annotations |
| `markdown` | PR comments |

### Rule catalogue v0.1

| ID | Phase | Rule | Contract |
|---|---|---|---|
| AA001 | static | Manifest decodes against the schema | — |
| AA002 | static | Format version supported, or upgradable | — |
| AA003 | static | Every required capability exists in the declared set | — |
| AA004 | static | Capabilities match declarations (a `backend` without `backend.process`, config folders without `fs.user-folder`) | — |
| AA010 | static | `id` is not a placeholder (`com.example.*`) | — |
| AA101 | static | `frontend.dist` exists and contains `index.html` | F1 |
| AA110 | static | No root-absolute URLs | F2 |
| AA111 | static | No hard-coded `localhost`/`127.0.0.1` with a port | F4 |
| AA112 | static | No essential assets from remote origins (scripts, styles, fonts) | F3 |
| AA113 | static | No inline event handlers or `eval` | F5 |
| AA114 | static | No references to files missing from `dist` | F1 |
| AA201 | dynamic | Backend starts and the health path returns 2xx within `start_timeout` | B2 |
| AA202 | dynamic | Backend listens on the port from `PORT` | B1 |
| AA203 | dynamic | Backend is unreachable on non-loopback interfaces | B1 |
| AA204 | dynamic | Backend does not try to open a browser | B3 |
| AA205 | dynamic | Backend exits within `stop_timeout` after stdin closes | B5 |
| AA206 | dynamic | No process survives the backend's exit | B5 |
| AA207 | dynamic | Backend writes to stdout/stderr without blocking when output is large | B6 |
| AA301 | dynamic | No writes inside the project tree during a run | B4 |
| AA302 | dynamic | No writes outside `APP_DATA_DIR` and granted folders | B4 |
| AA401 | dynamic | API rejects requests without the token (warning; error with `--release`) | B7 |
| AA402 | dynamic | No wildcard `Access-Control-Allow-Origin` | — |
| AA501 | static | Icon present, PNG, square, ≥ 1024 px | — |
| AA502 | static | Icon has transparency and content inside the central 80 % | — |
| AA601 | static | At least one creator offers each requested `--target` with every required capability | — |
| AA602 | static | Partial support is reported with the creator's note | — |

### How the dynamic facts are measured

| Measurement | Method | Limit, stated in the rule docs |
|---|---|---|
| Listens on `PORT` | Health poll on `127.0.0.1:$PORT` | — |
| Loopback only | Connect to the same port on each non-loopback local address | Skipped when the machine has no other interface |
| Browser opening | `BROWSER` set to a recording shim; PATH shims for `open`, `xdg-open`, `osascript`, `cmd /c start` | Best effort: a backend calling an OS API directly is not seen |
| Writes | Run from a temp copy of the project; `HOME`, `XDG_*`, `APPDATA`, `TMPDIR` pointed into a sandbox; tree snapshots diffed after stop | Writes to absolute system paths outside the sandbox are not seen |
| Shutdown | Close stdin, wait `stop_timeout`, then group/job termination | — |
| Survivors | POSIX: process-group signal 0. Windows: Job Object active-process count | A process that calls `setsid` escapes the group on POSIX |
| Output blocking | Fixture-independent: the host always drains; AA207 runs a probe with a 1 MB output burst through a deliberately slow reader and checks the backend stays responsive | — |

---

## 8. Host: the Python reference host

The host implements the runtime contract's *host* side. It is used by `dev`, by the dynamic checks, and by the conformance suite. The Rust runner in the desktop creator is the second implementation of the same contract (section 11); both are tested against the same language-neutral cases.

### Session lifecycle

```mermaid
stateDiagram-v2
  [*] --> Prepared: build environment, allocate port
  Prepared --> Starting: spawn
  Starting --> Ready: health 2xx
  Starting --> Failed: exited early
  Starting --> Failed: start_timeout
  Ready --> Restarting: unexpected exit, restart policy allows
  Restarting --> Starting: after backoff
  Restarting --> Failed: attempts exhausted
  Ready --> Stopping: stop requested
  Stopping --> Stopped: exited within stop_timeout
  Stopping --> Killed: grace period over, tree terminated
  Stopped --> [*]
  Killed --> [*]
  Failed --> [*]
```

```python
class HostSession:
    def __init__(self, plan: LaunchPlan, services: HostServices, events: EventSink) -> None: ...
    def __enter__(self) -> ReadySession: ...
    def __exit__(self, *exc: object) -> None: ...
    @property
    def state(self) -> SessionState: ...
    def report(self) -> SessionReport: ...
```

Transitions are a table, not scattered `if`s: `TRANSITIONS: Mapping[tuple[SessionState, Trigger], SessionState]`. An illegal transition raises, and a unit test walks the full table.

### Components

| Module | Responsibility |
|---|---|
| `ports.py` | Free loopback port (bind 0); preferred stable port derived from `AppId` hash in 49152–65535, so browser storage survives restarts in `dev` |
| `environment.py` | Builds the child environment: contract variables, config variables, sandboxed home in probe mode, shims on `PATH` |
| `process/base.py` | `ProcessHandle` protocol: `pid`, `stdin_close()`, `terminate_tree()`, `kill_tree()`, `alive_members()`, `wait(timeout)` |
| `process/posix.py` | `start_new_session=True`; `killpg` with SIGTERM then SIGKILL |
| `process/windows.py` | `CREATE_NEW_PROCESS_GROUP`; Job Object via `ctypes` with `KILL_ON_JOB_CLOSE`; active-process count for survivors |
| `logs.py` | Two drain threads per child into a rotating file under the data directory and an in-memory tail ring |
| `health.py` | Poll state machine with Docker's semantics: fast interval during `start_period`, then timeout |
| `probe.py` | Probe mode: snapshots, shims, loopback test, output-burst test; returns `BackendProbe` |
| `shims.py` | Writes recording shims into a temp `bin/` per OS |

Restart policy (used by `dev --watch` and mirrored by the runner): delays 1, 2, 5, 5, 5 seconds, then `Failed`; the attempt counter resets after 300 healthy seconds. Values from the field-tested template in the research.

### `dev`

`app-anything dev` = load project → build `LaunchPlan` (runtime provider's `host_launch`) → `HostSession` → open the URL in the system browser (allowed: the *host* opens it, not the backend) or in a native window when the optional `app-anything[window]` extra (pywebview) is installed → stream logs → stop on Ctrl+C with the contract's shutdown order.

---

## 9. Runtime providers

```python
class RuntimeProvider(Protocol):
    id: str
    def accepts(self, requirement: RuntimeRequirement) -> bool: ...
    def host_launch(self, project: Project, backend: Backend) -> LaunchSpec: ...
    def collect(self, project: Project, backend: Backend, dest: Path) -> CollectedBackend: ...
    def materialize(self, collected: CollectedBackend, target: Target, dest: Path, tools: Toolchain) -> LaunchSpec: ...
    def requirements(self, target: Target) -> tuple[HostRequirement, ...]: ...
```

| Method | When | Python provider | Node provider | Binary provider |
|---|---|---|---|---|
| `host_launch` | `dev`, `check` | `uv run` in the project if `uv.lock` exists, else the local interpreter | `node <entry>` | the prebuilt binary for the host triple |
| `collect` | `pack` | Copy `backend.sources`, the lock file and the entry; refuse without a lock | Same, with `package-lock.json` or equivalent | Copy `backend.prebuilt` binaries |
| `materialize` | `create` | Download python-build-standalone for the target (checksum-verified, cached), install locked wheels for the target platform into it, return an argv into the bundled interpreter | Node single-executable build or a bundled Node runtime | Pass through the matching triple |
| `requirements` | `doctor` | `uv` present | `node` present | — |

The cache lives at the platform's user cache directory (`~/Library/Caches/app-anything`, `%LOCALAPPDATA%\app-anything\cache`, `$XDG_CACHE_HOME/app-anything`), keyed by provider, version and triple; every download is verified against published checksums.

---

## 10. Packer and package

### Pipeline

```python
class PackStep(Protocol):
    name: str
    def run(self, state: PackState) -> PackState: ...


PIPELINE: tuple[PackStep, ...] = (
    ResolveManifest(),
    GateOnChecks(),
    BuildFrontend(),
    CopyFrontend(),
    CollectBackend(),
    CopyAssets(),
    WriteReports(),
    WritePackageManifest(),
    Archive(),
)
```

The step list is a plain tuple in one place. It is not a registry: packing has no extension point that justifies one. `PackState` is immutable; each step returns a new one. Every step is unit-tested in isolation with a hand-built state.

| Step | Does |
|---|---|
| `ResolveManifest` | Freezes the effective manifest: every inherited value made explicit |
| `GateOnChecks` | Runs static checks (and dynamic unless `--no-dynamic`); errors abort unless `--allow-errors` |
| `BuildFrontend` | Runs `frontend.build` if declared, streaming output as events |
| `CopyFrontend` | Copies `dist` |
| `CollectBackend` | Delegates to the runtime provider's `collect` |
| `CopyAssets` | Icon and optional monochrome icon |
| `WriteReports` | The check report as `reports/check.json` |
| `WritePackageManifest` | `aapkg.json` with per-file digests and the tree digest |
| `Archive` | Optional `.aapkg` zip: sorted entries, fixed timestamps (`SOURCE_DATE_EPOCH` honoured) |

### Layout

```
org.reach.viewer-0.1.0.aapkg/
├─ aapkg.json             PackageManifest
├─ frontend/              built frontend
├─ backend/
│  ├─ source/             collected sources, lock file, entry   (portable form)
│  └─ bin/<triple>/       prebuilt binaries                     (escape hatch)
├─ assets/icon.png
└─ reports/check.json
```

`pack/reader.py` opens a package folder or zip, verifies digests and returns a read-only `PackageView` (the only way creators see a package).

Determinism is tested: packing the same project twice yields byte-identical archives.

---

## 11. Creators

### The SDK interface

```python
@dataclass(frozen=True, slots=True)
class CreatorInfo:
    id: str
    version: str
    targets: tuple[Target, ...]
    capability_set: int
    offers: Mapping[CapabilityId, CapabilitySupport]
    protocol: int = 1


class Creator(Protocol):
    def describe(self) -> CreatorInfo: ...
    def requirements(self, target: Target) -> tuple[HostRequirement, ...]: ...
    def create(self, request: CreateRequest) -> CreateResult: ...


@dataclass(frozen=True, slots=True)
class CreateRequest:
    package: PackageView
    target: Target
    out_dir: Path
    options: Mapping[str, JsonValue]
    signing: SigningCredentials | None
    tools: Toolchain
    events: EventSink


@dataclass(frozen=True, slots=True)
class CreateResult:
    artifacts: tuple[Artifact, ...]
    notes: tuple[str, ...] = ()
```

An optional `Smokeable` protocol adds `smoke(artifact) -> SmokeResult` for creators whose artifacts can be launched headlessly; the conformance suite uses it.

`SigningCredentials` is an opaque mapping read from environment variables the creator names in its `describe` output; app-anything never stores or interprets it.

### Discovery and the external protocol

Creators come from three places, all ending up as `Creator` objects in the same registry:

1. built-in packages in this repository, installed as workspace members and found through entry points;
2. third-party Python packages declaring `app_anything.creators` entry points;
3. any executable on `PATH` named `app-anything-create-<id>`, wrapped by `ExternalCreator`.

The external protocol (specified in `spec/creator-protocol.md`) lets creators be written in any language:

| Invocation | stdin | stdout |
|---|---|---|
| `app-anything-create-x describe` | — | one JSON object: `CreatorInfo` |
| `app-anything-create-x requirements --target t` | — | JSON array of requirements |
| `app-anything-create-x create` | `CreateRequest` as JSON (package path instead of a view) | JSON lines: `{"type":"event",…}` …, then exactly one `{"type":"result",…}` or `{"type":"error",…}` |

`ExternalCreator` validates every message against the generated schema and turns protocol violations into `CreatorError` with the offending line.

### Selection

```mermaid
sequenceDiagram
  participant U as User or agent
  participant O as create operation
  participant S as selection
  participant C as Creator
  U->>O: create pkg.aapkg --target macos
  O->>S: candidates(target, package.requires)
  S->>S: describe each creator, assess capabilities
  alt none qualifies
    S-->>U: error listing each candidate and its missing capabilities
  else several qualify and none chosen
    S-->>U: error asking for --creator, listing them
  else one qualifies
    O->>C: requirements(target)
    O->>O: verify host tools, fail early with install hints
    O->>C: create(request)
    C-->>O: events ... result
    O-->>U: artifacts
  end
```

### `doctor`

Aggregates, per target: creator requirements (e.g. Rust ≥ 1.90 and Xcode command-line tools for desktop on macOS), runtime-provider requirements, plugin load failures, cache health. Output: a readiness table and the same JSON envelope as every operation.

### Reference creator: `web`

| | |
|---|---|
| Targets | `web` |
| Offers | `ui.static` full, `backend.wasm` full, `fs.app-data` partial (browser storage), `fs.user-folder` partial (Chromium only), `net.outbound` full |
| Output | A static folder and zip: the frontend, a generated `manifest.webmanifest` (name, colours, 192/512 icons), an optional precaching service worker |
| Dependencies | Pillow, for icon resizing |
| Purpose | The cheapest second creator; proves the package is not desktop-shaped |

### Reference creator: `desktop`

Two parts: a Python orchestrator implementing `Creator`, and `aa-runner`, a generic Tauri 2 application that reads the resolved manifest at start-up.

**Orchestration, strategy 1 (v0.1): generate and build.**

```mermaid
flowchart LR
  PKG["PackageView"] --> RT["runtime.materialize<br/>for target"]
  PKG --> ICON["icons: tauri icon"]
  RT --> GEN["render tauri.conf.json<br/>from a template"]
  ICON --> GEN
  GEN --> BLD["cargo tauri build --target"]
  BLD --> VER["verify artifact<br/>signature + notarization when signing was requested"]
  VER --> OUT[".app · .dmg · .msi · NSIS · AppImage · .deb"]
```

- The runner crate is fixed source in the repository; only `tauri.conf.json` and the resource folder are generated per app.
- The materialized backend and the frontend go into `bundle.resources`; the runner starts the backend from the resource directory. This avoids `externalBin`'s single-file, triple-suffix constraint, which a Python runtime folder cannot meet.
- Signing: when credentials are given, the orchestrator sets Tauri's documented environment variables and, after the build, verifies the result (`codesign --verify --deep --strict`, `stapler validate`). A build that should have been notarized but was not is an error, because the research showed Tauri can finish with a signed but un-notarized app.

**Orchestration, strategy 2 (later): prebuilt runner.** The runner is built once per triple in CI and published. `create` then downloads the runner, assembles the bundle (macOS: `.app` layout, `Info.plist`, `.icns`; Linux: AppDir; Windows: needs a resource editor for the icon) and needs no Rust toolchain. Both strategies sit behind the same `Creator` interface (`desktop` and `desktop-prebuilt`), so the switch is invisible to users.

**The runner (`creators/desktop/runner`, Rust):**

| Module | Responsibility |
|---|---|
| `manifest` | serde model of the resolved manifest (a subset), loaded from the resource directory |
| `contract` | Env names and token parameters; a test asserts they equal `spec/generated/contract.json` |
| `supervisor::spawn` | Start the backend with the contract environment |
| `supervisor::health` | Same poll semantics as the Python host |
| `supervisor::logs` | Drain stdout/stderr to a rotating file in the app's log directory |
| `supervisor::restart` | Same backoff policy as the Python host |
| `supervisor::tree` | `unix.rs`: process groups; `windows.rs`: Job Object with kill-on-close |
| `supervisor::orphans` | PID file with process name; sweep at start only on a name match |
| `config` | Native dialogs for `config` fields; choices persisted in the data directory |
| `window` | Navigation restricted to the app origin; other links to the system browser |
| `error_view` | Local page showing the failure and log tail when the backend cannot start |
| `smoke` | `--smoke`: start, wait for health, load the page, check `document.readyState`, exit 0 |

Tauri plugins: `single-instance`, `dialog`, `opener`, `window-state`; `updater` only when the manifest declares `update`. The capability file grants nothing beyond those.

**Two hosts, one contract.** The Python host and the runner are tested against the same cases:

```
conformance/host/
├─ backends/                     tiny Python scripts, each misbehaving in one way
│  ├─ well_behaved.py   ignores_port.py   never_healthy.py   slow_start.py
│  ├─ exits_early.py    ignores_sigterm.py   spawns_grandchild.py
│  ├─ floods_stdout.py  writes_outside.py    opens_browser.py   crashes_after_ready.py
└─ cases/*.json                  backend + expected session outcome, event sequence, report fields
```

`tests/conformance/test_host.py` runs every case against the Python host; `runner/tests/conformance.rs` runs every case against the runner in a headless `--probe-case` mode. A behaviour change in one host without the other fails CI.

### Reference creator: `mobile` (later phase)

Capacitor-based: generates a Capacitor project with `webDir` pointing at the package frontend, config from the manifest, icons via the Capacitor assets tool. Offers `ui.static`, `backend.wasm`, `fs.app-data`; `fs.user-folder` partial (scoped pickers). Requires Node, plus Xcode or the Android SDK. Output: an Xcode or Gradle project and, when tools allow, an unsigned build.

### Creator conformance suite

Shipped as `app_anything.sdk.testing`, a pytest plugin:

```
pytest --aa-creator=desktop --aa-target=macos
```

For every sample in `conformance/creators/` whose required capabilities the creator offers: pack, create, check artifact shape, and run `smoke` if the creator supports it. Samples cover one capability profile each (static only; static + process backend; process backend + user folder; wasm backend; file associations). Third-party creators run the same suite.

---

## 12. Operations and adapters

### Operations

```python
@dataclass(frozen=True, slots=True)
class OperationSpec(Generic[Req, Res]):
    name: str
    summary: str
    request: type[Req]
    result: type[Res]
    run: Callable[[Req, OperationContext], Res]
    mcp: bool = True


def operation(name: str, summary: str, *, mcp: bool = True) -> Callable[[RunFn], RunFn]: ...
```

Requests and results are frozen dataclasses described with the same field metadata as the manifest. The CLI parser, the MCP tool schemas and `docs/reference/operations.md` are all derived from them through the spec reflection layer. Adding an operation therefore adds a CLI command, an MCP tool and a documentation page with no further wiring.

```python
@dataclass(frozen=True, slots=True)
class CheckRequest:
    project: Path = field(default=Path("."), metadata=cli_positional(doc("Project root.")))
    target: tuple[str, ...] = field(default=(), metadata=doc("Also assess these targets."))
    phase: PhaseSelection = field(default=PhaseSelection.ALL, metadata=doc("static, dynamic or all."))
    release: bool = field(default=False, metadata=doc("Apply release-level severities."))
    rule: tuple[RuleId, ...] = field(default=(), metadata=doc("Run only these rules."))
    fail_on: Severity = field(default=Severity.ERROR, metadata=doc("Lowest severity that fails."))
    effective_config: bool = field(default=False, metadata=doc("Print the merged manifest with provenance."))
```

| Operation | Purpose | MCP |
|---|---|---|
| `init` | Detect and write the manifest, or return questions | yes |
| `check` | Run rules; optional target assessment | yes |
| `explain` | Full documentation of a rule, capability, error code or contract clause | yes |
| `dev` | Run under the contract, interactively | no (long-running) |
| `probe` | One host session in probe mode; returns the report | yes |
| `pack` | Build the package | yes |
| `create` | Build artifacts for a target | yes |
| `doctor` | Host readiness per target | yes |
| `describe` | Capabilities, creators, rules, schema, format versions | yes |
| `upgrade` | Migrate a manifest to the current format version | yes |
| `docs` | Regenerate the generated documentation | no |

### Output envelope and exit codes

Every operation with `--format json` writes one envelope:

```json
{
  "schema": "app-anything/result@1",
  "operation": "check",
  "ok": false,
  "result": {},
  "events": []
}
```

| Exit code | Meaning |
|---|---|
| 0 | Success |
| 1 | The operation ran and found problems (failing findings, incompatible target) |
| 2 | Usage error |
| 3 | Environment not ready (missing toolchain, plugin failed to load) |
| 4 | Internal error (a bug; the JSON envelope carries the traceback) |

### Adapters

- **CLI** (`adapters/cli`): argparse built from `OperationSpec`s; renders results with the selected reporter; maps exceptions to exit codes. No logic.
- **MCP** (`adapters/mcp`): stdio JSON-RPC, stdlib only, following the structure of `reach-mcp`. Tools are generated from operations with `mcp=True`; results are the same JSON envelopes. No logic.

---

## 13. Agent layer

| Piece | Content |
|---|---|
| `skills/app-anything-port/SKILL.md` | Under 150 lines. The loop: `init` → answer questions → `check --format json` → fix by rule ID (using `explain`) → `probe` → `check --target …` → `pack` → `create`. When to stop and ask the human (identity, signing, choosing between incompatible targets) |
| `skills/app-anything-port/references/` | Per-stack porting recipes with before/after diffs: Python `http.server`, Flask, FastAPI, Express, Vite static. Each recipe corresponds to an example project that the test suite ports and checks, so the recipes cannot rot |
| `explain` | Rule documentation comes from the CLI, not from the skill, so the skill never duplicates the catalogue |
| `AGENTS.md` | For agents working *on* this repository: architecture rules, the comment policy, "add a rule" and "add a creator" checklists, the commands that must pass before a change is done |

The skill follows the Agent Skills format and is short and prescriptive, matching the evidence that short skills outperform encyclopedic ones.

---

## 14. Test suite

### Pyramid

```mermaid
flowchart TB
  E2E["e2e: real creators build real artifacts and smoke-launch them<br/>marked, per-OS CI jobs"]
  CONF["conformance: host cases (both hosts) · creator samples"]
  INT["integration: operations across services, fake ports where useful"]
  CON["contract: every implementation runs its interface's suite"]
  UNIT["unit: pure domain and services, fast, the majority"]
  META["meta: architecture · comment policy · docs freshness · public surface · registry completeness"]
  E2E --- CONF --- INT --- CON --- UNIT
  META -.- UNIT
```

| Category | What | Speed target | Runs |
|---|---|---|---|
| unit | Value objects, reflection, merge, compat, state machine, every pack step, every reporter, every rule against built fixtures | whole suite < 10 s | every push, 3 OSes |
| contract | `ManifestSourceContract`, `DetectorContract`, `RuntimeProviderContract`, `ReporterContract`, `CreatorContract` applied to every built-in | < 30 s | every push |
| rules | Meta-test: each rule has a `pass` and a `fail` fixture; the fail fixture triggers exactly that rule | < 20 s | every push |
| conformance (host) | All cases against the Python host; against the runner in the Rust job | < 2 min | every push, 3 OSes |
| integration | `init` → `check` → `pack` → `create` with a fake creator on every example | < 1 min | every push |
| property | Hypothesis: codec round-trip, merge laws, version ordering, migration chains, compat monotonicity | < 30 s | every push |
| golden | JSON reporter output, resolved manifests, generated `tauri.conf.json`, generated docs | — | every push |
| e2e | `web` creator on Ubuntu; `desktop` creator with `--smoke` on macOS, Windows, Linux; `mobile` project generation | minutes | main branch and nightly |
| meta | import-linter, comment policy, `sdk` docstrings, docs freshness, module length, zero core dependencies, every error code and event documented | < 10 s | every push |

### Fixtures

- **`ProjectBuilder`** creates minimal projects in a temp dir from code, so a rule test reads as one paragraph:

```python
def test_aa110_flags_root_absolute_script(tmp_path: Path) -> None:
    project = (
        ProjectBuilder(tmp_path)
        .static_frontend(index='<script src="/app.js"></script>')
        .file("web/app.js", "")
        .build()
    )
    report = check(project, rules=["AA110"])
    assert report.failed_ids() == {"AA110"}
```

- **File fixtures** only where realism matters: `examples/` and `conformance/`.
- **Fake ports** in `tests/fakes/`; a `FakeLauncher` scripts process behaviour so the host state machine is tested without real processes, while the conformance suite covers real processes.

### Markers and selection

`unit` (default), `dynamic` (spawns processes), `e2e`, `needs_rust`, `needs_xcode`, `needs_android`. `pytest` alone runs everything fast; CI jobs opt into the rest.

### Coverage

Branch coverage ≥ 95 % for `kernel`, `spec`, `checks`, `pack`; ≥ 90 % overall. Optional nightly mutation testing (`mutmut`) on `spec` and `checks`, where a surviving mutant usually means a missing test case.

### Rust

`cargo fmt --check`, `cargo clippy -D warnings`, unit tests per module, the shared conformance cases, and a test comparing `contract` constants with `spec/generated/contract.json`.

---

## 15. Documentation layer

### Structure

| Layer | Location | Written by | Drift guard |
|---|---|---|---|
| **Spec** (normative) | `spec/*.md` | Hand, MUST/SHOULD prose, short; tables come from `spec/generated/` | Spec examples are decoded by a test |
| **Generated reference** | `spec/generated/`, `docs/reference/` | `app-anything docs` from the catalog and dataclass metadata | Freshness test |
| **Tutorials** | `docs/tutorials/` | Hand: "Port your first app", "Build for the web and desktop from one package" | Every command block marked `console` is executed by `tests/docs/` against an example project |
| **How-to guides** | `docs/how-to/` | Hand: add a rule, write a creator, write a runtime provider, add a detector, run the conformance suite | Each guide links to a working example in the repo that tests cover |
| **Explanation** | `docs/explanation/` | Hand: architecture, why the ONNX model, two hosts and one contract, the package and portability, security model | Describes *why*, which code cannot show and which changes rarely |
| **Decisions** | `docs/decisions/ADR-NNNN-*.md` | Hand, immutable once accepted; superseded by a new ADR | Format checked by a meta-test (status, date, sections) |

This is the Diátaxis split, with the reference half generated as ONNX does for its operator documentation.

### Generated pages

| Page | Source |
|---|---|
| `manifest.schema.json`, `package.schema.json` | `spec.reflect.schema` |
| `capabilities.md` | Capability sets |
| `rules.md` | Rule registry: id, title, severity, phase, rationale, fix, contract clause |
| `support-matrix.md` | `describe()` of the reference creators |
| `contract.json` | Contract module |
| `docs/reference/cli.md`, `operations.md` | Operation specs |
| `docs/reference/errors.md`, `events.md` | Error and event classes |
| `docs/reference/sdk.md` | Signatures and one-line docstrings of `sdk.__all__` |

### Comment policy

- Allowed: `# why: <reason> (<link>)` for constraints imposed from outside (an OS quirk, a spec clause, an upstream bug), plus tool pragmas (`# noqa`, `# type:`, `# pragma`).
- Docstrings: one line, on `sdk` symbols only. Everything else is named well enough not to need one.
- Enforced by `tests/meta/test_comment_policy.py` using `tokenize`.

### Initial ADRs

| ADR | Decision |
|---|---|
| 0001 | Record architecture decisions |
| 0002 | ONNX model: one format, many creators |
| 0003 | Stdlib-only core |
| 0004 | Dataclass reflection as the single source for schema, decoding and docs |
| 0005 | Mark-and-collect registration; no global registries |
| 0006 | Registries only at the listed extension points |
| 0007 | Package carries the backend as source plus lock file |
| 0008 | Host-chosen `PORT` and HTTP health polling; cookie token handshake |
| 0009 | Two host implementations, one language-neutral conformance suite |
| 0010 | Creators as plugins: entry points and an external JSON protocol |
| 0011 | Tauri for the desktop creator; `bundle.resources` over `externalBin` |
| 0012 | Detection only in `init`; the compiler never guesses |
| 0013 | Comment policy |
| 0014 | Distribution is out of scope; signing is pass-through |

---

## 16. Tooling, CI and release

### Tools

| Concern | Tool |
|---|---|
| Environments and workspace | uv (workspace with core + creator packages) |
| Build backend | hatchling |
| Lint and format | ruff (`E F W I B UP SIM RET PL C90 N PT PTH RUF D`; complexity ≤ 8) |
| Types | pyright strict |
| Architecture | import-linter (layers, service independence, plugins-use-sdk-only) |
| Tests | pytest, pytest-xdist, hypothesis, coverage; syrupy for golden files |
| Rust | cargo fmt, clippy, cargo test; Tauri CLI |
| Pre-commit | ruff, pyright on changed files, docs freshness |

Minimum Python: 3.11 (`tomllib`, `Self`, exception groups).

### CI jobs

| Job | Matrix | Steps |
|---|---|---|
| `quality` | Ubuntu | ruff, pyright, import-linter, meta tests, docs freshness |
| `tests` | Ubuntu, macOS, Windows × Python 3.11–3.13 | unit, contract, rules, integration, property, golden |
| `host-conformance` | Ubuntu, macOS, Windows | Python host against all cases |
| `runner` | Ubuntu, macOS, Windows | cargo fmt/clippy/test, runner conformance |
| `e2e-web` | Ubuntu | examples → package → web creator → headless Chrome loads it |
| `e2e-desktop` | macOS, Windows, Ubuntu | examples → package → desktop creator → `--smoke` |
| `e2e-mobile` | macOS | project generation; Android build on Ubuntu when the phase lands |

Public repository: standard GitHub runners are free.

### Release

- SemVer for the tool; the format and capability sets are versioned independently and stated in every manifest.
- Tagged releases publish all workspace packages to PyPI via trusted publishing (no stored tokens) and, from strategy 2 on, prebuilt runners per triple with checksums and build provenance attestations.
- `CHANGELOG.md` is written per release, by hand: it is history, not documentation of the present, so it does not drift.

---

## 17. Phases

Order principle: a **walking skeleton** first, one thin path from a static project to a built web app, so that every interface exists early and is exercised end to end before any part is deepened.

```mermaid
timeline
  title Implementation phases
  P0 Foundations : workspace, tooling, CI, meta tests, ADR 1-6
  P1 Kernel and spec : registry, catalog, reflection, manifest, capabilities, contract
  P2 Walking skeleton : static project to web app end to end
  P3 Project and static checks : all sources, provenance, static rules, reporters, explain, docgen
  P4 Host : Python host, conformance cases, dynamic rules, probe, dev
  P5 Runtimes and packer : python, node, binary providers; full pipeline
  P6 Desktop creator : runner, orchestrator, macOS then Windows and Linux
  P7 Init : detectors, questions loop
  P8 Agent layer : skill, recipes, MCP adapter, agent ports two foreign apps
  P9 Plugins : external creator protocol, creator conformance suite
  P10 Mobile : Capacitor creator
  P11 Release 0.1 : freeze format 0.1 and capability set 1, publish
```

### P0 — Foundations

| | |
|---|---|
| Deliverables | Workspace `pyproject.toml`, ruff/pyright/import-linter configs, CI `quality` and `tests` jobs, `tests/meta/` (comment policy, module length, zero dependencies, ADR format), `AGENTS.md`, ADR 0001–0006, `CHANGELOG.md` |
| Done when | An empty package passes every gate on three OSes; a deliberately bad file fails each meta-test |

### P1 — Kernel and spec

| | |
|---|---|
| Deliverables | `kernel/` complete; `spec/reflect/`; value objects; `Manifest`; capability set 1; contract module; targets; compat; versions and the migration framework; `docs` operation generating schema, capabilities and contract pages |
| Tests | Unit tests for every value object; reflection round-trip properties; schema golden; compat properties; migration chain tests |
| Done when | `spec/generated/manifest.schema.json` validates every example manifest with an independent JSON Schema validator in a test (dev dependency only) |

### P2 — Walking skeleton

| | |
|---|---|
| Deliverables | Minimal loader (manifest source only); check engine with facts and resolver; rules AA001, AA101, AA110; `json` and `text` reporters; packer with the frontend-only steps; `PackageView`; `sdk` with `Creator` protocol; selection; minimal `web` creator; CLI adapter for `check`, `pack`, `create`; `examples/static-site` |
| Tests | First integration test: `check` → `pack` → `create --target web` on the example; contract suites skeleton |
| Done when | One command sequence turns `examples/static-site` into a web folder that headless Chrome loads, through the same interfaces later phases will use |

### P3 — Project loading and static checks

| | |
|---|---|
| Deliverables | All five manifest sources, provenance, `--effective-config`; facts `FrontendFiles`, `FrontendReferences`, `IconInfo`; static rules AA001–AA114, AA501–AA502, AA601–AA602; `sarif` and `markdown` reporters; `explain`, `describe`; generated rules page |
| Tests | Rule meta-test with pass/fail fixtures for every rule; merge properties; reporter goldens |
| Done when | `check` on a copy of reach lists exactly the static violations known from the research (root-absolute `/pdf/`, missing icon, missing manifest) |

### P4 — Host

| | |
|---|---|
| Deliverables | `host/` complete for POSIX and Windows; conformance backends and cases; `BackendProbe` fact; dynamic rules AA201–AA402; `probe` and `dev` operations |
| Tests | State-machine table test with `FakeLauncher`; conformance suite on three OSes |
| Done when | Every conformance case passes on macOS, Linux and Windows, and reach's dynamic violations (fixed port, browser opening, writes into `webapp/`) are reported |

### P5 — Runtime providers and packer

| | |
|---|---|
| Deliverables | Python, Node and binary providers (`host_launch`, `collect`, `materialize`); runtime cache with checksum verification; full pack pipeline; archive; package reader with digest verification |
| Tests | Provider contract suite; reproducible-archive test; materialize test for the host triple (cross-target behind a marker until spike S1 is resolved) |
| Done when | `examples/flask-notes` and `examples/express-api` pack into verified packages, and their backends run from a materialized runtime on the host |

### P6 — Desktop creator

| | |
|---|---|
| Deliverables | `aa-runner` (all modules in section 11); orchestrator strategy 1; signing pass-through and post-build verification; `doctor` checks for Rust and platform tools |
| Tests | Runner unit tests; runner against the host conformance cases; contract-constants test; `e2e-desktop` with `--smoke` on three OSes |
| Done when | `create --target macos` turns the reach port into a double-clickable app that passes its own `?selftest=1`, and the same package builds on Windows and Linux in CI |

### P7 — Init

| | |
|---|---|
| Deliverables | Detector engine, the built-in detectors, question/answer loop, `init` operation |
| Tests | Positive and negative fixture per detector; `init` round-trip on every example (delete manifest, `init`, compare) |
| Done when | `init` reproduces the committed manifest of every example, asking questions only where the example is genuinely ambiguous |

### P8 — Agent layer

| | |
|---|---|
| Deliverables | `skills/app-anything-port/` with recipes; MCP adapter; generated MCP tool reference |
| Validation | An agent, given only the skill, ports two projects it has not seen (a React + Express app and a Flask app) to passing `check` and a built desktop app. The transcripts are kept as test evidence |
| Done when | Both ports succeed without human edits beyond answering `init` questions; any format change they force is made before P9 |

### P9 — Plugins

| | |
|---|---|
| Deliverables | External creator protocol and `ExternalCreator`; `spec/creator-protocol.md`; `sdk.testing` pytest plugin; a minimal external creator in another language (a shell or Go script) as a test fixture |
| Done when | The external fixture creator passes the creator conformance suite through the same command as the built-ins |

### P10 — Mobile

| | |
|---|---|
| Deliverables | `mobile` creator (Capacitor); samples for static and wasm profiles; capability report examples showing why a process backend cannot target mobile |
| Done when | Static and wasm samples produce Android and iOS projects, and an unsigned Android build in CI |

### P11 — Release 0.1

| | |
|---|---|
| Deliverables | Format 0.1 and capability set 1 frozen (snapshot tests switch on); tutorials and how-to guides complete; PyPI release of all packages |
| Done when | A person who did not write the code follows the tutorial from a clean machine to a working app |

---

## 18. Feature scope

| v0.1 | Later |
|---|---|
| Manifest, capability set 1, contract, package format | Capability set 2 (tray, global shortcuts, menus) |
| Sources: own manifest, web manifest, `package.json`, `pyproject.toml`, `Procfile` | More sources (`deno.json`, `Cargo.toml` for Rust backends) |
| Static and dynamic checks, four reporters, `explain` | Auto-fix (`check --fix`) for mechanical rules (relative URLs, icon conversion) |
| Python host with probe mode and `dev` | `dev` with file watching and restart |
| Runtimes: Python, Node, binary | Deno, Go, Bun, Java |
| Creators: web, desktop (strategy 1) | Desktop strategy 2 (prebuilt runner, no Rust needed), mobile with wasm backends end to end |
| `init` with detectors and questions | Detector plugins from the community |
| CLI, MCP adapter, porting skill | A creator-author skill |
| Update feed declared and wired by the desktop creator when present | Delta updates, update-feed generation helpers |

---

## 19. Spikes and open questions

Short experiments to run before the phase that depends on them. Each ends in an ADR.

| ID | Question | Before | Approach |
|---|---|---|---|
| S1 | Can locked Python wheels be installed for another target platform into a python-build-standalone runtime (e.g. build a macOS bundle on Linux), using uv's target-platform options? | P5 | Try with a pure-Python and a native-extension dependency; fall back to building per OS in CI if native wheels are not available |
| S2 | Does a Tauri app start a multi-file backend from `bundle.resources` reliably on all three OSes, and does Tauri's bundler sign every nested binary inside resources on macOS? | P6 | Minimal runner + python-build-standalone; inspect with `codesign --verify --deep --strict` |
| S3 | Job Object handling from Python via `ctypes`: kill-on-close and active-process count | P4 | A 100-line prototype on the Windows CI runner |
| S4 | Is the loopback-only measurement (connecting via non-loopback addresses) reliable on CI runners and with VPN interfaces? | P4 | Run the case on all runners; decide whether AA203 is an error or a warning |
| S5 | The `backend.wasm` contract: how does a frontend reach a wasm backend with the *same* code it uses for a process backend? Candidate: a service worker that routes relative API URLs into the wasm runtime | P10 | Prototype with Pyodide and reach's crawler; this decides whether reach can reach mobile without code changes |
| S6 | Icon handling without Pillow in the core: is a stdlib PNG reader enough for AA501/AA502 on real-world icons (palette, 16-bit, interlaced)? | P3 | Test on a corpus of icons; restrict accepted PNG variants if needed and say so in the rule |

Open naming decisions, each a one-line change because the names are constants: the format folder (`app-anything/`), the manifest file name (`manifest.json`), the package extension (`.aapkg`).
