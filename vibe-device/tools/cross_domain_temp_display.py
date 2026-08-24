"""Cross-domain validation for temp_display — forwarding shim.

This module and its twin cross_domain.py were 72.8% identical and have been
collapsed into tools/validate.py. The seven call sites expect
cross_domain_temp_display.validate_files(), so this shim preserves that
signature while routing to the parameterized implementation with the TEMP_DISPLAY
descriptor.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Mapping

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.devices import TEMP_DISPLAY
from tools.validate import (
    load_json as _load_json,
    load_yaml as _load_yaml,
    parse_firmware_constants as _parse_firmware_constants,
    validate_cross_domain as _validate_cross_domain,
    validate_files as _validate_files,
)

ROOT = Path(__file__).resolve().parents[1]

# Exposed constants for backward compatibility with tests that import these.
SPEC_PATH = TEMP_DISPLAY.spec_path
FIRMWARE_CONTRACT_PATH = TEMP_DISPLAY.firmware_contract_path
FIRMWARE_HEADER_PATH = TEMP_DISPLAY.firmware_header_path
CIRCUIT_PATH = TEMP_DISPLAY.circuit_path
BOARD_PATH = TEMP_DISPLAY.board_path
ENCLOSURE_CONTRACT_PATH = TEMP_DISPLAY.enclosure_contract_path
MECHANICAL_REPORT_PATH = TEMP_DISPLAY.mechanical_report_path


def load_json(path: Path) -> dict[str, Any]:
    return _load_json(path)


def load_yaml(path: Path) -> dict[str, Any]:
    return _load_yaml(path)


def parse_firmware_constants(path: Path | None = None) -> dict[str, int]:
    return _parse_firmware_constants(path or FIRMWARE_HEADER_PATH, TEMP_DISPLAY)


def validate_cross_domain(
    spec: Mapping[str, Any],
    firmware: Mapping[str, Any],
    firmware_constants: Mapping[str, int],
    circuit: Mapping[str, Any],
    pcb_geometry: Mapping[str, Any],
    enclosure: Mapping[str, Any],
    mechanical_report: Mapping[str, Any],
) -> list[str]:
    return _validate_cross_domain(
        spec,
        firmware,
        firmware_constants,
        circuit,
        pcb_geometry,
        enclosure,
        mechanical_report,
        TEMP_DISPLAY,
    )


def validate_files() -> dict:
    return _validate_files(TEMP_DISPLAY)


if __name__ == "__main__":
    import json

    print(json.dumps(validate_files(), ensure_ascii=False))


