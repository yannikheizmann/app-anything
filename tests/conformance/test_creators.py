import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from app_anything.adapters.cli.main import main
from app_anything.creators.base import CreateRequest, Creator, Smokeable, real_toolchain
from app_anything.kernel.events import CollectingSink
from app_anything.runtimes.cache import cache_dir
from app_anything.spec.compat import assess
from app_anything.spec.targets import parse_target
from app_anything.spec.values import CapabilityId

REPO = Path(__file__).parent.parent.parent
SAMPLES = REPO / "conformance" / "creators"

pytestmark = pytest.mark.dynamic


@pytest.mark.parametrize("sample", sorted(path.name for path in SAMPLES.iterdir() if path.is_dir()), ids=str)
def test_creator_passes_the_conformance_sample(
    sample: str, aa_creator: Creator, aa_target: str, tmp_path: Path
) -> None:
    root = tmp_path / sample
    shutil.copytree(SAMPLES / sample, root)
    manifest = _manifest_of(root)
    requires = tuple(CapabilityId(entry) for entry in manifest["requires"])
    info = aa_creator.describe()
    targets = ((aa_target,) if aa_target in info.targets else ()) if aa_target else info.targets
    compatible = [target for target in targets if assess(requires, info.offers).ok]
    if not compatible:
        pytest.skip(f"{info.id} does not offer {manifest['requires']}")
    assert main(["pack", str(root)]) == 0, f"{sample} must pack before create"
    package = _package_of(root)
    toolchain = real_toolchain(cache_dir())
    for target in compatible:
        request = CreateRequest(
            package_path=package,
            target=parse_target(target),
            out_dir=tmp_path / "artifacts",
        )
        result = aa_creator.create(request, toolchain, CollectingSink())
        assert result.artifacts, f"{info.id} produced no artifacts for {sample}/{target}"
        for artifact in result.artifacts:
            assert artifact.path.is_dir() or artifact.path.is_file(), f"missing artifact {artifact.path}"
        if isinstance(aa_creator, Smokeable):
            outcome = aa_creator.smoke(result.artifacts[0].path)
            assert outcome.ok, f"smoke failed for {sample}/{target}: {outcome.detail}"


def test_samples_cover_distinct_capability_profiles() -> None:
    profiles = {
        name: tuple(_manifest_of(SAMPLES / name)["requires"])
        for name in sorted(path.name for path in SAMPLES.iterdir() if path.is_dir())
    }
    assert len(profiles) == 5
    assert len(set(profiles.values())) == 5, "each sample must cover one distinct capability profile"
    assert any("backend.process" in profile for profile in profiles.values())
    assert any("backend.wasm" in profile for profile in profiles.values())
    assert any("fs.user-folder" in profile for profile in profiles.values())
    assert any("os.file-associations" in profile for profile in profiles.values())


def _manifest_of(root: Path) -> dict[str, Any]:
    return json.loads((root / "app-anything" / "manifest.json").read_text(encoding="utf-8"))


def _package_of(root: Path) -> Path:
    packages = list((root / "dist").glob("*.aapkg"))
    assert len(packages) == 1, "pack must produce exactly one package"
    return packages[0]
