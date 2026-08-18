from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from build123d import Align, Box, Cylinder, Shape, export_step, export_stl

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "generated" / "contracts" / "enclosure.json"
OUTPUT_DIR = ROOT / "mechanical" / "generated"
FIXED_EXPORT_TIME = datetime(2026, 1, 1)


def load_contract() -> dict[str, Any]:
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def minimum_aligned_box(length: float, width: float, height: float) -> Box:
    return Box(
        length,
        width,
        height,
        align=(Align.MIN, Align.MIN, Align.MIN),
    )


def minimum_aligned_cylinder(radius: float, height: float) -> Cylinder:
    return Cylinder(
        radius,
        height,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    )


def translated_box(
    size: tuple[float, float, float],
    position: tuple[float, float, float],
) -> Shape:
    return minimum_aligned_box(*size).translate(position)


def translated_cylinder(
    diameter: float,
    height: float,
    position: tuple[float, float, float],
) -> Shape:
    return minimum_aligned_cylinder(diameter / 2, height).translate(position)


def pcb_origin(contract: dict[str, Any]) -> tuple[float, float]:
    bounds = contract["pcb"]["bounds_mm"]
    offset = contract["wall_mm"] + contract["pcb_clearance_xy_mm"]
    return offset - bounds[0], offset - bounds[1]


def interface_position(contract: dict[str, Any], name: str) -> tuple[float, float]:
    origin_x, origin_y = pcb_origin(contract)
    center = contract["interfaces"][name]["center_mm"]
    return origin_x + center[0], origin_y + center[1]


def enclosure_dimensions(contract: dict[str, Any]) -> dict[str, float]:
    board_width, board_height, board_thickness = contract["pcb"]["size_mm"]
    wall = contract["wall_mm"]
    clearance_xy = contract["pcb_clearance_xy_mm"]
    cavity_width = board_width + 2 * clearance_xy
    cavity_height = board_height + 2 * clearance_xy
    pcb_floor_z = contract["floor_mm"] + contract["standoff_height_mm"]
    base_height = (
        pcb_floor_z
        + board_thickness
        + contract["component_height_allowance_mm"]
        + contract["pcb_clearance_z_mm"]
    )
    return {
        "outer_width": cavity_width + 2 * wall,
        "outer_height": cavity_height + 2 * wall,
        "cavity_width": cavity_width,
        "cavity_height": cavity_height,
        "pcb_floor_z": pcb_floor_z,
        "base_height": base_height,
    }


def make_base(contract: dict[str, Any], dimensions: dict[str, float]) -> Shape:
    wall = contract["wall_mm"]
    floor = contract["floor_mm"]
    epsilon = 0.1
    base = minimum_aligned_box(
        dimensions["outer_width"],
        dimensions["outer_height"],
        dimensions["base_height"],
    )
    cavity = translated_box(
        (
            dimensions["cavity_width"],
            dimensions["cavity_height"],
            dimensions["base_height"] - floor + epsilon,
        ),
        (wall, wall, floor),
    )
    base = base - cavity

    origin_x, origin_y = pcb_origin(contract)
    standoff_height = contract["standoff_height_mm"]
    standoff_diameter = contract["standoff_outer_diameter_mm"]
    hole_diameter = contract["standoff_hole_diameter_mm"]
    for hole in contract["mounting_holes"]:
        x = origin_x + hole["center_mm"][0]
        y = origin_y + hole["center_mm"][1]
        standoff = translated_cylinder(
            standoff_diameter,
            standoff_height,
            (x, y, floor),
        )
        bore = translated_cylinder(
            hole_diameter,
            standoff_height + 2 * epsilon,
            (x, y, floor - epsilon),
        )
        base = base + standoff - bore

    board_thickness = contract["pcb"]["size_mm"][2]
    controller_height = contract["controller_dimensions_mm"][2]
    usb_width, usb_height = contract["usb_cutout_mm"]
    usb_x, usb_y = interface_position(contract, "usb_c")
    usb_z = dimensions["pcb_floor_z"] + board_thickness + controller_height / 2
    usb_cut = translated_box(
        (wall + 2 * epsilon, usb_width, usb_height),
        (
            dimensions["outer_width"] - wall - epsilon,
            usb_y - usb_width / 2,
            usb_z - usb_height / 2,
        ),
    )
    base = base - usb_cut

    led_width, led_height = contract["led_cable_cutout_mm"]
    led_x, led_y = interface_position(contract, "led_output")
    led_z = dimensions["pcb_floor_z"] + board_thickness + led_height / 2
    led_cut = translated_box(
        (led_width, wall + 2 * epsilon, led_height),
        (
            led_x - led_width / 2,
            dimensions["outer_height"] - wall - epsilon,
            led_z - led_height / 2,
        ),
    )
    return base - led_cut


def microphone_holder(
    contract: dict[str, Any],
    lip_depth: float,
) -> Shape:
    center_x, center_y = interface_position(contract, "microphone")
    module_width, module_height, _ = contract["microphone_dimensions_mm"]
    clearance = contract["pcb_clearance_xy_mm"]
    rail = contract["lid_lip_wall_mm"]
    pocket_width = module_width + 2 * clearance
    pocket_height = module_height + 2 * clearance

    holder = translated_box(
        (pocket_width + 2 * rail, rail, lip_depth),
        (center_x - pocket_width / 2 - rail, center_y - pocket_height / 2 - rail, 0.0),
    )
    holder = holder + translated_box(
        (pocket_width + 2 * rail, rail, lip_depth),
        (center_x - pocket_width / 2 - rail, center_y + pocket_height / 2, 0.0),
    )
    holder = holder + translated_box(
        (rail, pocket_height, lip_depth),
        (center_x - pocket_width / 2 - rail, center_y - pocket_height / 2, 0.0),
    )
    return holder


def vent_centers(contract: dict[str, Any]) -> list[tuple[float, float]]:
    origin_x, origin_y = pcb_origin(contract)
    mosfet = contract["placements"]["Q1"]["center_mm"]
    center_x = origin_x + mosfet[0]
    center_y = origin_y + mosfet[1]
    return [
        (center_x - 4.5, center_y - 2.0),
        (center_x - 1.5, center_y - 2.0),
        (center_x + 1.5, center_y - 2.0),
        (center_x + 4.5, center_y - 2.0),
    ]


def make_lid(contract: dict[str, Any], dimensions: dict[str, float]) -> Shape:
    wall = contract["wall_mm"]
    clearance = contract["lid_clearance_mm"]
    lip_depth = contract["lid_lip_depth_mm"]
    lip_wall = contract["lid_lip_wall_mm"]
    lid_thickness = contract["lid_thickness_mm"]
    epsilon = 0.1

    plate = translated_box(
        (dimensions["outer_width"], dimensions["outer_height"], lid_thickness),
        (0.0, 0.0, lip_depth),
    )
    lip_width = dimensions["cavity_width"] - 2 * clearance
    lip_height = dimensions["cavity_height"] - 2 * clearance
    lip_outer = translated_box(
        (lip_width, lip_height, lip_depth),
        (wall + clearance, wall + clearance, 0.0),
    )
    lip_inner = translated_box(
        (lip_width - 2 * lip_wall, lip_height - 2 * lip_wall, lip_depth + epsilon),
        (wall + clearance + lip_wall, wall + clearance + lip_wall, -epsilon),
    )
    lid = plate + (lip_outer - lip_inner) + microphone_holder(contract, lip_depth)

    microphone_x, microphone_y = interface_position(contract, "microphone")
    microphone_hole = translated_cylinder(
        contract["microphone_opening_diameter_mm"],
        lid_thickness + 2 * epsilon,
        (microphone_x, microphone_y, lip_depth - epsilon),
    )
    lid = lid - microphone_hole

    vent_diameter = contract["vent_hole_diameter_mm"]
    for x, y in vent_centers(contract):
        vent = translated_cylinder(
            vent_diameter,
            lid_thickness + 2 * epsilon,
            (x, y, lip_depth - epsilon),
        )
        lid = lid - vent
    return lid


def bounds_inside(
    center: tuple[float, float],
    size: tuple[float, float],
    bounds: Iterable[float],
    clearance: float,
) -> bool:
    x_min, y_min, x_max, y_max = bounds
    half_x = size[0] / 2
    half_y = size[1] / 2
    return (
        center[0] - half_x >= x_min - clearance
        and center[0] + half_x <= x_max + clearance
        and center[1] - half_y >= y_min - clearance
        and center[1] + half_y <= y_max + clearance
    )


def validate_geometry(
    contract: dict[str, Any],
    dimensions: dict[str, float],
    base: Shape,
    lid: Shape,
) -> dict[str, Any]:
    bounds = contract["pcb"]["bounds_mm"]
    placements = contract["placements"]
    interfaces = contract["interfaces"]
    checks = {
        "base_shape_valid": bool(base.is_valid),
        "lid_shape_valid": bool(lid.is_valid),
        "base_positive_volume": base.volume > 0,
        "lid_positive_volume": lid.volume > 0,
        "mounting_hole_count": len(contract["mounting_holes"]) == 4,
        "usb_side_matches": interfaces["usb_c"]["outward_normal"] == [1.0, 0.0, 0.0],
        "led_side_matches": interfaces["led_output"]["outward_normal"] == [0.0, 1.0, 0.0],
        "microphone_top_matches": interfaces["microphone"]["outward_normal"] == [0.0, 0.0, 1.0],
        "controller_fits_pcb": bounds_inside(
            tuple(placements["U1"]["center_mm"]),
            tuple(contract["controller_dimensions_mm"][:2]),
            bounds,
            contract["pcb_clearance_xy_mm"],
        ),
        "microphone_module_fits_enclosure": bounds_inside(
            tuple(interfaces["microphone"]["center_mm"]),
            tuple(contract["microphone_dimensions_mm"][:2]),
            bounds,
            contract["pcb_clearance_xy_mm"] + contract["wall_mm"],
        ),
        "wall_above_printable_minimum": contract["wall_mm"] >= contract["minimum_printable_wall_mm"],
        "lid_lip_clearance_positive": contract["lid_clearance_mm"] > 0,
        "base_covers_component_height": dimensions["base_height"]
        > dimensions["pcb_floor_z"] + contract["pcb"]["size_mm"][2],
    }
    failures = sorted(name for name, passed in checks.items() if not passed)
    if failures:
        raise ValueError(f"mechanical validation failed: {failures}")
    return {
        "status": "pass",
        "checks": checks,
        "source_pcb": contract["source_pcb"],
        "outer_dimensions_mm": [
            dimensions["outer_width"],
            dimensions["outer_height"],
            dimensions["base_height"],
        ],
        "base_volume_mm3": round(base.volume, 3),
        "lid_volume_mm3": round(lid.volume, 3),
        "interfaces": interfaces,
    }


def export_shape(shape: Shape, stem: str) -> list[str]:
    step_path = OUTPUT_DIR / f"{stem}.step"
    stl_path = OUTPUT_DIR / f"{stem}.stl"
    if not export_step(shape, step_path, timestamp=FIXED_EXPORT_TIME):
        raise RuntimeError(f"STEP export failed: {step_path}")
    if not export_stl(shape, stl_path):
        raise RuntimeError(f"STL export failed: {stl_path}")
    for path in (step_path, stl_path):
        if path.stat().st_size < 1000:
            raise RuntimeError(f"mechanical export is unexpectedly small: {path}")
    return [str(step_path.relative_to(ROOT)).replace("\\", "/"), str(stl_path.relative_to(ROOT)).replace("\\", "/")]


def generate_enclosure() -> dict[str, Any]:
    contract = load_contract()
    dimensions = enclosure_dimensions(contract)
    base = make_base(contract, dimensions)
    lid = make_lid(contract, dimensions)
    report = validate_geometry(contract, dimensions, base, lid)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    report["files"] = [
        *export_shape(base, "voice_lamp_base"),
        *export_shape(lid, "voice_lamp_lid"),
    ]
    (OUTPUT_DIR / "mechanical_validation.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return report


if __name__ == "__main__":
    print(json.dumps(generate_enclosure(), ensure_ascii=False))