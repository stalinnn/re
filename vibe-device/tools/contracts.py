"""Shared contract generation: one implementation for every device.

Replaces generate.py and generate_temp_display.py, which were 70.8% identical.
The differences were device data, not structure:

  spec validation   both check GPIO uniqueness, strapping pins, hole bounds and
                    wall thickness; the lamp adds microphone output level and LED
                    current limit, declared as spec_validators on the descriptor
  firmware contract role key names, already held as Role on the descriptor
  PCB contract      which peripheral sections to carry, declared as
                    pcb_contract_fields
  C++ header        the lamp used a generic renderer, the display hardcoded field
                    order; the generic one covers both

The C++ renderer emits every integer in the firmware contract, so a new device
gets its constants without editing this module.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, Mapping

import yaml

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.devices import DeviceDescriptor

ROOT = Path(__file__).resolve().parents[1]
STRAPPING_GPIO = {2, 8, 9}


def load_spec(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def check_microphone_output_level(spec: Mapping[str, Any]) -> list[str]:
    """The ADC cannot see more than its own supply rail."""
    microphone = spec["microphone"]
    peak_v = microphone["output_bias_v"] + microphone["output_peak_to_peak_max_v"] / 2
    if peak_v > microphone["supply_v"]:
        return ["microphone maximum output exceeds the controller ADC supply"]
    return []


def check_lamp_current_limit(spec: Mapping[str, Any]) -> list[str]:
    if spec["lamp_output"]["maximum_current_ma"] > 300:
        return ["revision A is limited to a 300 mA low-voltage LED load"]
    return []


# Device-specific spec checks, selected by name from the descriptor.
SPEC_VALIDATORS: dict[str, Callable[[Mapping[str, Any]], list[str]]] = {
    "microphone_output_level": check_microphone_output_level,
    "lamp_current_limit": check_lamp_current_limit,
}


def validate_spec(spec: Mapping[str, Any], device: DeviceDescriptor) -> list[str]:
    errors: list[str] = []
    pins = spec["controller"]["pins"]
    used_gpio = [pin["gpio"] for pin in pins.values()]
    if len(used_gpio) != len(set(used_gpio)):
        errors.append("controller GPIO assignments must be unique")

    collisions = STRAPPING_GPIO.intersection(used_gpio)
    if collisions:
        errors.append(
            f"first revision cannot use ESP32-C3 strapping GPIO: {sorted(collisions)}"
        )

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

    for check in device.spec_validators:
        errors.extend(SPEC_VALIDATORS[check](spec))

    return errors


def firmware_contract(spec: Mapping[str, Any], device: DeviceDescriptor) -> dict[str, Any]:
    pins = spec["controller"]["pins"]
    contract = {}
    for role in device.roles:
        contract[role.firmware_gpio_key] = pins[role.key]["gpio"]
        contract[role.firmware_net_key] = pins[role.key]["net"]
    contract.update(spec["firmware"])
    return contract


def pcb_contract(spec: Mapping[str, Any], device: DeviceDescriptor) -> dict[str, Any]:
    pins = spec["controller"]["pins"]
    contract = {
        "revision": spec["project"]["revision"],
        "board_size_mm": spec["pcb"]["size_mm"],
        "mounting_holes": spec["pcb"]["mounting_holes"],
        "nets": {role.key: pins[role.key]["net"] for role in device.roles},
        "controller": spec["controller"],
    }
    for field in device.pcb_contract_fields:
        contract[field] = spec[field]
    return contract


def render_cpp_contract(contract: Mapping[str, Any]) -> str:
    lines = ["#pragma once", "", "#include <cstdint>", "", "namespace device_contract {"]

    for key, value in sorted(contract.items()):
        if key.endswith("_gpio"):
            lines.append(f"inline constexpr std::uint8_t {key} = {value};")
        elif key.endswith("_net"):
            pass  # nets are for circuit validation, not firmware
        elif isinstance(value, int):
            if value < 256:
                type_name = "uint8_t"
            elif value < 65536:
                type_name = "uint16_t"
            else:
                type_name = "uint32_t"
            lines.append(f"inline constexpr std::{type_name} {key} = {value};")

    # lamp_brightness is special: an 8-bit PWM duty cycle derived from percentage
    if "lamp_brightness_percent" in contract:
        brightness = round(255 * contract["lamp_brightness_percent"] / 100)
        lines.append(f"inline constexpr std::uint8_t lamp_pwm_on = {brightness};")

    lines.append("}  // namespace device_contract")
    return "\n".join(lines) + "\n"


def write_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def generate_contracts(device: DeviceDescriptor) -> None:
    spec = load_spec(device.spec_path)
    errors = validate_spec(spec, device)
    if errors:
        raise ValueError("invalid device specification:\n- " + "\n- ".join(errors))

    firmware = firmware_contract(spec, device)
    pcb = pcb_contract(spec, device)

    write_json(device.firmware_contract_path, firmware)
    write_json(device.pcb_contract_path, pcb)

    device.firmware_header_path.parent.mkdir(parents=True, exist_ok=True)
    device.firmware_header_path.write_text(
        render_cpp_contract(firmware), encoding="utf-8"
    )


if __name__ == "__main__":
    from tools.devices import DEVICES

    name = sys.argv[1] if len(sys.argv) > 1 else "voice_lamp"
    generate_contracts(DEVICES[name])
    print(f"[ok] {name} contracts generated")

