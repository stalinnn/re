from __future__ import annotations

import copy
import json
import math
import sys
import uuid
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import yaml
from kiutils.board import Board
from kiutils.footprint import Attributes, DrillDefinition, Footprint, Pad
from kiutils.items.brditems import Segment, Via
from kiutils.items.common import Effects, Font, Net, Position, TitleBlock
from kiutils.items.fpitems import FpLine, FpText
from kiutils.items.gritems import GrLine, GrText

ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = ROOT / "spec" / "temp_display.yaml"
CIRCUIT_PATH = ROOT / "hardware" / "generated" / "temp_display_circuit.json"
BOARD_PATH = ROOT / "hardware" / "kicad" / "temp_display.kicad_pcb"
FOOTPRINT_LIBRARY_PATH = ROOT / "hardware" / "libraries" / "footprints" / "VoiceLamp.pretty"

# 简化布局：网格放置，无路由
LAYOUT: Mapping[str, tuple[float, float, float]] = {
    "U1": (15.0, 21.0, 0.0),   # XIAO ESP32-C3 控制器（左中）
    "U2": (48.0, 30.0, 0.0),   # SHT31 传感器接头（右上，靠边通风）
    "U3": (30.0, 30.0, 0.0),   # SSD1306 显示器接头（中上，居中显示）
    "C1": (15.0, 8.0, 0.0),    # 去耦电容（XIAO下方）
    "R1": (22.0, 37.0, 0.0),   # I2C SDA 上拉
    "R2": (30.0, 37.0, 0.0),   # I2C SCL 上拉
}


def stamp(kind: str, key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"vibe-device/temp-display/{kind}/{key}"))


def load_inputs() -> tuple[dict[str, Any], dict[str, Any]]:
    with SPEC_PATH.open(encoding="utf-8") as stream:
        spec = yaml.safe_load(stream)
    return spec, json.loads(CIRCUIT_PATH.read_text(encoding="utf-8"))


def text_effects(size: float = 1.0, thickness: float = 0.15) -> Effects:
    return Effects(font=Font(height=size, width=size, thickness=thickness))


def footprint_text(
    ref: str,
    text_type: str,
    text: str,
    position: tuple[float, float],
    layer: str,
    *,
    hidden: bool = False,
    size: float = 1.0,
) -> FpText:
    return FpText(
        type=text_type,
        text=text,
        position=Position(X=position[0], Y=position[1]),
        layer=layer,
        hide=hidden,
        effects=text_effects(size),
        tstamp=stamp("footprint-text", f"{ref}/{text_type}/{text}"),
    )


def rectangle_lines(
    ref: str,
    layer: str,
    bounds: tuple[float, float, float, float],
    width: float,
) -> list[FpLine]:
    x_min, y_min, x_max, y_max = bounds
    points = [(x_min, y_min), (x_max, y_min), (x_max, y_max), (x_min, y_max)]
    return [
        FpLine(
            start=Position(X=start[0], Y=start[1]),
            end=Position(X=end[0], Y=end[1]),
            layer=layer,
            width=width,
            tstamp=stamp("footprint-line", f"{ref}/{layer}/{index}"),
        )
        for index, (start, end) in enumerate(zip(points, points[1:] + points[:1]), start=1)
    ]


def base_footprint(
    ref: str,
    value: str,
    footprint_name: str,
    footprint_type: str,
    courtyard: tuple[float, float, float, float],
    fabrication: tuple[float, float, float, float],
) -> Footprint:
    x, y, angle = LAYOUT[ref]
    footprint = Footprint.create_new(
        f"VoiceLamp:{footprint_name}",
        value,
        type=footprint_type,
        reference=ref,
    )
    footprint.tedit = "0"
    footprint.tstamp = stamp("footprint", ref)
    footprint.position = Position(X=x, Y=y, angle=angle)
    footprint.attributes = Attributes(type=None if footprint_type == "other" else footprint_type)
    footprint.graphicItems = [
        footprint_text(ref, "reference", ref, (0.0, courtyard[1] - 1.0), "F.Fab"),
        footprint_text(ref, "value", value, (0.0, 0.0), "F.Fab", hidden=True),
        *rectangle_lines(ref, "F.Fab", fabrication, 0.1),
        *rectangle_lines(ref, "F.CrtYd", courtyard, 0.05),
    ]
    return footprint


def add_marker(footprint: Footprint, ref: str, text: str, position: tuple[float, float]) -> None:
    footprint.graphicItems.append(
        footprint_text(ref, "user", text, position, "F.Fab", hidden=True, size=0.6)
    )


def make_pad(
    ref: str,
    number: str,
    position: tuple[float, float],
    size: tuple[float, float],
    pad_type: str,
    shape: str,
    net: Net | None,
    *,
    drill: float | None = None,
    pin_function: str | None = None,
) -> Pad:
    if pad_type == "smd":
        layers = ["F.Cu", "F.Paste", "F.Mask"]
    elif pad_type == "np_thru_hole":
        layers = ["*.Cu", "*.Mask"]
    else:
        layers = ["*.Cu", "*.Mask"]
    return Pad(
        number=number,
        type=pad_type,
        shape=shape,
        position=Position(X=position[0], Y=position[1]),
        size=Position(X=size[0], Y=size[1]),
        drill=DrillDefinition(diameter=drill) if drill is not None else None,
        layers=layers,
        net=net,
        tstamp=stamp("pad", f"{ref}/{number}"),
        pinFunction=pin_function,
        pinType="passive" if net is not None else None,
        roundrectRatio=0.2 if shape == "roundrect" else None,
    )


def build_netlist(circuit: Mapping[str, Any]) -> tuple[list[Net], dict[tuple[str, str], Net], dict[str, Net]]:
    nets = [Net(number=0, name="")]
    by_pin: dict[tuple[str, str], Net] = {}
    by_name: dict[str, Net] = {}
    for number, (name, pins) in enumerate(sorted(circuit["nets"].items()), start=1):
        net = Net(number=number, name=name)
        nets.append(net)
        by_name[name] = net
        for pin in pins:
            by_pin[(pin["ref"], str(pin["pin"]))] = net
    return nets, by_pin, by_name


def xiao_footprint(pin_nets: Mapping[tuple[str, str], Net]) -> Footprint:
    ref = "U1"
    footprint = base_footprint(
        ref,
        "Seeed XIAO ESP32-C3",
        "XIAO-ESP32-C3-DIP",
        "through_hole",
        (-9.0, -9.0, 9.0, 9.0),
        (-8.9, -8.9, 8.9, 8.9),
    )
    
    # XIAO 双排 11 针布局（2.54mm 间距，行间距 7.62mm）
    for column in range(1, 12):
        left_y = -12.7 + (column - 1) * 2.54
        footprint.pads.append(
            make_pad(
                ref,
                str(column),
                (-3.81, left_y),
                (1.7, 1.7),
                "thru_hole",
                "circle",
                pin_nets.get((ref, str(column))),
                drill=1.0,
            )
        )
        right_y = -12.7 + (column - 1) * 2.54
        footprint.pads.append(
            make_pad(
                ref,
                str(column + 11),
                (3.81, right_y),
                (1.7, 1.7),
                "thru_hole",
                "circle",
                pin_nets.get((ref, str(column + 11))),
                drill=1.0,
            )
        )
    # USB-C 连接器在模块顶端（-Y 方向为板边）
    add_marker(footprint, ref, "MECH_USB_CUTOUT_SIDE_Y_NEG", (0.0, -14.0))
    return footprint


def header_1x04(ref: str, pin_nets: Mapping[tuple[str, str], Net]) -> Footprint:
    footprint = base_footprint(
        ref,
        "Pin Header 1x04",
        "PinHeader_1x04_P2.54mm_Vertical",
        "through_hole",
        (-1.8, -1.8, 1.8, 10.7),
        (-1.3, -1.3, 1.3, 10.2),
    )
    for index in range(1, 5):
        footprint.pads.append(
            make_pad(
                ref,
                str(index),
                (0.0, (index - 1) * 2.54),
                (1.7, 1.7),
                "thru_hole",
                "circle",
                pin_nets.get((ref, str(index))),
                drill=1.0,
            )
        )
    # 接头中心作为模块几何中心（U2=传感器通风孔，U3=显示窗口）
    if ref == "U2":
        add_marker(footprint, ref, "MECH_SENSOR_VENT_TOP", (0.0, 3.81))
    elif ref == "U3":
        add_marker(footprint, ref, "MECH_DISPLAY_WINDOW_TOP", (0.0, 3.81))
    return footprint


def chip_2pad(
    ref: str,
    value: str,
    footprint_name: str,
    pin_nets: Mapping[tuple[str, str], Net],
    *,
    pad_spacing: float = 1.6,
    pad_size: tuple[float, float] = (0.95, 0.95),
    courtyard: tuple[float, float, float, float] = (-1.5, -0.9, 1.5, 0.9),
    fabrication: tuple[float, float, float, float] = (-0.8, -0.4, 0.8, 0.4),
) -> Footprint:
    footprint = base_footprint(ref, value, footprint_name, "smd", courtyard, fabrication)
    half_spacing = pad_spacing / 2.0
    footprint.pads.extend(
        [
            make_pad(ref, "1", (-half_spacing, 0.0), pad_size, "smd", "roundrect", pin_nets.get((ref, "1"))),
            make_pad(ref, "2", (half_spacing, 0.0), pad_size, "smd", "roundrect", pin_nets.get((ref, "2"))),
        ]
    )
    return footprint


def connected_pins(board: Board) -> dict[str, list[dict[str, str]]]:
    result: dict[str, list[dict[str, str]]] = {}
    for footprint in board.footprints:
        reference = next(
            (item.text for item in footprint.graphicItems if isinstance(item, FpText) and item.type == "reference"),
            "",
        )
        for pad in footprint.pads:
            if reference and pad.net is not None:
                result.setdefault(pad.net.name, []).append(
                    {"ref": reference, "pin": str(pad.number)}
                )
    for pins in result.values():
        pins.sort(key=lambda item: (item["ref"], item["pin"]))
    return dict(sorted(result.items()))


def validate_connectivity(board: Board, circuit: Mapping[str, Any]) -> None:
    expected = {
        name: sorted(
            [{"ref": pin["ref"], "pin": str(pin["pin"])} for pin in pins],
            key=lambda item: (item["ref"], item["pin"]),
        )
        for name, pins in circuit["nets"].items()
    }
    actual = connected_pins(board)
    if actual != dict(sorted(expected.items())):
        raise ValueError(
            "PCB pad connectivity differs from circuit manifest:\n"
            + json.dumps({"expected": expected, "actual": actual}, indent=2)
        )


def board_line(index: int, start: tuple[float, float], end: tuple[float, float]) -> GrLine:
    return GrLine(
        start=Position(X=start[0], Y=start[1]),
        end=Position(X=end[0], Y=end[1]),
        layer="Edge.Cuts",
        width=0.1,
        tstamp=stamp("board-edge", str(index)),
    )


def mounting_hole(index: int, center: Sequence[float], diameter: float) -> Footprint:
    ref = f"H{index}"
    footprint = Footprint.create_new(
        "VoiceLamp:MountingHole_3.2mm",
        "MountingHole_3.2mm",
        type="other",
        reference=ref,
    )
    footprint.tedit = "0"
    footprint.tstamp = stamp("footprint", ref)
    footprint.position = Position(X=float(center[0]), Y=float(center[1]), angle=0.0)
    footprint.attributes = Attributes(
        boardOnly=True,
        excludeFromPosFiles=True,
        excludeFromBom=True,
        allowMissingCourtyard=False,
    )
    radius = diameter / 2
    footprint.graphicItems = [
        footprint_text(ref, "reference", ref, (0.0, radius + 1.5), "F.Fab"),
        footprint_text(ref, "value", f"MountingHole_{diameter:.1f}mm", (0.0, 0.0), "F.Fab", hidden=True),
    ]
    footprint.pads = [
        make_pad(
            ref,
            "",
            (0.0, 0.0),
            (diameter, diameter),
            "np_thru_hole",
            "circle",
            None,
            drill=diameter,
        )
    ]
    return footprint


def build_board(spec: Mapping[str, Any], circuit: Mapping[str, Any]) -> Board:
    board = Board.create_new()
    board.version = "20221018"
    board.generator = "vibe_device"
    board.general.thickness = float(spec["pcb"]["size_mm"][2])
    board.titleBlock = TitleBlock(
        title="Temperature Display Controller - USB 5V Only",
        revision=str(spec["project"]["revision"]),
        comments={1: "SHT31 + SSD1306 I2C shared bus", 2: "Verify module pin order"},
    )
    board.properties = {
        "SourceSpec": "spec/temp_display.yaml",
        "SafetyBoundary": "USB-C 5V SELV only; no mains connection",
    }
    board.nets, pin_nets, nets = build_netlist(circuit)

    board.footprints = [
        xiao_footprint(pin_nets),
        header_1x04("U2", pin_nets),
        header_1x04("U3", pin_nets),
        chip_2pad("C1", "100nF", "C_0603_1608Metric", pin_nets),
        chip_2pad("R1", "2.2k", "R_0603_1608Metric", pin_nets),
        chip_2pad("R2", "2.2k", "R_0603_1608Metric", pin_nets),
    ]
    holes = spec["pcb"]["mounting_holes"]
    board.footprints.extend(
        mounting_hole(index, center, float(holes["diameter_mm"]))
        for index, center in enumerate(holes["centers_mm"], start=1)
    )

    width, height, _ = map(float, spec["pcb"]["size_mm"])
    corners = [(0.0, 0.0), (width, 0.0), (width, height), (0.0, height)]
    board.graphicItems = [
        *[
            board_line(index, start, end)
            for index, (start, end) in enumerate(zip(corners, corners[1:] + corners[:1]), start=1)
        ],
        GrText(
            text="USB 5V ONLY / I2C 3.3V",
            position=Position(X=25.0, Y=6.0),
            layer="F.SilkS",
            effects=text_effects(1.0),
            tstamp=stamp("board-text", "safety"),
        ),
    ]
    
    validate_connectivity(board, circuit)
    return board


def write_footprint_library(board: Board) -> None:
    FOOTPRINT_LIBRARY_PATH.mkdir(parents=True, exist_ok=True)
    
    # 注：温湿度显示器与声控灯共享 VoiceLamp.pretty 库，不清空已有 footprint
    for footprint in board.footprints:
        library_footprint = copy.deepcopy(footprint)
        footprint_name = library_footprint.libId.rsplit(":", maxsplit=1)[-1]
        library_footprint.libId = footprint_name
        library_footprint.position = None
        library_footprint.tstamp = None
        for item in library_footprint.graphicItems:
            if isinstance(item, FpText) and item.type == "reference":
                item.text = "REF**"
            elif isinstance(item, FpText) and item.type == "value":
                item.text = footprint_name
        
        footprint_path = FOOTPRINT_LIBRARY_PATH / f"{footprint_name}.kicad_mod"
        # 避免覆盖已有 footprint（XIAO/MountingHole 已由 voice_lamp 生成）
        if not footprint_path.exists() or footprint_name in {"PinHeader_1x04_P2.54mm_Vertical"}:
            library_footprint.to_file(
                str(footprint_path),
                encoding="utf-8",
            )


def extract_simplified_geometry(board: Board, spec: dict[str, Any]) -> dict[str, Any]:
    # 简化版几何导出（仅板框、孔位、元件放置，无接口标记）
    width, height, thickness = spec["pcb"]["size_mm"]
    placements = {}
    for footprint in board.footprints:
        reference = next(
            (item.text for item in footprint.graphicItems if isinstance(item, FpText) and item.type == "reference"),
            "",
        )
        value = next(
            (item.text for item in footprint.graphicItems if isinstance(item, FpText) and item.type == "value"),
            "",
        )
        if reference and footprint.position:
            placements[reference] = {
                "center_mm": [round(footprint.position.X, 4), round(footprint.position.Y, 4)],
                "rotation_deg": float(footprint.position.angle or 0.0),
                "side": "top" if footprint.layer == "F.Cu" else "bottom",
                "value": value,
            }
    return {
        "schema_version": 1,
        "source": str(BOARD_PATH.relative_to(ROOT)).replace("\\", "/"),
        "board": {
            "bounds_mm": [0.0, 0.0, float(width), float(height)],
            "size_mm": [float(width), float(height), float(thickness)],
        },
        "placements": dict(sorted(placements.items())),
    }


def generate_board() -> dict[str, Any]:
    spec, circuit = load_inputs()
    board = build_board(spec, circuit)
    write_footprint_library(board)
    BOARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    board.to_file(str(BOARD_PATH), encoding="utf-8")

    parsed = Board.from_file(str(BOARD_PATH), encoding="utf-8")
    validate_connectivity(parsed, circuit)

    geometry = extract_simplified_geometry(parsed, spec)
    return {
        "board": str(BOARD_PATH.relative_to(ROOT)).replace("\\", "/"),
        "footprints": len(parsed.footprints),
        "nets": len(parsed.nets) - 1,
        "geometry": geometry,
    }


if __name__ == "__main__":
    print(json.dumps(generate_board(), ensure_ascii=False))