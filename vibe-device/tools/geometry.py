"""Shared geometry extraction: one implementation for every device.

This replaces pcb_geometry.py and pcb_geometry_temp_display.py, which were
line-for-line identical apart from four pieces of data now held in devices.py.

Noninterference. extract_geometry() takes a board file and a device descriptor.
It does not take a specification and cannot read one, so its output cannot echo
an expected value back at whoever compares the two. That is not a stylistic
choice: the temp-display extractor previously read the board size out of the
spec instead of measuring Edge.Cuts, which made board-size drift structurally
undetectable no matter how many checks were added downstream. Comparing against
the spec belongs to validate_cross_domain. See tests/test_noninterference.py.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterable

import yaml
from kiutils.board import Board
from kiutils.footprint import Footprint
from kiutils.items.fpitems import FpText
from kiutils.items.gritems import GrLine

from tools.devices import ROOT, DeviceDescriptor


def load_spec(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def transform(position: Iterable[float], footprint: Footprint) -> list[float]:
    """Map a footprint-local coordinate into board coordinates (an SE(2) action)."""
    if footprint.position is None:
        raise ValueError(f"footprint {footprint.libId} has no board position")
    x, y = position
    angle = math.radians(float(footprint.position.angle or 0.0))
    return [
        round(footprint.position.X + x * math.cos(angle) - y * math.sin(angle), 4),
        round(footprint.position.Y + x * math.sin(angle) + y * math.cos(angle), 4),
    ]


def footprint_text(footprint: Footprint, text_type: str) -> str:
    for item in footprint.graphicItems:
        if isinstance(item, FpText) and item.type == text_type:
            return item.text
    return ""


def edge_bounds(board: Board) -> list[float]:
    edge_lines = [
        item
        for item in board.graphicItems
        if isinstance(item, GrLine) and item.layer == "Edge.Cuts"
    ]
    if not edge_lines:
        raise ValueError("PCB has no Edge.Cuts outline")
    xs = [coordinate for line in edge_lines for coordinate in (line.start.X, line.end.X)]
    ys = [coordinate for line in edge_lines for coordinate in (line.start.Y, line.end.Y)]
    return [round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)]


def relative_source(board_path: Path) -> str:
    try:
        return str(board_path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return board_path.name


def extract_geometry(
    board_path: Path,
    device: DeviceDescriptor,
) -> dict[str, Any]:
    """Observe board geometry. Takes no specification, by design."""
    board = Board.from_file(str(board_path), encoding="utf-8")
    bounds = edge_bounds(board)
    width = round(bounds[2] - bounds[0], 4)
    height = round(bounds[3] - bounds[1], 4)

    placements: dict[str, Any] = {}
    holes: list[dict[str, Any]] = []
    interfaces: dict[str, Any] = {}

    for footprint in board.footprints:
        reference = footprint_text(footprint, "reference")
        if not reference or footprint.position is None:
            continue
        placements[reference] = {
            "center_mm": [round(footprint.position.X, 4), round(footprint.position.Y, 4)],
            "rotation_deg": float(footprint.position.angle or 0.0),
            "side": "top" if footprint.layer == "F.Cu" else "bottom",
            "value": footprint_text(footprint, "value"),
        }

        for pad in footprint.pads:
            if pad.type != "np_thru_hole" or pad.drill is None:
                continue
            holes.append(
                {
                    "ref": reference,
                    "center_mm": transform((pad.position.X, pad.position.Y), footprint),
                    "diameter_mm": float(pad.drill.diameter),
                }
            )

        for item in footprint.graphicItems:
            if not isinstance(item, FpText) or item.text not in device.interface_markers:
                continue
            name, opening_type, normal = device.interface_markers[item.text]
            interfaces[name] = {
                "ref": reference,
                "center_mm": transform((item.position.X, item.position.Y), footprint),
                "opening_type": opening_type,
                "outward_normal": normal,
            }

    holes.sort(key=lambda item: item["ref"])

    missing_interfaces = sorted(device.required_interfaces - interfaces.keys())
    if missing_interfaces:
        raise ValueError(f"PCB is missing mechanical interface markers: {missing_interfaces}")

    return {
        "schema_version": 1,
        "source": relative_source(board_path),
        "board": {
            "bounds_mm": bounds,
            "size_mm": [width, height, float(board.general.thickness)],
        },
        "mounting_holes": holes,
        "placements": dict(sorted(placements.items())),
        "interfaces": dict(sorted(interfaces.items())),
    }


def enclosure_contract(
    spec: dict[str, Any],
    geometry: dict[str, Any],
    device: DeviceDescriptor,
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source_pcb": geometry["source"],
        "pcb": geometry["board"],
        "mounting_holes": geometry["mounting_holes"],
        "placements": geometry["placements"],
        "interfaces": geometry["interfaces"],
        **device.enclosure_extras(spec),
        **spec["enclosure"],
    }


def write_geometry_contracts(device: DeviceDescriptor) -> dict[str, Any]:
    geometry = extract_geometry(device.board_path, device)
    spec = load_spec(device.spec_path)
    device.geometry_path.parent.mkdir(parents=True, exist_ok=True)
    device.enclosure_contract_path.parent.mkdir(parents=True, exist_ok=True)
    device.geometry_path.write_text(
        json.dumps(geometry, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    device.enclosure_contract_path.write_text(
        json.dumps(enclosure_contract(spec, geometry, device), indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    return geometry


if __name__ == "__main__":
    import sys

    from tools.devices import DEVICES

    name = sys.argv[1] if len(sys.argv) > 1 else "voice_lamp"
    print(json.dumps(write_geometry_contracts(DEVICES[name]), ensure_ascii=False))
