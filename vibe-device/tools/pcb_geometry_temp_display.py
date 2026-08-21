"""Temp-display geometry: thin compatibility layer over tools.geometry.

The implementation moved to tools/geometry.py, which is shared by every device.
This module previously carried the oracle-circularity defect: it read the board
size out of the spec instead of measuring the Edge.Cuts outline, so a 61mm board
against a 60mm spec was reported as 60mm and the drift could not be detected by
any downstream comparison. The shared extractor takes no specification at all.
See tests/test_noninterference.py.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.devices import ROOT, TEMP_DISPLAY
from tools.geometry import (
    edge_bounds,
    enclosure_contract as _enclosure_contract,
    extract_geometry as _extract_geometry,
    footprint_text,
    load_spec,
    relative_source,
    transform,
    write_geometry_contracts as _write_geometry_contracts,
)

BOARD_PATH = TEMP_DISPLAY.board_path
SPEC_PATH = TEMP_DISPLAY.spec_path
GEOMETRY_PATH = TEMP_DISPLAY.geometry_path
ENCLOSURE_CONTRACT_PATH = TEMP_DISPLAY.enclosure_contract_path
INTERFACE_MARKERS = TEMP_DISPLAY.interface_markers

__all__ = [
    "BOARD_PATH",
    "ENCLOSURE_CONTRACT_PATH",
    "GEOMETRY_PATH",
    "INTERFACE_MARKERS",
    "ROOT",
    "SPEC_PATH",
    "edge_bounds",
    "enclosure_contract",
    "extract_geometry",
    "footprint_text",
    "load_spec",
    "relative_source",
    "transform",
    "write_geometry_contracts",
]


def extract_geometry(
    board_path: Path = BOARD_PATH,
    spec_path: Path | None = None,
) -> dict[str, Any]:
    return _extract_geometry(board_path, TEMP_DISPLAY)


def enclosure_contract(spec: dict[str, Any], geometry: dict[str, Any]) -> dict[str, Any]:
    return _enclosure_contract(spec, geometry, TEMP_DISPLAY)


def write_geometry_contracts(
    board_path: Path | None = None,
    spec_path: Path | None = None,
) -> dict[str, Any]:
    return _write_geometry_contracts(TEMP_DISPLAY)


if __name__ == "__main__":
    print(json.dumps(write_geometry_contracts(), ensure_ascii=False))
