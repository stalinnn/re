from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.pcb_geometry import extract_geometry

SPEC_PATH = ROOT / "spec" / "voice_lamp.yaml"
FIRMWARE_CONTRACT_PATH = ROOT / "generated" / "contracts" / "firmware.json"
FIRMWARE_HEADER_PATH = ROOT / "firmware" / "include" / "device_contract.hpp"
CIRCUIT_PATH = ROOT / "hardware" / "generated" / "circuit.json"
BOARD_PATH = ROOT / "hardware" / "kicad" / "voice_lamp.kicad_pcb"
ENCLOSURE_CONTRACT_PATH = ROOT / "generated" / "contracts" / "enclosure.json"
MECHANICAL_REPORT_PATH = ROOT / "mechanical" / "generated" / "mechanical_validation.json"

PIN_CONSTANTS = {
    "microphone_adc_gpio": "microphone_adc_gpio",
    "lamp_pwm_gpio": "lamp_pwm_gpio",
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def parse_firmware_constants(path: Path = FIRMWARE_HEADER_PATH) -> dict[str, int]:
    source = path.read_text(encoding="utf-8")
    constants: dict[str, int] = {}
    for contract_key, constant_name in PIN_CONSTANTS.items():
        match = re.search(rf"\b{re.escape(constant_name)}\s*=\s*(\d+)\s*;", source)
        if match is None:
            raise ValueError(f"firmware header is missing {constant_name}")
        constants[contract_key] = int(match.group(1))
    return constants


def pin_is_on_net(circuit: Mapping[str, Any], net: str, ref: str, pin_name: str) -> bool:
    return any(
        endpoint.get("ref") == ref and endpoint.get("name") == pin_name
        for endpoint in circuit.get("nets", {}).get(net, [])
    )


def validate_cross_domain(
    spec: Mapping[str, Any],
    firmware: Mapping[str, Any],
    firmware_constants: Mapping[str, int],
    circuit: Mapping[str, Any],
    pcb_geometry: Mapping[str, Any],
    enclosure: Mapping[str, Any],
    mechanical_report: Mapping[str, Any],
) -> list[str]:
    errors: list[str] = []
    pins = spec["controller"]["pins"]

    for role, firmware_key in (
        ("microphone_adc", "microphone_adc_gpio"),
        ("lamp_pwm", "lamp_pwm_gpio"),
    ):
        expected_gpio = pins[role]["gpio"]
        if firmware.get(firmware_key) != expected_gpio:
            errors.append(f"firmware {firmware_key} does not match specification")
        if firmware_constants.get(firmware_key) != expected_gpio:
            errors.append(f"compiled firmware constant {firmware_key} does not match specification")

    for role, firmware_net_key in (
        ("microphone_adc", "microphone_net"),
        ("lamp_pwm", "lamp_net"),
    ):
        expected_net = pins[role]["net"]
        expected_pin = pins[role]["xiao_pin"]
        if firmware.get(firmware_net_key) != expected_net:
            errors.append(f"firmware {firmware_net_key} does not match specification")
        if not pin_is_on_net(circuit, expected_net, "U1", expected_pin):
            errors.append(f"PCB net {expected_net} is not connected to U1 {expected_pin}")

    expected_board = [float(value) for value in spec["pcb"]["size_mm"]]
    actual_board = [float(value) for value in pcb_geometry.get("board", {}).get("size_mm", [])]
    if actual_board != expected_board:
        errors.append("PCB dimensions do not match specification")

    expected_holes = sorted(
        [float(center[0]), float(center[1])]
        for center in spec["pcb"]["mounting_holes"]["centers_mm"]
    )
    actual_holes = sorted(
        [float(hole["center_mm"][0]), float(hole["center_mm"][1])]
        for hole in pcb_geometry.get("mounting_holes", [])
    )
    if actual_holes != expected_holes:
        errors.append("PCB mounting holes do not match specification")

    if enclosure.get("source_pcb") != pcb_geometry.get("source"):
        errors.append("enclosure contract does not identify the extracted PCB")
    for key in ("board", "mounting_holes", "placements", "interfaces"):
        enclosure_key = "pcb" if key == "board" else key
        if enclosure.get(enclosure_key) != pcb_geometry.get(key):
            errors.append(f"enclosure {enclosure_key} does not match extracted PCB {key}")

    if mechanical_report.get("status") != "pass":
        errors.append("mechanical validation report is not passing")
    if mechanical_report.get("source_pcb") != pcb_geometry.get("source"):
        errors.append("mechanical report does not identify the extracted PCB")
    if mechanical_report.get("interfaces") != pcb_geometry.get("interfaces"):
        errors.append("mechanical report interfaces do not match extracted PCB")

    return errors


def validate_files() -> dict[str, Any]:
    spec = load_yaml(SPEC_PATH)
    firmware = load_json(FIRMWARE_CONTRACT_PATH)
    firmware_constants = parse_firmware_constants()
    circuit = load_json(CIRCUIT_PATH)
    pcb_geometry = extract_geometry(BOARD_PATH, SPEC_PATH)
    enclosure = load_json(ENCLOSURE_CONTRACT_PATH)
    mechanical_report = load_json(MECHANICAL_REPORT_PATH)
    errors = validate_cross_domain(
        spec,
        firmware,
        firmware_constants,
        circuit,
        pcb_geometry,
        enclosure,
        mechanical_report,
    )
    if errors:
        raise ValueError("cross-domain validation failed:\n- " + "\n- ".join(errors))
    return {
        "status": "pass",
        "firmware_gpio": {
            "microphone_adc": firmware["microphone_adc_gpio"],
            "lamp_pwm": firmware["lamp_pwm_gpio"],
        },
        "pcb": pcb_geometry["source"],
        "mechanical_report": str(MECHANICAL_REPORT_PATH.relative_to(ROOT)).replace("\\", "/"),
    }


if __name__ == "__main__":
    print(json.dumps(validate_files(), ensure_ascii=False))