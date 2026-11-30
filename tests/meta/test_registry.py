from app_anything.builtin import build_catalog, builtin_contributions
from app_anything.checks import facts, reporters, rules
from app_anything.kernel.marks import collect
from app_anything.project import detect, sources
from app_anything.runtimes import binary, node, python
from app_anything.spec import migrations
from conftest import FIXTURES


def test_every_marked_symbol_is_registered() -> None:
    catalog = build_catalog(plugins=False)
    registered = {contribution.key for contribution in catalog.all_contributions()}
    for contribution in builtin_contributions():
        assert contribution.key in registered


def test_builtin_modules_register_everything_they_define() -> None:
    modules = (
        sources.app_anything,
        sources.package_json,
        sources.procfile,
        sources.pyproject,
        sources.web_manifest,
        detect.backend,
        detect.frontend,
        detect.identity,
        facts.base,
        facts.icon,
        facts.probe,
        facts.references,
        facts.target,
        rules.manifest,
        rules.frontend,
        rules.backend,
        rules.files,
        rules.security,
        rules.assets,
        rules.targets,
        reporters.text,
        python,
        node,
        binary,
        migrations,
    )
    catalog = build_catalog(plugins=False)
    registered = {contribution.key for contribution in catalog.all_contributions()}
    for module in modules:
        for contribution in collect(module):
            assert contribution.key in registered


def test_fixture_dirs_pair_with_catalog_rules() -> None:
    catalog = build_catalog(plugins=False)
    rule_ids = {str(contribution.key) for contribution in catalog.rules.values()}
    fixture_ids = {path.name for path in FIXTURES.iterdir() if path.is_dir()}
    assert fixture_ids == rule_ids
    for rule in sorted(rule_ids):
        for outcome in ("pass", "fail"):
            root = FIXTURES / rule / outcome
            assert root.is_dir(), f"missing fixture {rule}/{outcome}"
            assert (root / "app-anything" / "manifest.json").is_file(), f"missing manifest in {rule}/{outcome}"


def test_every_contribution_key_is_unique_within_its_kind() -> None:
    catalog = build_catalog(plugins=False)
    for registry in (
        catalog.rules,
        catalog.facts,
        catalog.detectors,
        catalog.sources,
        catalog.runtimes,
        catalog.creators,
        catalog.reporters,
        catalog.migrations,
    ):
        keys = [str(key) for key in registry] if hasattr(registry, "keys") else []
        assert len(keys) == len(set(keys)), f"duplicate keys in {registry.kind}"
