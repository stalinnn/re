#pragma once

#include <cstdint>

namespace device_contract {
inline constexpr std::uint16_t display_update_interval_ms = 1000;
inline constexpr std::uint8_t humidity_decimal_places = 0;
inline constexpr std::uint8_t i2c_scl_gpio = 7;
inline constexpr std::uint8_t i2c_sda_gpio = 6;
inline constexpr std::uint16_t sensor_sample_interval_ms = 2000;
inline constexpr std::uint32_t serial_baud = 115200;
inline constexpr std::uint8_t temperature_decimal_places = 1;
}  // namespace device_contract
