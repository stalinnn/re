"""Temp display contract generation — forwarding shim.

This module and generate.py were 70.8% identical and have been collapsed into
tools/contracts.py. Call sites expect generate() and validate_spec(spec), so this
shim preserves both signatures while routing to the parameterized implementation
with the TEMP_DISPLAY descriptor.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Mapping

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.contracts import (
    firmware_contract as _firmware_contract,
    generate_contracts as _generate_contracts,
    load_spec as _load_spec,
    pcb_contract as _pcb_contract,
    render_cpp_contract,
    validate_spec as _validate_spec,
    write_json,
)
from tools.devices import TEMP_DISPLAY

ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = TEMP_DISPLAY.spec_path


def load_spec(path: Path | None = None) -> dict[str, Any]:
    return _load_spec(path or SPEC_PATH)


def validate_spec(spec: Mapping[str, Any]) -> list[str]:
    return _validate_spec(spec, TEMP_DISPLAY)


def firmware_contract(spec: Mapping[str, Any]) -> dict[str, Any]:
    return _firmware_contract(spec, TEMP_DISPLAY)


def pcb_contract(spec: Mapping[str, Any]) -> dict[str, Any]:
    return _pcb_contract(spec, TEMP_DISPLAY)


def generate(spec_path: Path | None = None) -> None:
    _generate_contracts(TEMP_DISPLAY)


if __name__ == "__main__":
    generate()
    print("✓ Temperature display contracts generated")
