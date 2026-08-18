from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = ROOT / "spec" / "temp_display.yaml"


def load_spec(path: Path = SPEC_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def validate_spec(spec: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    pins = spec["controller"]["pins"]
    used_gpio = [pin["gpio"] for pin in pins.values()]
    if len(used_gpio) != len(set(used_gpio)):
        errors.append("controller GPIO assignments must be unique")

    strapping_gpio = {2, 8, 9}
    collisions = strapping_gpio.intersection(used_gpio)
    if collisions:
        errors.append(f"first revision cannot use ESP32-C3 strapping GPIO: {sorted(collisions)}")

    pcb = spec["pcb"]
    board_width, board_height, _ = pcb["size_mm"]
    hole_radius = pcb["mounting_holes"]["diameter_mm"] / 2
    for x, y in pcb["mounting_holes"]["centers_mm"]:
        if not (hole_radius <= x <= board_width - hole_radius):
            errors.append(f"mounting hole x={x} is outside the PCB")
        if not (hole_radius <= y <= board_height - hole_radius):
            errors.append(f"mounting hole y={y} is outside the PCB")

    if spec["enclosure"]["wall_mm"] < spec["enclosure"]["minimum_printable_wall_mm"]:
        errors.append("enclosure wall is below the printable minimum")

    return errors


def firmware_contract(spec: Mapping[str, Any]) -> dict[str, Any]:
    pins = spec["controller"]["pins"]
    firmware = spec["firmware"]
    return {
        "i2c_sda_gpio": pins["i2c_sda"]["gpio"],
        "i2c_sda_net": pins["i2c_sda"]["net"],
        "i2c_scl_gpio": pins["i2c_scl"]["gpio"],
        "i2c_scl_net": pins["i2c_scl"]["net"],
        **firmware,
    }


def pcb_contract(spec: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "revision": spec["project"]["revision"],
        "board_size_mm": spec["pcb"]["size_mm"],
        "mounting_holes": spec["pcb"]["mounting_holes"],
        "nets": {
            "i2c_sda": spec["controller"]["pins"]["i2c_sda"]["net"],
            "i2c_scl": spec["controller"]["pins"]["i2c_scl"]["net"],
        },
        "controller": spec["controller"],
        "sensor": spec["sensor"],
        "display": spec["display"],
    }


def render_cpp_contract(contract: Mapping[str, Any]) -> str:
    return f"""#pragma once

#include <cstdint>

namespace device_contract {{
inline constexpr std::uint8_t i2c_sda_gpio = {contract['i2c_sda_gpio']};
inline constexpr std::uint8_t i2c_scl_gpio = {contract['i2c_scl_gpio']};
inline constexpr std::uint32_t sensor_sample_interval_ms = {contract['sensor_sample_interval_ms']};
inline constexpr std::uint32_t display_update_interval_ms = {contract['display_update_interval_ms']};
inline constexpr std::uint8_t temperature_decimal_places = {contract['temperature_decimal_places']};
inline constexpr std::uint8_t humidity_decimal_places = {contract['humidity_decimal_places']};
inline constexpr std::uint32_t serial_baud = {contract['serial_baud']};
}}  // namespace device_contract
"""


def write_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def generate(spec_path: Path = SPEC_PATH) -> None:
    spec = load_spec(spec_path)
    errors = validate_spec(spec)
    if errors:
        raise ValueError("invalid device specification:\n- " + "\n- ".join(errors))

    firmware = firmware_contract(spec)
    pcb = pcb_contract(spec)

    write_json(ROOT / "generated" / "contracts" / "temp_display_firmware.json", firmware)
    write_json(ROOT / "generated" / "contracts" / "temp_display_pcb.json", pcb)

    header = ROOT / "firmware" / "include" / "temp_display_contract.hpp"
    header.parent.mkdir(parents=True, exist_ok=True)
    header.write_text(render_cpp_contract(firmware), encoding="utf-8")


if __name__ == "__main__":
    generate()
    print("✓ Temperature display contracts generated")