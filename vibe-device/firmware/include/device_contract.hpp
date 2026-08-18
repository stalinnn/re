#pragma once

#include <cstdint>

namespace device_contract {
inline constexpr std::uint16_t calibration_ms = 2000;
inline constexpr std::uint8_t lamp_brightness_percent = 70;
inline constexpr std::uint8_t lamp_pwm_gpio = 21;
inline constexpr std::uint8_t microphone_adc_gpio = 3;
inline constexpr std::uint16_t refractory_ms = 800;
inline constexpr std::uint16_t sample_rate_hz = 4000;
inline constexpr std::uint32_t serial_baud = 115200;
inline constexpr std::uint8_t trigger_above_baseline_mv = 180;
inline constexpr std::uint8_t window_ms = 32;
inline constexpr std::uint8_t lamp_pwm_on = 178;
}  // namespace device_contract
