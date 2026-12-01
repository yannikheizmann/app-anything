from collections.abc import Iterator

from app_anything.checks.engine import CheckContext
from app_anything.checks.rule import Finding, Phase, RuleMeta, Severity, rule
from app_anything.kernel.errors import DecodeError
from app_anything.spec.capabilities import is_vendor, set_for
from app_anything.spec.manifest import Manifest
from app_anything.spec.reflect.decode import decode
from app_anything.spec.reflect.encode import encode
from app_anything.spec.values import CapabilityId, RuleId
from app_anything.spec.versions import SUPPORTED_FORMATS, is_supported


@rule(
    RuleMeta(
        id=RuleId("AA001"),
        title="Manifest round-trips through the schema",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "A manifest value that does not survive an encode/decode round trip will be lost when the package is built."
        ),
        fix="Use plain values the schema describes; check `app-anything explain` for the field reference.",
    )
)
def manifest_round_trips(ctx: CheckContext) -> Iterator[Finding]:
    manifest = ctx.manifest
    try:
        decoded = decode(Manifest, encode(manifest))
    except (DecodeError, TypeError, ValueError) as error:
        yield ctx.fail(None, f"manifest value is not representable in the format: {error}")
        return
    if decoded != manifest:
        yield ctx.fail(None, "encoding and decoding the manifest changes its content")


@rule(
    RuleMeta(
        id=RuleId("AA002"),
        title="Format version is supported",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale="A manifest written for an unknown format version cannot be interpreted safely.",
        fix=f"Set format to {', '.join(SUPPORTED_FORMATS)} or run `app-anything upgrade`.",
    )
)
def format_supported(ctx: CheckContext) -> Iterator[Finding]:
    manifest = ctx.manifest
    if not is_supported(manifest.format):
        yield ctx.fail(None, f"format version {manifest.format} is not supported by this tool")


@rule(
    RuleMeta(
        id=RuleId("AA003"),
        title="Every required capability exists in the declared set",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "Unknown capabilities cannot be assessed by any creator, so the app would fail late with a confusing error."
        ),
        fix="Remove the capability, or declare a vendor capability as x-<vendor>.<name>.",
    )
)
def capabilities_exist(ctx: CheckContext) -> Iterator[Finding]:
    manifest = ctx.manifest
    capability_set = set_for(manifest.capabilities_version)
    for capability in manifest.requires:
        if not capability_set.contains(capability) and not is_vendor(capability):
            yield ctx.fail(
                None,
                f"capability {capability} is not part of capability set {manifest.capabilities_version}",
            )


@rule(
    RuleMeta(
        id=RuleId("AA004"),
        title="Capabilities match declarations",
        severity=Severity.ERROR,
        phase=Phase.STATIC,
        rationale=(
            "The requires list is the input to target assessment; leaving implied capabilities out "
            "would let creators build broken apps."
        ),
        fix=(
            "Add backend.process when a backend is declared, fs.app-data when config values exist, "
            "fs.user-folder for read-write folders."
        ),
    )
)
def capabilities_match(ctx: CheckContext) -> Iterator[Finding]:
    manifest = ctx.manifest
    requires = set(manifest.requires)
    if manifest.backend is not None and CapabilityId("backend.process") not in requires:
        yield ctx.fail(None, "a backend is declared but backend.process is not required")
    if manifest.config and CapabilityId("fs.app-data") not in requires:
        yield ctx.fail(None, "config values exist but fs.app-data is not required")
    for name, field in manifest.config.items():
        writable = field.access.value == "read-write" and field.type.value == "directory"
        if writable and CapabilityId("fs.user-folder") not in requires:
            yield ctx.fail(None, f"config {name} is a read-write folder but fs.user-folder is not required")


@rule(
    RuleMeta(
        id=RuleId("AA010"),
        title="App id is not a placeholder",
        severity=Severity.WARNING,
        phase=Phase.STATIC,
        rationale="Placeholder ids collide between apps and are rejected by operating system registration.",
        fix="Pick a reverse-dns id you control, like com.yourname.notes.",
    )
)
def id_is_real(ctx: CheckContext) -> Iterator[Finding]:
    manifest = ctx.manifest
    segments = str(manifest.id).split(".")
    placeholders = ("example", "changeme", "placeholder", "yourname", "yourdomain")
    if any(segment in placeholders for segment in segments):
        yield ctx.fail(None, f"app id {manifest.id} looks like a placeholder")


__all__ = [
    "capabilities_exist",
    "capabilities_match",
    "format_supported",
    "id_is_real",
    "manifest_round_trips",
]
