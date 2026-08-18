from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Config:
    trigger_delta_mv: int
    refractory_ms: int


@dataclass(frozen=True)
class State:
    lamp_on: bool = False
    armed: bool = True
    last_trigger_ms: int | None = None


def advance(state: State, config: Config, now_ms: int, envelope_mv: int, baseline_mv: int) -> tuple[State, bool]:
    trigger_level = baseline_mv + config.trigger_delta_mv
    reset_level = baseline_mv + config.trigger_delta_mv // 2
    armed = True if envelope_mv <= reset_level else state.armed
    refractory_elapsed = state.last_trigger_ms is None or now_ms - state.last_trigger_ms >= config.refractory_ms
    toggled = armed and refractory_elapsed and envelope_mv >= trigger_level
    if not toggled:
        return replace(state, armed=armed), False
    return State(not state.lamp_on, False, now_ms), True