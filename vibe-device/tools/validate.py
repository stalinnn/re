"""Shared cross-domain validation: one implementation for every device.

This replaces cross_domain.py and cross_domain_temp_display.py, which were 72.8%
identical. The differences were device data, not structure: file paths, which
controller roles exist, which firmware keys carry them, and which component pads
must sit on which net. All four now live in the DeviceDescriptor.

Anchoring. Every expected value here is read from the specification, and every
observed value is measured from an artifact. The extractor is handed no
specification at all (tools/geometry.py), so an observed value cannot become an
echo of the expected one. That failure mode is oracle anchoring (Canedo,
arXiv:2608.17214); this project shipped an instance of it, and
tests/disk_injection_benchmark.py measures what it costs: re-anchoring the
extractor on the spec loses one defect of five.

Not every check here is anchoring-free, and the ones that are not are marked.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping

import yaml

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.devices import DeviceDescriptor
from tools.geometry import extract_geometry


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def parse_firmware_constants(path: Path, device: DeviceDescriptor) -> dict[str, int]:
    """Read compiled constants out of the generated header, by measurement."""
    source = path.read_text(encoding="utf-8")
    constants: dict[str, int] = {}
    for role in device.roles:
        match = re.search(rf"\b{re.escape(role.firmware_gpio_key)}\s*=\s*(\d+)\s*;", source)
        if match is None:
            raise ValueError(f"firmware header is missing {role.firmware_gpio_key}")
        constants[role.firmware_gpio_key] = int(match.group(1))
    return constants


def pin_is_on_net(circuit: Mapping[str, Any], net: str, ref: str, pin_name: str) -> bool:
    return any(
        endpoint.get("ref") == ref and endpoint.get("name") == pin_name
        for endpoint in circuit.get("nets", {}).get(net, [])
    )


def pad_is_on_net(circuit: Mapping[str, Any], net: str, ref: str, pin: str) -> bool:
    return any(
        endpoint.get("ref") == ref and endpoint.get("pin") == pin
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
    device: DeviceDescriptor,
) -> list[str]:
    errors: list[str] = []
    pins = spec["controller"]["pins"]

    # spec GPIO -> firmware contract -> compiled constant
    for role in device.roles:
        expected_gpio = pins[role.key]["gpio"]
        if firmware.get(role.firmware_gpio_key) != expected_gpio:
            errors.append(f"firmware {role.firmware_gpio_key} does not match specification")
        if firmware_constants.get(role.firmware_gpio_key) != expected_gpio:
            errors.append(
                f"compiled firmware constant {role.firmware_gpio_key} "
                "does not match specification"
            )

    # spec nets -> firmware contract -> controller connectivity
    for role in device.roles:
        expected_net = pins[role.key]["net"]
        expected_pin = pins[role.key]["xiao_pin"]
        if firmware.get(role.firmware_net_key) != expected_net:
            errors.append(f"firmware {role.firmware_net_key} does not match specification")
        if not pin_is_on_net(circuit, expected_net, "U1", expected_pin):
            errors.append(f"PCB net {expected_net} is not connected to U1 {expected_pin}")

    # bus topology: every declared peripheral pad sits on the role's net
    for member in device.bus_members:
        net = pins[member.role_key]["net"]
        if not pad_is_on_net(circuit, net, member.ref, member.pin):
            errors.append(f"{member.label} not connected to {net}")

    # spec geometry -> geometry measured back out of the .kicad_pcb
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

    # ANCHORED CHECKS. Both sides below are derived from the extracted geometry,
    # so they confirm the enclosure and mechanical report were built from the PCB
    # actually on disk. They cannot detect a board that disagrees with the spec —
    # the two checks above own that. See tests/anchoring_probe.py.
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


def validate_files(device: DeviceDescriptor) -> dict[str, Any]:
    for attr in (
        "firmware_contract_path",
        "firmware_header_path",
        "circuit_path",
        "mechanical_report_path",
    ):
        if getattr(device, attr) is None:
            raise ValueError(f"{device.name} descriptor is missing {attr}")

    spec = load_yaml(device.spec_path)
    firmware = load_json(device.firmware_contract_path)
    firmware_constants = parse_firmware_constants(device.firmware_header_path, device)
    circuit = load_json(device.circuit_path)
    pcb_geometry = extract_geometry(device.board_path, device)
    enclosure = load_json(device.enclosure_contract_path)
    mechanical_report = load_json(device.mechanical_report_path)

    errors = validate_cross_domain(
        spec,
        firmware,
        firmware_constants,
        circuit,
        pcb_geometry,
        enclosure,
        mechanical_report,
        device,
    )
    if errors:
        raise ValueError("cross-domain validation failed:\n- " + "\n- ".join(errors))

    return {
        "status": "pass",
        "device": device.name,
        "firmware_gpio": {
            role.key: firmware[role.firmware_gpio_key] for role in device.roles
        },
        "pcb": pcb_geometry["source"],
        "bus_members_checked": len(device.bus_members),
        "verified_chains": [
            "spec GPIO -> firmware contract -> compiled constants",
            "spec nets -> firmware contract -> controller connectivity",
            "declared peripheral pads -> circuit nets",
            "spec geometry -> geometry measured from .kicad_pcb",
            "extracted PCB -> enclosure contract -> mechanical report",
        ],
    }


if __name__ == "__main__":
    import sys

    from tools.devices import DEVICES

    name = sys.argv[1] if len(sys.argv) > 1 else "voice_lamp"
    print(json.dumps(validate_files(DEVICES[name]), ensure_ascii=False))
