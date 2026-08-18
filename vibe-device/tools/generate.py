from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = ROOT / "spec" / "voice_lamp.yaml"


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

    microphone = spec["microphone"]
    microphone_peak_v = microphone["output_bias_v"] + microphone["output_peak_to_peak_max_v"] / 2
    if microphone_peak_v > microphone["supply_v"]:
        errors.append("microphone maximum output exceeds the controller ADC supply")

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

    if spec["lamp_output"]["maximum_current_ma"] > 300:
        errors.append("revision A is limited to a 300 mA low-voltage LED load")

    return errors


def firmware_contract(spec: Mapping[str, Any]) -> dict[str, Any]:
    pins = spec["controller"]["pins"]
    firmware = spec["firmware"]
    return {
        "microphone_adc_gpio": pins["microphone_adc"]["gpio"],
        "microphone_net": pins["microphone_adc"]["net"],
        "lamp_pwm_gpio": pins["lamp_pwm"]["gpio"],
        "lamp_net": pins["lamp_pwm"]["net"],
        **firmware,
    }


def pcb_contract(spec: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "revision": spec["project"]["revision"],
        "board_size_mm": spec["pcb"]["size_mm"],
        "mounting_holes": spec["pcb"]["mounting_holes"],
        "nets": {
            "microphone": spec["controller"]["pins"]["microphone_adc"]["net"],
            "lamp_gate": spec["controller"]["pins"]["lamp_pwm"]["net"],
        },
        "controller": spec["controller"],
        "microphone": spec["microphone"],
        "lamp_output": spec["lamp_output"],
    }


def render_cpp_contract(contract: Mapping[str, Any]) -> str:
    """Render C++ header from firmware contract. Works for any device with required keys."""
    lines = ["#pragma once", "", "#include <cstdint>", "", "namespace device_contract {"]
    
    # Render all GPIO/net pairs
    for key, value in sorted(contract.items()):
        if key.endswith("_gpio"):
            lines.append(f"inline constexpr std::uint8_t {key} = {value};")
        elif key.endswith("_net"):
            pass  # nets are for circuit validation, not firmware
        elif isinstance(value, int):
            if value < 256:
                lines.append(f"inline constexpr std::uint{'8' if value < 256 else '16' if value < 65536 else '32'}_t {key} = {value};")
            elif value < 65536:
                lines.append(f"inline constexpr std::uint16_t {key} = {value};")
            else:
                lines.append(f"inline constexpr std::uint32_t {key} = {value};")
    
    # Special handling for brightness (only if present)
    if "lamp_brightness_percent" in contract:
        brightness = round(255 * contract["lamp_brightness_percent"] / 100)
        lines.append(f"inline constexpr std::uint8_t lamp_pwm_on = {brightness};")
    
    lines.append("}  // namespace device_contract")
    return "\n".join(lines) + "\n"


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

    write_json(ROOT / "generated" / "contracts" / "firmware.json", firmware)
    write_json(ROOT / "generated" / "contracts" / "pcb.json", pcb)

    header = ROOT / "firmware" / "include" / "device_contract.hpp"
    header.parent.mkdir(parents=True, exist_ok=True)
    header.write_text(render_cpp_contract(firmware), encoding="utf-8")


if __name__ == "__main__":
    generate()