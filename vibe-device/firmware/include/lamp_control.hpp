#pragma once

#include <algorithm>
#include <cstdint>

namespace voice_lamp {

struct Config {
  std::uint16_t trigger_delta_mv;
  std::uint32_t refractory_ms;
};

struct State {
  bool lamp_on{false};
  bool armed{true};
  bool has_triggered{false};
  std::uint32_t last_trigger_ms{0};
};

struct Transition {
  State state;
  bool toggled;
};

inline Transition advance(
    State state,
    const Config config,
    const std::uint32_t now_ms,
    const std::uint16_t envelope_mv,
    const std::uint16_t baseline_mv) {
  const auto trigger_level = static_cast<std::uint32_t>(baseline_mv) + config.trigger_delta_mv;
  const auto reset_level = static_cast<std::uint32_t>(baseline_mv) + config.trigger_delta_mv / 2;
  const bool refractory_elapsed =
      !state.has_triggered || now_ms - state.last_trigger_ms >= config.refractory_ms;

  if (envelope_mv <= reset_level) {
    state.armed = true;
  }

  const bool toggled = state.armed && refractory_elapsed && envelope_mv >= trigger_level;
  if (toggled) {
    state.lamp_on = !state.lamp_on;
    state.armed = false;
    state.has_triggered = true;
    state.last_trigger_ms = now_ms;
  }

  return {state, toggled};
}

}  // namespace voice_lamp