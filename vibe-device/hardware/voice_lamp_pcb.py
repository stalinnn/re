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
SPEC_PATH = ROOT / "spec" / "voice_lamp.yaml"
CIRCUIT_PATH = ROOT / "hardware" / "generated" / "circuit.json"
BOARD_PATH = ROOT / "hardware" / "kicad" / "voice_lamp.kicad_pcb"
FOOTPRINT_LIBRARY_PATH = ROOT / "hardware" / "libraries" / "footprints" / "VoiceLamp.pretty"

LAYOUT: Mapping[str, tuple[float, float, float]] = {
    "U1": (25.0, 10.5, 0.0),
    "U2": (11.0, 29.0, 180.0),
    "J1": (44.0, 30.0, 0.0),
    "Q1": (34.0, 33.5, 0.0),
    "R1": (21.0, 25.5, 0.0),
    "R2": (27.5, 31.0, 0.0),
    "C1": (35.5, 27.0, 0.0),
    "C2": (25.0, 21.5, 0.0),
    "F1": (37.5, 22.0, 0.0),
}


def stamp(kind: str, key: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"vibe-device/voice-lamp/{kind}/{key}"))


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


def add_marker(footprint: Footprint, ref: str, text: str, position: tuple[float, float]) -> None:
    footprint.graphicItems.append(
        footprint_text(ref, "user", text, position, "F.Fab", hidden=True, size=0.6)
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
        (-10.6, -9.1, 10.7, 9.1),
        (-10.5, -8.9, 10.6, 8.9),
    )
    pin_names = {
        "1": "D0",
        "2": "D1/GPIO3/ADC1",
        "3": "D2",
        "4": "D3",
        "5": "D4",
        "6": "D5",
        "7": "D6/GPIO21/PWM",
        "8": "D7",
        "9": "D8",
        "10": "D9",
        "11": "D10",
        "12": "3V3_OUT",
        "13": "GND",
        "14": "VBUS_5V",
    }
    positions = {
        **{str(pin): (7.62 - (pin - 1) * 2.54, -7.62) for pin in range(1, 8)},
        **{str(pin): (-7.62 + (pin - 8) * 2.54, 7.62) for pin in range(8, 15)},
    }
    footprint.pads = [
        make_pad(
            ref,
            number,
            positions[number],
            (1.8, 1.8),
            "thru_hole",
            "rect" if number == "1" else "circle",
            pin_nets.get((ref, number)),
            drill=0.9,
            pin_function=pin_names[number],
        )
        for number in map(str, range(1, 15))
    ]
    add_marker(footprint, ref, "MECH_USB_CUTOUT_SIDE_X_POS", (12.05, 0.0))
    return footprint


def header_1x05(pin_nets: Mapping[tuple[str, str], Net]) -> Footprint:
    ref = "U2"
    footprint = base_footprint(
        ref,
        "MAX9814 interface: VDD GND OUT GAIN AR",
        "MAX9814_Header_1x05_P2.54mm",
        "through_hole",
        (-6.35, -1.4, 6.35, 1.4),
        (-6.2, -1.25, 6.2, 1.25),
    )
    functions = {"1": "VDD", "2": "GND", "3": "OUT", "4": "GAIN", "5": "AR"}
    footprint.pads = [
        make_pad(
            ref,
            number,
            ((int(number) - 3) * 2.54, 0.0),
            (1.8, 1.8),
            "thru_hole",
            "rect" if number == "1" else "circle",
            pin_nets.get((ref, number)),
            drill=1.0,
            pin_function=functions[number],
        )
        for number in map(str, range(1, 6))
    ]
    add_marker(footprint, ref, "MECH_MIC_OPENING_TOP", (-2.0, -4.0))
    return footprint


def connector_1x02(pin_nets: Mapping[tuple[str, str], Net]) -> Footprint:
    ref = "J1"
    footprint = base_footprint(
        ref,
        "5V LED OUT <=300mA",
        "JST_XH_1x02_P2.50mm_Horizontal",
        "through_hole",
        (-4.25, -5.5, 4.25, 5.5),
        (-3.75, -5.0, 3.75, 5.0),
    )
    functions = {"1": "+5V_FUSED", "2": "LED_NEG"}
    footprint.pads = [
        make_pad(
            ref,
            number,
            (-1.25 + (int(number) - 1) * 2.5, 0.0),
            (2.2, 2.2),
            "thru_hole",
            "rect" if number == "1" else "circle",
            pin_nets[(ref, number)],
            drill=1.0,
            pin_function=functions[number],
        )
        for number in ("1", "2")
    ]
    add_marker(footprint, ref, "MECH_LED_CABLE_EXIT_SIDE_Y_POS", (0.0, 5.0))
    return footprint


def chip_2pad(
    ref: str,
    value: str,
    name: str,
    pin_nets: Mapping[tuple[str, str], Net],
    *,
    pad_spacing: float = 2.1,
    pad_size: tuple[float, float] = (1.0, 0.9),
    courtyard: tuple[float, float, float, float] = (-2.15, -1.3, 2.15, 1.3),
    fabrication: tuple[float, float, float, float] = (-0.8, -0.45, 0.8, 0.45),
) -> Footprint:
    footprint = base_footprint(ref, value, name, "smd", courtyard, fabrication)
    footprint.pads = [
        make_pad(
            ref,
            number,
            ((-1.0 if number == "1" else 1.0) * pad_spacing / 2, 0.0),
            pad_size,
            "smd",
            "roundrect",
            pin_nets[(ref, number)],
        )
        for number in ("1", "2")
    ]
    return footprint


def radial_capacitor(pin_nets: Mapping[tuple[str, str], Net]) -> Footprint:
    ref = "C1"
    footprint = base_footprint(
        ref,
        "47uF 10V",
        "C_Radial_D5.0mm_P2.00mm",
        "through_hole",
        (-3.25, -3.25, 3.25, 3.25),
        (-2.5, -2.5, 2.5, 2.5),
    )
    footprint.pads = [
        make_pad(
            ref,
            number,
            (-1.0 if number == "1" else 1.0, 0.0),
            (1.8, 1.8),
            "thru_hole",
            "rect" if number == "1" else "circle",
            pin_nets[(ref, number)],
            drill=0.8,
            pin_function="+" if number == "1" else "-",
        )
        for number in ("1", "2")
    ]
    return footprint


def sot23(pin_nets: Mapping[tuple[str, str], Net]) -> Footprint:
    ref = "Q1"
    footprint = base_footprint(
        ref,
        "AO3400A",
        "SOT-23_GSD",
        "smd",
        (-1.8, -2.2, 1.8, 2.2),
        (-1.5, -1.45, 1.5, 1.45),
    )
    positions = {"1": (-1.0, -0.95), "2": (-1.0, 0.95), "3": (1.0, 0.0)}
    functions = {"1": "G", "2": "S", "3": "D"}
    footprint.pads = [
        make_pad(
            ref,
            number,
            positions[number],
            (1.1, 1.0),
            "smd",
            "roundrect",
            pin_nets[(ref, number)],
            pin_function=functions[number],
        )
        for number in ("1", "2", "3")
    ]
    return footprint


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
        footprint_text(ref, "reference", ref, (0.0, -2.7), "F.SilkS", hidden=True),
        footprint_text(
            ref,
            "value",
            "MountingHole_3.2mm",
            (0.0, 0.0),
            "F.Fab",
            hidden=True,
        ),
        *rectangle_lines(ref, "F.CrtYd", (-radius - 0.5, -radius - 0.5, radius + 0.5, radius + 0.5), 0.05),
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


def board_line(index: int, start: tuple[float, float], end: tuple[float, float]) -> GrLine:
    return GrLine(
        start=Position(X=start[0], Y=start[1]),
        end=Position(X=end[0], Y=end[1]),
        layer="Edge.Cuts",
        width=0.05,
        tstamp=stamp("board-edge", str(index)),
    )


def track(
    net: Net,
    key: str,
    points: Iterable[tuple[float, float]],
    *,
    layer: str,
    width: float,
) -> list[Segment]:
    point_list = list(points)
    return [
        Segment(
            start=Position(X=start[0], Y=start[1]),
            end=Position(X=end[0], Y=end[1]),
            width=width,
            layer=layer,
            net=net.number,
            tstamp=stamp("track", f"{key}/{index}"),
        )
        for index, (start, end) in enumerate(zip(point_list, point_list[1:]), start=1)
        if start != end
    ]


def board_via(net: Net, key: str, position: tuple[float, float]) -> Via:
    return Via(
        position=Position(X=position[0], Y=position[1]),
        size=0.9,
        drill=0.4,
        layers=["F.Cu", "B.Cu"],
        net=net.number,
        tstamp=stamp("via", key),
    )


def route_board(board: Board, nets: Mapping[str, Net]) -> None:
    routes = [
        ("+5V_USB", "raw-5v", [(32.62, 18.12), (35.9, 18.12), (35.9, 22.0)], "F.Cu", 0.8),
        ("+5V_FUSED", "fused-main", [(39.1, 22.0), (42.75, 22.0), (42.75, 30.0)], "F.Cu", 0.8),
        ("+5V_FUSED", "fused-cap", [(39.1, 22.0), (39.1, 24.0), (34.5, 24.0), (34.5, 27.0)], "F.Cu", 0.8),
        ("LED_NEG", "led-negative", [(35.0, 33.5), (45.25, 33.5), (45.25, 30.0)], "F.Cu", 0.8),
        ("+3V3", "3v3-local", [(27.54, 18.12), (27.54, 20.0), (23.95, 20.0), (23.95, 22.8)], "F.Cu", 0.4),
        ("+3V3", "3v3-c2", [(23.95, 22.8), (23.95, 21.5)], "F.Cu", 0.4),
        ("+3V3", "3v3-microphone", [(23.95, 22.8), (20.0, 22.8), (20.0, 27.5), (16.08, 27.5), (16.08, 29.0)], "B.Cu", 0.4),
        ("MIC_OUT", "microphone-signal", [(30.08, 2.88), (30.08, 5.0), (11.0, 5.0), (11.0, 29.0)], "B.Cu", 0.3),
        ("LED_GATE", "pwm-gate", [(17.38, 2.88), (15.0, 2.88), (15.0, 21.0), (18.5, 21.0), (18.5, 25.5), (19.95, 25.5)], "F.Cu", 0.3),
        ("MOSFET_GATE", "gate-r1-r2", [(22.05, 25.5), (24.0, 25.5), (24.0, 31.0), (26.45, 31.0)], "F.Cu", 0.3),
        ("MOSFET_GATE", "gate-q1", [(26.45, 31.0), (26.45, 33.0), (30.0, 33.0), (30.0, 32.55), (33.0, 32.55)], "F.Cu", 0.3),
        ("GND", "ground-c2", [(30.08, 18.12), (30.08, 21.5), (26.05, 21.5), (26.05, 22.8)], "B.Cu", 0.6),
        ("GND", "ground-c2-pad", [(26.05, 21.5), (26.05, 22.8)], "F.Cu", 0.4),
        ("GND", "ground-c1", [(30.08, 21.5), (30.08, 23.5), (40.0, 23.5), (40.0, 27.0), (36.5, 27.0)], "B.Cu", 0.6),
        ("GND", "ground-microphone", [(30.08, 21.5), (31.0, 21.5), (31.0, 29.5), (31.0, 34.45), (31.0, 36.0), (13.54, 36.0), (13.54, 29.0)], "B.Cu", 0.6),
        ("GND", "ground-r2", [(28.55, 31.0), (28.55, 29.5)], "F.Cu", 0.4),
        ("GND", "ground-r2-return", [(28.55, 29.5), (31.0, 29.5)], "B.Cu", 0.6),
        ("GND", "ground-q1", [(33.0, 34.45), (31.5, 34.45)], "F.Cu", 0.6),
        ("GND", "ground-q1-return", [(31.5, 34.45), (31.0, 34.45)], "B.Cu", 0.6),
    ]
    for net_name, key, points, layer, width in routes:
        board.traceItems.extend(track(nets[net_name], key, points, layer=layer, width=width))

    board.traceItems.extend(
        [
            board_via(nets["+3V3"], "3v3-c2", (23.95, 22.8)),
            board_via(nets["GND"], "ground-c2", (26.05, 22.8)),
            board_via(nets["GND"], "ground-r2", (28.55, 29.5)),
            board_via(nets["GND"], "ground-q1", (31.5, 34.45)),
        ]
    )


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


def footprint_reference(footprint: Footprint) -> str:
    return next(
        (
            item.text
            for item in footprint.graphicItems
            if isinstance(item, FpText) and item.type == "reference"
        ),
        "",
    )


def pad_center(footprint: Footprint, pad: Pad) -> tuple[float, float]:
    if footprint.position is None:
        raise ValueError(f"footprint {footprint_reference(footprint)} has no position")
    angle = math.radians(float(footprint.position.angle or 0.0))
    x = footprint.position.X + pad.position.X * math.cos(angle) - pad.position.Y * math.sin(angle)
    y = footprint.position.Y + pad.position.X * math.sin(angle) + pad.position.Y * math.cos(angle)
    return round(x, 4), round(y, 4)


def validate_routing(board: Board) -> None:
    parents: dict[tuple[int, str, float, float], tuple[int, str, float, float]] = {}

    def node(net_number: int, layer: str, position: tuple[float, float]) -> tuple[int, str, float, float]:
        item = (net_number, layer, round(position[0], 4), round(position[1], 4))
        parents.setdefault(item, item)
        return item

    def find(item: tuple[int, str, float, float]) -> tuple[int, str, float, float]:
        parent = parents[item]
        if parent != item:
            parents[item] = find(parent)
        return parents[item]

    def union(
        first: tuple[int, str, float, float],
        second: tuple[int, str, float, float],
    ) -> None:
        first_root = find(first)
        second_root = find(second)
        if first_root != second_root:
            parents[second_root] = first_root

    for item in board.traceItems:
        if isinstance(item, Segment):
            union(
                node(item.net, item.layer, (item.start.X, item.start.Y)),
                node(item.net, item.layer, (item.end.X, item.end.Y)),
            )
        elif isinstance(item, Via):
            via_nodes = [node(item.net, layer, (item.position.X, item.position.Y)) for layer in item.layers]
            for via_node in via_nodes[1:]:
                union(via_nodes[0], via_node)

    pad_nodes: dict[str, list[tuple[str, str, tuple[int, str, float, float]]]] = {}
    for footprint in board.footprints:
        reference = footprint_reference(footprint)
        for pad in footprint.pads:
            if pad.net is None:
                continue
            center = pad_center(footprint, pad)
            layers = [footprint.layer] if pad.type == "smd" else ["F.Cu", "B.Cu"]
            current_nodes = [node(pad.net.number, layer, center) for layer in layers]
            for current_node in current_nodes[1:]:
                union(current_nodes[0], current_node)
            pad_nodes.setdefault(pad.net.name, []).append((reference, str(pad.number), current_nodes[0]))

    disconnected: dict[str, list[list[str]]] = {}
    for net_name, pads in pad_nodes.items():
        components: dict[tuple[int, str, float, float], list[str]] = {}
        for reference, number, pad_node in pads:
            components.setdefault(find(pad_node), []).append(f"{reference}.{number}")
        if len(components) > 1:
            disconnected[net_name] = list(components.values())
    if disconnected:
        raise ValueError(
            "PCB contains unrouted pad groups:\n" + json.dumps(disconnected, indent=2)
        )


def build_board(spec: Mapping[str, Any], circuit: Mapping[str, Any]) -> Board:
    board = Board.create_new()
    board.version = "20221018"
    board.generator = "vibe_device"
    board.general.thickness = float(spec["pcb"]["size_mm"][2])
    board.titleBlock = TitleBlock(
        title="Voice Lamp Controller - USB 5V Only",
        revision=str(spec["project"]["revision"]),
        comments={1: "LED load <=300mA", 2: "MAX9814 signal header; verify module pin order"},
    )
    board.properties = {
        "SourceSpec": "spec/voice_lamp.yaml",
        "SafetyBoundary": "USB-C 5V SELV only; no mains connection",
    }
    board.nets, pin_nets, nets = build_netlist(circuit)

    board.footprints = [
        xiao_footprint(pin_nets),
        header_1x05(pin_nets),
        connector_1x02(pin_nets),
        sot23(pin_nets),
        chip_2pad("R1", "100R", "R_0603_1608Metric", pin_nets),
        chip_2pad("R2", "100k", "R_0603_1608Metric", pin_nets),
        radial_capacitor(pin_nets),
        chip_2pad("C2", "100nF", "C_0603_1608Metric", pin_nets),
        chip_2pad(
            "F1",
            "PTC 0.35A hold",
            "Fuse_1206_3216Metric",
            pin_nets,
            pad_spacing=3.2,
            pad_size=(1.4, 1.6),
            courtyard=(-2.3, -1.3, 2.3, 1.3),
            fabrication=(-1.6, -0.8, 1.6, 0.8),
        ),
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
            text="USB 5V ONLY / LED <=300mA",
            position=Position(X=25.0, Y=39.0),
            layer="F.SilkS",
            effects=text_effects(1.0),
            tstamp=stamp("board-text", "safety"),
        ),
    ]
    route_board(board, nets)
    validate_connectivity(board, circuit)
    validate_routing(board)
    return board


def write_footprint_library(board: Board) -> None:
    FOOTPRINT_LIBRARY_PATH.mkdir(parents=True, exist_ok=True)
    for stale_path in FOOTPRINT_LIBRARY_PATH.glob("*.kicad_mod"):
        stale_path.unlink()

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
        library_footprint.to_file(
            str(FOOTPRINT_LIBRARY_PATH / f"{footprint_name}.kicad_mod"),
            encoding="utf-8",
        )


def generate_board() -> dict[str, Any]:
    spec, circuit = load_inputs()
    board = build_board(spec, circuit)
    write_footprint_library(board)
    BOARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    board.to_file(str(BOARD_PATH), encoding="utf-8")

    parsed = Board.from_file(str(BOARD_PATH), encoding="utf-8")
    validate_connectivity(parsed, circuit)
    validate_routing(parsed)

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tools.pcb_geometry import write_geometry_contracts

    geometry = write_geometry_contracts(BOARD_PATH, SPEC_PATH)
    return {
        "board": str(BOARD_PATH.relative_to(ROOT)).replace("\\", "/"),
        "footprints": len(parsed.footprints),
        "nets": len(parsed.nets) - 1,
        "tracks_and_vias": len(parsed.traceItems),
        "geometry": geometry,
    }


if __name__ == "__main__":
    print(json.dumps(generate_board(), ensure_ascii=False))