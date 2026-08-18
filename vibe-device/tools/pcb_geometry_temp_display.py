from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import yaml
from kiutils.board import Board
from kiutils.footprint import Footprint
from kiutils.items.fpitems import FpText
from kiutils.items.gritems import GrLine

ROOT = Path(__file__).resolve().parents[1]
BOARD_PATH = ROOT / "hardware" / "kicad" / "temp_display.kicad_pcb"
SPEC_PATH = ROOT / "spec" / "temp_display.yaml"
GEOMETRY_PATH = ROOT / "hardware" / "generated" / "temp_display_pcb_geometry.json"
ENCLOSURE_CONTRACT_PATH = ROOT / "generated" / "contracts" / "temp_display_enclosure.json"

INTERFACE_MARKERS = {
    "MECH_USB_CUTOUT_SIDE_Y_NEG": ("usb_c", "side", [0.0, -1.0, 0.0]),
    "MECH_DISPLAY_WINDOW_TOP": ("display", "top", [0.0, 0.0, 1.0]),
    "MECH_SENSOR_VENT_TOP": ("sensor", "top", [0.0, 0.0, 1.0]),
}


def load_spec(path: Path = SPEC_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def transform(position: tuple[float, float], footprint: Footprint) -> list[float]:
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


def extract_geometry(
    board_path: Path = BOARD_PATH,
    spec_path: Path = SPEC_PATH,
) -> dict[str, Any]:
    board = Board.from_file(str(board_path), encoding="utf-8")
    spec = load_spec(spec_path)
    bounds = edge_bounds(board)
    width = round(bounds[2] - bounds[0], 4)
    height = round(bounds[3] - bounds[1], 4)

    expected_width, expected_height, expected_thickness = spec["pcb"]["size_mm"]
    actual_size = [width, height, float(board.general.thickness)]
    expected_size = [float(expected_width), float(expected_height), float(expected_thickness)]
    if actual_size != expected_size:
        raise ValueError(f"PCB size {actual_size} does not match specification {expected_size}")

    placements: dict[str, Any] = {}
    holes: list[dict[str, Any]] = []
    interfaces: dict[str, Any] = {}

    for footprint in board.footprints:
        reference = footprint_text(footprint, "reference")
        value = footprint_text(footprint, "value")
        if not reference or footprint.position is None:
            continue
        placements[reference] = {
            "center_mm": [round(footprint.position.X, 4), round(footprint.position.Y, 4)],
            "rotation_deg": float(footprint.position.angle or 0.0),
            "side": "top" if footprint.layer == "F.Cu" else "bottom",
            "value": value,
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
            if not isinstance(item, FpText) or item.text not in INTERFACE_MARKERS:
                continue
            name, opening_type, normal = INTERFACE_MARKERS[item.text]
            interfaces[name] = {
                "ref": reference,
                "center_mm": transform((item.position.X, item.position.Y), footprint),
                "opening_type": opening_type,
                "outward_normal": normal,
            }

    holes.sort(key=lambda item: item["ref"])
    expected_holes = sorted(
        [list(map(float, center)) for center in spec["pcb"]["mounting_holes"]["centers_mm"]]
    )
    actual_holes = sorted([hole["center_mm"] for hole in holes])
    if actual_holes != expected_holes:
        raise ValueError(f"PCB mounting holes {actual_holes} do not match {expected_holes}")

    missing_interfaces = sorted({"usb_c", "display", "sensor"} - interfaces.keys())
    if missing_interfaces:
        raise ValueError(f"PCB is missing mechanical interface markers: {missing_interfaces}")

    return {
        "schema_version": 1,
        "source": str(board_path.relative_to(ROOT)).replace("\\", "/"),
        "board": {
            "bounds_mm": bounds,
            "size_mm": actual_size,
        },
        "mounting_holes": holes,
        "placements": dict(sorted(placements.items())),
        "interfaces": dict(sorted(interfaces.items())),
    }


def enclosure_contract(spec: dict[str, Any], geometry: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source_pcb": geometry["source"],
        "pcb": geometry["board"],
        "mounting_holes": geometry["mounting_holes"],
        "placements": geometry["placements"],
        "interfaces": geometry["interfaces"],
        "controller_dimensions_mm": spec["controller"]["dimensions_mm"],
        "sensor_dimensions_mm": spec["sensor"]["dimensions_mm"],
        "display_dimensions_mm": spec["display"]["dimensions_mm"],
        "display_screen_size_mm": spec["display"]["screen_size_mm"],
        **spec["enclosure"],
    }


def write_geometry_contracts(
    board_path: Path = BOARD_PATH,
    spec_path: Path = SPEC_PATH,
) -> dict[str, Any]:
    geometry = extract_geometry(board_path, spec_path)
    spec = load_spec(spec_path)
    GEOMETRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    ENCLOSURE_CONTRACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    GEOMETRY_PATH.write_text(
        json.dumps(geometry, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    ENCLOSURE_CONTRACT_PATH.write_text(
        json.dumps(enclosure_contract(spec, geometry), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return geometry


if __name__ == "__main__":
    print(json.dumps(write_geometry_contracts(), ensure_ascii=False))