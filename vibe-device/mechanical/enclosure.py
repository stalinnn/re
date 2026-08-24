"""Shared enclosure generation: one implementation for every device.

Replaces voice_lamp_enclosure.py and temp_display_enclosure.py, which were 77.6%
identical. The differences were mechanical features, not structure:

  voice lamp   LED cable side cut, microphone holder (additive), microphone
               opening, MOSFET vent array
  temp display OLED display window, sensor vent

All of these are now declared as data on the DeviceDescriptor: SideCut,
TopOpening, VentArray, and additive_features. The box, lip, standoffs and USB
cutout are common to both and stay here as code.

Anchoring note. The geometry checks below compare an opening's position against
the enclosure's own outer dimensions, and both sides derive from the same PCB
contract. They therefore confirm that an opening lands on the lid of the box that
was generated from this contract; they cannot detect a board that disagrees with
the specification. tools/validate.py owns that comparison. See
tests/anchoring_probe.py for the measurement that establishes this.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from build123d import Align, Box, Cylinder, Shape, export_step, export_stl

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.devices import DeviceDescriptor, SideCut, TopOpening, VentArray

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "mechanical" / "generated"
FIXED_EXPORT_TIME = datetime(2026, 1, 1)
EPSILON = 0.1


def spec_value(contract: dict[str, Any], path: tuple[Any, ...]) -> Any:
    value: Any = contract
    for segment in path:
        value = value[segment]
    return value


def minimum_aligned_box(length: float, width: float, height: float) -> Box:
    return Box(length, width, height, align=(Align.MIN, Align.MIN, Align.MIN))


def minimum_aligned_cylinder(radius: float, height: float) -> Cylinder:
    return Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN))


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


def microphone_holder(contract: dict[str, Any], lip_depth: float) -> Shape:
    """Three-sided rail pocket that captures the microphone module on the lid."""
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


# Additive lid features are named in the descriptor and resolved here, so a new
# device declares a feature by name rather than by editing this module's flow.
ADDITIVE_FEATURES = {"microphone_holder": microphone_holder}


def vent_centers(contract: dict[str, Any], array: VentArray) -> list[tuple[float, float]]:
    origin_x, origin_y = pcb_origin(contract)
    anchor = contract["placements"][array.placement_ref]["center_mm"]
    center_x = origin_x + anchor[0]
    center_y = origin_y + anchor[1]
    return [(center_x + dx, center_y + dy) for dx, dy in array.offsets_mm]


def side_cut_solid(
    contract: dict[str, Any],
    dimensions: dict[str, float],
    cut: SideCut,
) -> Shape:
    """Build one side-wall cutout. The wall field selects which face it pierces."""
    wall = contract["wall_mm"]
    epsilon = EPSILON
    width, height = spec_value(contract, cut.size_spec_key)
    center_x, center_y = interface_position(contract, cut.interface_key)
    board_thickness = contract["pcb"]["size_mm"][2]
    controller_height = contract["controller_dimensions_mm"][2]
    z = dimensions["pcb_floor_z"] + board_thickness + controller_height / 2
    slab = wall + 2 * epsilon

    if cut.wall == "X+":
        return translated_box(
            (slab, width, height),
            (dimensions["outer_width"] - wall - epsilon, center_y - width / 2, z - height / 2),
        )
    if cut.wall == "X-":
        return translated_box(
            (slab, width, height), (-epsilon, center_y - width / 2, z - height / 2)
        )
    if cut.wall == "Y+":
        return translated_box(
            (width, slab, height),
            (center_x - width / 2, dimensions["outer_height"] - wall - epsilon, z - height / 2),
        )
    if cut.wall == "Y-":
        return translated_box(
            (width, slab, height), (center_x - width / 2, -epsilon, z - height / 2)
        )
    raise ValueError(f"unknown wall {cut.wall!r} for {cut.interface_key}")


def make_base(
    contract: dict[str, Any],
    dimensions: dict[str, float],
    device: DeviceDescriptor,
) -> Shape:
    wall = contract["wall_mm"]
    floor = contract["floor_mm"]
    epsilon = EPSILON

    base = minimum_aligned_box(
        dimensions["outer_width"], dimensions["outer_height"], dimensions["base_height"]
    )
    base = base - translated_box(
        (
            dimensions["cavity_width"],
            dimensions["cavity_height"],
            dimensions["base_height"] - floor + epsilon,
        ),
        (wall, wall, floor),
    )

    origin_x, origin_y = pcb_origin(contract)
    standoff_height = contract["standoff_height_mm"]
    for hole in contract["mounting_holes"]:
        x = origin_x + hole["center_mm"][0]
        y = origin_y + hole["center_mm"][1]
        standoff = translated_cylinder(
            contract["standoff_outer_diameter_mm"], standoff_height, (x, y, floor)
        )
        bore = translated_cylinder(
            contract["standoff_hole_diameter_mm"],
            standoff_height + 2 * epsilon,
            (x, y, floor - epsilon),
        )
        base = base + standoff - bore

    for cut in device.side_cuts:
        base = base - side_cut_solid(contract, dimensions, cut)
    return base


def make_lid(
    contract: dict[str, Any],
    dimensions: dict[str, float],
    device: DeviceDescriptor,
) -> Shape:
    wall = contract["wall_mm"]
    clearance = contract["lid_clearance_mm"]
    lip_depth = contract["lid_lip_depth_mm"]
    lip_wall = contract["lid_lip_wall_mm"]
    lid_thickness = contract["lid_thickness_mm"]
    epsilon = EPSILON

    plate = translated_box(
        (dimensions["outer_width"], dimensions["outer_height"], lid_thickness),
        (0.0, 0.0, lip_depth),
    )
    lip_width = dimensions["cavity_width"] - 2 * clearance
    lip_height = dimensions["cavity_height"] - 2 * clearance
    lip_outer = translated_box(
        (lip_width, lip_height, lip_depth), (wall + clearance, wall + clearance, 0.0)
    )
    lip_inner = translated_box(
        (lip_width - 2 * lip_wall, lip_height - 2 * lip_wall, lip_depth + epsilon),
        (wall + clearance + lip_wall, wall + clearance + lip_wall, -epsilon),
    )
    lid = plate + (lip_outer - lip_inner)

    for name in device.additive_features:
        lid = lid + ADDITIVE_FEATURES[name](contract, lip_depth)

    for opening in device.top_openings:
        center_x, center_y = interface_position(contract, opening.interface_key)
        size = spec_value(contract, opening.size_spec_key)
        if opening.shape == "circle":
            solid = translated_cylinder(
                size, lid_thickness + 2 * epsilon, (center_x, center_y, lip_depth - epsilon)
            )
        elif opening.shape == "box":
            width, height = size
            solid = translated_box(
                (width, height, lid_thickness + 2 * epsilon),
                (center_x - width / 2, center_y - height / 2, lip_depth - epsilon),
            )
        else:
            raise ValueError(f"unknown opening shape {opening.shape!r}")
        lid = lid - solid

    for array in device.vent_arrays:
        diameter = spec_value(contract, array.diameter_spec_key)
        for x, y in vent_centers(contract, array):
            lid = lid - translated_cylinder(
                diameter, lid_thickness + 2 * epsilon, (x, y, lip_depth - epsilon)
            )
    return lid


def bounds_inside(
    center: tuple[float, float],
    size: tuple[float, float],
    bounds: Iterable[float],
    clearance: float,
) -> bool:
    x_min, y_min, x_max, y_max = bounds
    half_x, half_y = size[0] / 2, size[1] / 2
    return (
        center[0] - half_x >= x_min - clearance
        and center[0] + half_x <= x_max + clearance
        and center[1] - half_y >= y_min - clearance
        and center[1] + half_y <= y_max + clearance
    )


def window_within_outer(
    center: tuple[float, float],
    size: tuple[float, float],
    dimensions: dict[str, float],
) -> bool:
    """An opening must sit entirely on the lid's top plate, not breach a side wall.

    ANCHORED: both the centre and the bound derive from the same PCB contract, so
    this confirms the opening lands on the box built from this contract. It cannot
    detect a board that disagrees with the specification.
    """
    half_x, half_y = size[0] / 2, size[1] / 2
    return (
        center[0] - half_x >= 0.0
        and center[0] + half_x <= dimensions["outer_width"]
        and center[1] - half_y >= 0.0
        and center[1] + half_y <= dimensions["outer_height"]
    )


def opening_size(contract: dict[str, Any], opening: TopOpening) -> tuple[float, float]:
    value = spec_value(contract, opening.size_spec_key)
    if opening.shape == "circle":
        return (float(value), float(value))
    return (float(value[0]), float(value[1]))


def validate_geometry(
    contract: dict[str, Any],
    dimensions: dict[str, float],
    base: Shape,
    lid: Shape,
    device: DeviceDescriptor,
) -> dict[str, Any]:
    bounds = contract["pcb"]["bounds_mm"]
    interfaces = contract["interfaces"]
    checks: dict[str, bool] = {
        "base_shape_valid": bool(base.is_valid),
        "lid_shape_valid": bool(lid.is_valid),
        "base_positive_volume": base.volume > 0,
        "lid_positive_volume": lid.volume > 0,
        "mounting_hole_count": len(contract["mounting_holes"]) == 4,
        "controller_fits_pcb": bounds_inside(
            tuple(contract["placements"]["U1"]["center_mm"]),
            tuple(contract["controller_dimensions_mm"][:2]),
            bounds,
            contract["pcb_clearance_xy_mm"],
        ),
        "wall_above_printable_minimum": (
            contract["wall_mm"] >= contract["minimum_printable_wall_mm"]
        ),
        "lid_lip_clearance_positive": contract["lid_clearance_mm"] > 0,
    }

    # Declared interfaces must carry the outward normal the descriptor expects.
    for marker, (name, _opening_type, normal) in device.interface_markers.items():
        checks[f"{name}_normal_matches"] = interfaces[name]["outward_normal"] == normal

    # Each lid opening must land on the top plate.
    for opening in device.top_openings:
        size = opening_size(contract, opening)
        checks[f"{opening.interface_key}_within_lid"] = window_within_outer(
            interface_position(contract, opening.interface_key), size, dimensions
        )

    failures = sorted(name for name, passed in checks.items() if not passed)
    if failures:
        raise ValueError(f"mechanical validation failed: {failures}")
    return {
        "status": "pass",
        "device": device.name,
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


def generate_enclosure(device: DeviceDescriptor) -> dict[str, Any]:
    contract = json.loads(device.enclosure_contract_path.read_text(encoding="utf-8"))
    dimensions = enclosure_dimensions(contract)
    base = make_base(contract, dimensions, device)
    lid = make_lid(contract, dimensions, device)
    report = validate_geometry(contract, dimensions, base, lid, device)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    base_stl = OUTPUT_DIR / f"{device.name}_enclosure_base.stl"
    lid_stl = OUTPUT_DIR / f"{device.name}_enclosure_lid.stl"
    base_step = OUTPUT_DIR / f"{device.name}_enclosure_base.step"
    lid_step = OUTPUT_DIR / f"{device.name}_enclosure_lid.step"
    report_path = OUTPUT_DIR / f"{device.name}_mechanical_validation.json"

    export_stl(base, str(base_stl))
    export_stl(lid, str(lid_stl))
    export_step(base, str(base_step), timestamp=FIXED_EXPORT_TIME)
    export_step(lid, str(lid_step), timestamp=FIXED_EXPORT_TIME)

    report["files"] = [str(p.relative_to(OUTPUT_DIR.parent)) for p in (base_stl, lid_stl, base_step, lid_step)]
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    from tools.devices import DEVICES

    name = sys.argv[1] if len(sys.argv) > 1 else "voice_lamp"
    print(json.dumps(generate_enclosure(DEVICES[name]), ensure_ascii=False))

