from app_anything.kernel.catalog import Catalog
from app_anything.spec.contract import contract_data
from app_anything.spec.reflect.encode import canonical_json

PATH = "spec/generated/contract.json"


def render(catalog: Catalog) -> str:
    return canonical_json(contract_data())
