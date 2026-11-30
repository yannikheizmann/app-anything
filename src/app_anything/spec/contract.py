from dataclasses import dataclass

from app_anything.kernel.jsonvalue import JsonObject
from app_anything.spec.values import CapabilityId, EnvName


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
ENV_CONFIG_PREFIX = "APP_CONFIG_"

TOKEN_PARAM = "app_token"
TOKEN_COOKIE = "app_token"

CONTRACT_RULES: tuple[ContractRule, ...] = (
    ContractRule("B1", CapabilityId("backend.process"), "Bind 127.0.0.1 on PORT, no other address."),
    ContractRule("B2", CapabilityId("backend.process"), "Answer backend.health with 2xx once ready."),
    ContractRule("B3", CapabilityId("backend.process"), "Never open a browser."),
    ContractRule(
        "B4",
        CapabilityId("backend.process"),
        "Write own state only under APP_DATA_DIR; user files only inside granted config folders.",
    ),
    ContractRule(
        "B5",
        CapabilityId("backend.process"),
        "Exit within stop_timeout after stdin closes or SIGTERM.",
    ),
    ContractRule(
        "B6",
        CapabilityId("backend.process"),
        "Log to stdout and stderr; never block on full pipes.",
    ),
    ContractRule(
        "B7",
        CapabilityId("backend.process"),
        "Reject non-asset requests without the token (required for release checks).",
    ),
    ContractRule("F1", CapabilityId("ui.static"), "index.html at the root of frontend.dist."),
    ContractRule("F2", CapabilityId("ui.static"), "Relative URLs for assets and API calls."),
    ContractRule("F3", CapabilityId("ui.static"), "Nothing essential loaded from the network."),
    ContractRule("F4", CapabilityId("ui.static"), "No hard-coded host or port."),
    ContractRule("F5", CapabilityId("ui.static"), "Strict-CSP compatible: no inline handlers, no eval."),
)


def contract_data() -> JsonObject:
    return {
        "env": {
            "port": str(ENV_PORT),
            "host": str(ENV_HOST),
            "data_dir": str(ENV_DATA_DIR),
            "token": str(ENV_TOKEN),
            "parent_pid": str(ENV_PARENT_PID),
            "config_prefix": ENV_CONFIG_PREFIX,
        },
        "token_param": TOKEN_PARAM,
        "token_cookie": TOKEN_COOKIE,
        "rules": [
            {"id": rule.id, "applies_to": str(rule.applies_to), "statement": rule.statement} for rule in CONTRACT_RULES
        ],
    }


__all__ = [
    "CONTRACT_RULES",
    "ENV_CONFIG_PREFIX",
    "ENV_DATA_DIR",
    "ENV_HOST",
    "ENV_PARENT_PID",
    "ENV_PORT",
    "TOKEN_COOKIE",
    "TOKEN_PARAM",
    "ContractRule",
    "contract_data",
]
