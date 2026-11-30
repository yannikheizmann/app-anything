from dataclasses import dataclass
from enum import Enum

from app_anything.kernel.errors import HostError


class SessionState(Enum):
    PREPARED = "prepared"
    STARTING = "starting"
    READY = "ready"
    RESTARTING = "restarting"
    STOPPING = "stopping"
    STOPPED = "stopped"
    KILLED = "killed"
    FAILED = "failed"


class Trigger(Enum):
    SPAWN = "spawn"
    HEALTH_OK = "health_ok"
    START_TIMEOUT = "start_timeout"
    EXITED_EARLY = "exited_early"
    STOP = "stop"
    GRACE_ELAPSED = "grace_elapsed"
    RESTART = "restart"
    ATTEMPTS_EXHAUSTED = "attempts_exhausted"


TRANSITIONS: dict[tuple[SessionState, Trigger], SessionState] = {
    (SessionState.PREPARED, Trigger.SPAWN): SessionState.STARTING,
    (SessionState.STARTING, Trigger.HEALTH_OK): SessionState.READY,
    (SessionState.STARTING, Trigger.START_TIMEOUT): SessionState.FAILED,
    (SessionState.STARTING, Trigger.EXITED_EARLY): SessionState.FAILED,
    (SessionState.READY, Trigger.EXITED_EARLY): SessionState.RESTARTING,
    (SessionState.READY, Trigger.STOP): SessionState.STOPPING,
    (SessionState.RESTARTING, Trigger.RESTART): SessionState.STARTING,
    (SessionState.RESTARTING, Trigger.ATTEMPTS_EXHAUSTED): SessionState.FAILED,
    (SessionState.STOPPING, Trigger.HEALTH_OK): SessionState.STOPPING,
    (SessionState.STOPPING, Trigger.GRACE_ELAPSED): SessionState.KILLED,
}
_TERMINAL = (SessionState.STOPPED, SessionState.KILLED, SessionState.FAILED)


@dataclass(frozen=True, slots=True)
class Transition:
    state: SessionState
    trigger: Trigger
    expected: SessionState


def transition(state: SessionState, trigger: Trigger) -> SessionState:
    if state in _TERMINAL:
        raise HostError(f"session is {state.value} and cannot transition")
    key = (state, trigger)
    if key not in TRANSITIONS:
        raise HostError(f"illegal transition {state.value} + {trigger.value}")
    return TRANSITIONS[key]


def all_transitions() -> tuple[Transition, ...]:
    return tuple(
        Transition(state, trigger, expected)
        for (state, trigger), expected in sorted(
            TRANSITIONS.items(), key=lambda item: (item[0][0].value, item[0][1].value)
        )
    )


__all__ = ["TRANSITIONS", "SessionState", "Transition", "Trigger", "all_transitions", "transition"]
