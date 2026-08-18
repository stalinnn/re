#include <Arduino.h>

#include <algorithm>
#include <cstdint>

#include "device_contract.hpp"
#include "lamp_control.hpp"

namespace {

using device_contract::calibration_ms;
using device_contract::lamp_pwm_gpio;
using device_contract::lamp_pwm_on;
using device_contract::microphone_adc_gpio;
using device_contract::refractory_ms;
using device_contract::sample_rate_hz;
using device_contract::serial_baud;
using device_contract::trigger_above_baseline_mv;
using device_contract::window_ms;

std::uint16_t measure_envelope_mv() {
  const auto samples = std::max<std::uint32_t>(1, sample_rate_hz * window_ms / 1000);
  const auto sample_period_us = 1000000UL / sample_rate_hz;
  std::uint16_t minimum = UINT16_MAX;
  std::uint16_t maximum = 0;

  for (std::uint32_t sample = 0; sample < samples; ++sample) {
    const auto millivolts = static_cast<std::uint16_t>(analogReadMilliVolts(microphone_adc_gpio));
    minimum = std::min(minimum, millivolts);
    maximum = std::max(maximum, millivolts);
    delayMicroseconds(sample_period_us);
  }

  return maximum - minimum;
}

std::uint16_t calibrate_baseline() {
  const auto windows = std::max<std::uint32_t>(1, calibration_ms / window_ms);
  std::uint32_t total = 0;
  for (std::uint32_t window = 0; window < windows; ++window) {
    total += measure_envelope_mv();
  }
  return static_cast<std::uint16_t>(total / windows);
}

void write_lamp(const bool lamp_on) {
  analogWrite(lamp_pwm_gpio, lamp_on ? lamp_pwm_on : 0);
}

void report(
    const std::uint16_t envelope_mv,
    const std::uint16_t baseline_mv,
    const voice_lamp::Transition transition) {
  Serial.printf(
      "{\"envelope_mv\":%u,\"baseline_mv\":%u,\"lamp_on\":%s,\"toggled\":%s}\n",
      envelope_mv,
      baseline_mv,
      transition.state.lamp_on ? "true" : "false",
      transition.toggled ? "true" : "false");
}

voice_lamp::State state;
std::uint16_t baseline_mv = 0;

}  // namespace

void setup() {
  Serial.begin(serial_baud);
  pinMode(microphone_adc_gpio, INPUT);
  pinMode(lamp_pwm_gpio, OUTPUT);
  write_lamp(false);
  baseline_mv = calibrate_baseline();
  Serial.printf("{\"event\":\"calibrated\",\"baseline_mv\":%u}\n", baseline_mv);
}

void loop() {
  const auto envelope_mv = measure_envelope_mv();
  const auto transition = voice_lamp::advance(
      state,
      {trigger_above_baseline_mv, refractory_ms},
      millis(),
      envelope_mv,
      baseline_mv);
  state = transition.state;
  write_lamp(state.lamp_on);
  report(envelope_mv, baseline_mv, transition);
}