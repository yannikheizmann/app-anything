from app_anything.kernel.catalog import Catalog
from app_anything.spec.manifest import Manifest
from app_anything.spec.reflect.encode import canonical_json
from app_anything.spec.reflect.schema import schema

PATH = "spec/generated/manifest.schema.json"


def render(catalog: Catalog) -> str:
    return canonical_json(schema(Manifest))
