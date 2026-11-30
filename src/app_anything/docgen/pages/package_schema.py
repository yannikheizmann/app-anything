from app_anything.kernel.catalog import Catalog
from app_anything.spec.package import PackageManifest
from app_anything.spec.reflect.encode import canonical_json
from app_anything.spec.reflect.schema import schema

PATH = "spec/generated/package.schema.json"


def render(catalog: Catalog) -> str:
    return canonical_json(schema(PackageManifest))
