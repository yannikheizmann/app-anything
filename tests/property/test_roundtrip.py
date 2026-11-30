from hypothesis import given
from hypothesis import strategies as st

from app_anything.spec.manifest import Manifest
from app_anything.spec.reflect.decode import decode
from app_anything.spec.reflect.encode import encode

segments = st.from_regex(r"[a-z0-9]{1,8}", fullmatch=True)


def _identifier(first: str, second: str) -> str:
    return f"{first}.{second}.app"


def _triple(major: int, minor: int, patch: int) -> str:
    return f"{major}.{minor}.{patch}"


ids = st.builds(_identifier, segments, segments)
versions = st.builds(_triple, st.integers(0, 99), st.integers(0, 99), st.integers(0, 99))
dists = st.sampled_from([".", "dist", "public", "static", "www"])


@given(identifier=ids, version=versions, dist=dists)
def test_manifest_round_trips_through_json(identifier: str, version: str, dist: str) -> None:
    document = {
        "format": "0.1",
        "id": identifier,
        "name": "App",
        "version": version,
        "frontend": {"dist": dist},
    }
    manifest = decode(Manifest, document)
    assert decode(Manifest, encode(manifest)) == manifest


@given(value=st.integers(min_value=0, max_value=2**31))
def test_integers_survive_the_json_value_union(value: int) -> None:
    document = {
        "format": "0.1",
        "id": "com.acme.app",
        "name": "App",
        "version": "1.0.0",
        "frontend": {"dist": "."},
        "window": {"width": value},
    }
    manifest = decode(Manifest, document)
    assert manifest.window.width == value
