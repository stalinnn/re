from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from skidl import Circuit, KICAD10, Net, Part, POWER, lib_search_paths, set_default_tool
from skidl.logger import erc_logger

ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = ROOT / "spec" / "voice_lamp.yaml"
SYMBOL_DIR = ROOT / "hardware" / "libraries" / "symbols"
XIAO_SYMBOL_LIBRARY = SYMBOL_DIR / "Seeed_Studio_XIAO_Series.kicad_sym"
POWER_SYMBOL_LIBRARY = SYMBOL_DIR / "power.kicad_sym"
OUTPUT_DIR = ROOT / "hardware" / "generated"
KICAD_DIR = ROOT / "hardware" / "kicad"


def load_spec() -> dict[str, Any]:
    with SPEC_PATH.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def make_part(library: str, name: str, **attributes: Any) -> Part:
    attributes.setdefault("tag", attributes.get("ref"))
    symbol_path = SYMBOL_DIR / f"{library}.kicad_symdir" / f"{name}.kicad_sym"
    return Part(str(symbol_path), name, tool=KICAD10, **attributes)


def build_circuit(spec: dict[str, Any]) -> Circuit:
    set_default_tool(KICAD10)
    symbol_search_path = str(SYMBOL_DIR)
    if symbol_search_path not in lib_search_paths[KICAD10]:
        lib_search_paths[KICAD10].insert(0, symbol_search_path)
    circuit = Circuit(name=spec["project"]["name"])

    with circuit:
        raw_5v = Net("+5V_USB")
        fused_5v = Net("+5V_FUSED")
        supply_3v3 = Net("+3V3")
        ground = Net("GND")
        microphone = Net(spec["controller"]["pins"]["microphone_adc"]["net"])
        lamp_gate = Net(spec["controller"]["pins"]["lamp_pwm"]["net"])
        mosfet_gate = Net("MOSFET_GATE")
        led_negative = Net("LED_NEG")
        for power_net in (raw_5v, fused_5v, supply_3v3, ground):
            power_net.drive = POWER

        u1 = Part(
            str(XIAO_SYMBOL_LIBRARY),
            "XIAO-ESP32-C3-SMD",
            tool=KICAD10,
            ref="U1",
            tag="U1",
            value="Seeed XIAO ESP32-C3",
            footprint="VoiceLamp:XIAO-ESP32-C3-DIP",
            description="USB-C powered controller module on socket headers",
        )
        u2 = make_part(
            "Connector_Generic",
            "Conn_01x05",
            ref="U2",
            ref_prefix="U",
            value="MAX9814 interface: VDD GND OUT GAIN AR",
            footprint="VoiceLamp:MAX9814_Header_1x05_P2.54mm",
            description="Signal-named interface; verify physical pin order on purchased module",
        )
        j1 = make_part(
            "Connector_Generic",
            "Conn_01x02",
            ref="J1",
            value="5V LED OUT <=300mA",
            footprint="VoiceLamp:JST_XH_1x02_P2.50mm_Horizontal",
        )
        q1 = make_part(
            "Transistor_FET",
            "Q_NMOS_GSD",
            ref="Q1",
            value=spec["lamp_output"]["driver"]["mosfet"],
            footprint="VoiceLamp:SOT-23_GSD",
        )
        r1 = make_part(
            "Device",
            "R",
            ref="R1",
            value=f'{spec["lamp_output"]["driver"]["gate_resistor_ohm"]}R',
            footprint="VoiceLamp:R_0603_1608Metric",
        )
        r2 = make_part(
            "Device",
            "R",
            ref="R2",
            value="100k",
            footprint="VoiceLamp:R_0603_1608Metric",
        )
        c1 = make_part(
            "Device",
            "C_Polarized",
            ref="C1",
            value="47uF 10V",
            footprint="VoiceLamp:C_Radial_D5.0mm_P2.00mm",
        )
        c2 = make_part(
            "Device",
            "C",
            ref="C2",
            value="100nF",
            footprint="VoiceLamp:C_0603_1608Metric",
        )
        f1 = make_part(
            "Device",
            "Polyfuse",
            ref="F1",
            value="PTC 0.35A hold",
            footprint="VoiceLamp:Fuse_1206_3216Metric",
        )
        microphone += u1["D1"], u2[3]
        lamp_gate += u1["D6"], r1[1]
        mosfet_gate += r1[2], r2[1], q1["G"]
        led_negative += j1[2], q1["D"]
        supply_3v3 += u1["3V3_OUT"], u2[1], c2[1]
        raw_5v += u1["VBUS"], f1[1]
        fused_5v += f1[2], j1[1], c1[1]
        ground += u1.p[13], u2[2], q1["S"], r2[2], c1[2], c2[2]

        circuit.NC += u1.p[1, 3, 4, 5, 6, 8, 9, 10, 11, 15, 16, 17, 18, 19, 20, 21, 22]
        circuit.NC += u2.p[4, 5]
        for net in (
            raw_5v,
            fused_5v,
            supply_3v3,
            ground,
            microphone,
            lamp_gate,
            mosfet_gate,
            led_negative,
        ):
            net.stub = True

    return circuit


def circuit_manifest(circuit: Circuit) -> dict[str, Any]:
    parts = [
        {
            "ref": part.ref,
            "value": str(part.value),
            "footprint": part.footprint,
            "description": getattr(part, "description", ""),
        }
        for part in sorted(circuit.parts, key=lambda item: item.ref)
        if not str(part.ref).startswith("#")
    ]
    nets = {
        net.name: [
            {"ref": pin.part.ref, "pin": str(pin.num), "name": pin.name}
            for pin in sorted(net.pins, key=lambda item: (item.part.ref, str(item.num)))
            if not str(pin.part.ref).startswith("#")
        ]
        for net in sorted(circuit.nets, key=lambda item: item.name)
        if net.name != "__NOCONNECT"
    }
    return {"parts": parts, "nets": nets}


def add_schematic_power_flags(circuit: Circuit) -> None:
    nets_by_name = {net.name: net for net in circuit.get_nets()}
    with circuit:
        pwr_3v3 = Part(
            str(POWER_SYMBOL_LIBRARY),
            "PWR_FLAG",
            tool=KICAD10,
            ref="#FLG01",
            tag="PWR_FLAG_3V3",
        )
        pwr_gnd = Part(
            str(POWER_SYMBOL_LIBRARY),
            "PWR_FLAG",
            tool=KICAD10,
            ref="#FLG02",
            tag="PWR_FLAG_GND",
        )
        nets_by_name["+3V3"] += pwr_3v3[1]
        nets_by_name["GND"] += pwr_gnd[1]


def _portable_library_id(library_id: str) -> str:
    library_path_text, separator, symbol_name = library_id.rpartition(":")
    if not separator or not re.match(r"^[A-Za-z]:[\\/]", library_path_text):
        return library_id

    library_path = PurePosixPath(library_path_text.replace("\\", "/"))
    if library_path.parent.name.endswith(".kicad_symdir"):
        library_name = library_path.parent.name.removesuffix(".kicad_symdir")
    else:
        library_name = library_path.stem
    return f"{library_name}:{symbol_name}"


def normalize_schematic_library_ids(schematic_path: Path) -> None:
    schematic = schematic_path.read_text(encoding="utf-8")
    normalized = re.sub(
        r'(?P<prefix>\((?:symbol|lib_id) ")(?P<library_id>[A-Za-z]:[^"\r\n]+)(?P<suffix>")',
        lambda match: (
            f'{match.group("prefix")}'
            f'{_portable_library_id(match.group("library_id"))}'
            f'{match.group("suffix")}'
        ),
        schematic,
    )
    schematic_path.write_text(normalized, encoding="utf-8")


def generate_outputs() -> dict[str, int | str]:
    spec = load_spec()
    circuit = build_circuit(spec)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    KICAD_DIR.mkdir(parents=True, exist_ok=True)

    circuit.ERC()
    erc_summary: dict[str, int | str] = {
        "engine": "SKiDL",
        "errors": erc_logger.error.count,
        "warnings": erc_logger.warning.count,
        "status": "pass" if erc_logger.error.count == 0 else "fail",
    }
    (OUTPUT_DIR / "skidl_erc.json").write_text(
        json.dumps(erc_summary, indent=2) + "\n", encoding="utf-8"
    )
    if erc_logger.error.count:
        raise RuntimeError(f"SKiDL ERC failed: {erc_summary}")

    circuit.generate_netlist(
        file_=str(OUTPUT_DIR / "voice_lamp.net"),
        tool=KICAD10,
        do_backup=False,
    )
    (OUTPUT_DIR / "circuit.json").write_text(
        json.dumps(circuit_manifest(circuit), indent=2) + "\n", encoding="utf-8"
    )
    add_schematic_power_flags(circuit)
    circuit.generate_schematic(
        tool=KICAD10,
        filepath=str(KICAD_DIR),
        top_name="voice_lamp",
        title="Voice Lamp Controller Rev A - USB 5V Only",
        flatness=1.0,
        auto_stub=True,
        auto_stub_fanout=4,
        label_clearance=True,
    )
    normalize_schematic_library_ids(KICAD_DIR / "voice_lamp.kicad_sch")
    return erc_summary


if __name__ == "__main__":
    print(json.dumps(generate_outputs()))