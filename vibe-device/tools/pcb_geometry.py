"""Voice-lamp geometry: thin compatibility layer over tools.geometry.

The implementation moved to tools/geometry.py, which is shared by every device.
The spec_path parameter is accepted and ignored so existing callers keep working;
extraction is noninterfering and never reads a specification. See
tests/test_noninterference.py.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.devices import ROOT, VOICE_LAMP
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

DEFAULT_BOARD_PATH = VOICE_LAMP.board_path
DEFAULT_SPEC_PATH = VOICE_LAMP.spec_path
GEOMETRY_PATH = VOICE_LAMP.geometry_path
ENCLOSURE_CONTRACT_PATH = VOICE_LAMP.enclosure_contract_path
INTERFACE_MARKERS = VOICE_LAMP.interface_markers

__all__ = [
    "DEFAULT_BOARD_PATH",
    "DEFAULT_SPEC_PATH",
    "ENCLOSURE_CONTRACT_PATH",
    "GEOMETRY_PATH",
    "INTERFACE_MARKERS",
    "ROOT",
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
    board_path: Path = DEFAULT_BOARD_PATH,
    spec_path: Path | None = None,
) -> dict[str, Any]:
    return _extract_geometry(board_path, VOICE_LAMP)


def enclosure_contract(spec: dict[str, Any], geometry: dict[str, Any]) -> dict[str, Any]:
    return _enclosure_contract(spec, geometry, VOICE_LAMP)


def write_geometry_contracts(
    board_path: Path | None = None,
    spec_path: Path | None = None,
) -> dict[str, Any]:
    return _write_geometry_contracts(VOICE_LAMP)


if __name__ == "__main__":
    print(json.dumps(write_geometry_contracts(), ensure_ascii=False))
