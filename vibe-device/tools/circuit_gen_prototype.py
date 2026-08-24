"""I2C circuit generator prototype — compare against hand-written temp_display.

Generates the same netlist structure as temp_display_circuit.py from spec only.
Goal: validate that topology rules can be extracted and generalized.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from skidl import Circuit, KICAD10, Net, Part, POWER, lib_search_paths, set_default_tool

ROOT = Path(__file__).resolve().parents[1]
SYMBOL_DIR = ROOT / "hardware" / "libraries" / "symbols"
XIAO_SYMBOL_LIBRARY = SYMBOL_DIR / "Seeed_Studio_XIAO_Series.kicad_sym"


def make_part(library: str, name: str, **attributes: Any) -> Part:
    attributes.setdefault("tag", attributes.get("ref"))
    symbol_path = SYMBOL_DIR / f"{library}.kicad_symdir" / f"{name}.kicad_sym"
    return Part(str(symbol_path), name, tool=KICAD10, **attributes)


def generate_i2c_circuit(spec: dict[str, Any]) -> Circuit:
    """Generate I2C circuit from spec — topology rules only."""
    set_default_tool(KICAD10)
    symbol_search_path = str(SYMBOL_DIR)
    if symbol_search_path not in lib_search_paths[KICAD10]:
        lib_search_paths[KICAD10].insert(0, symbol_search_path)

    circuit = Circuit(name=spec["project"]["name"])

    with circuit:
        # Power nets (standard naming)
        raw_5v = Net("+5V_USB")
        supply_3v3 = Net("+3V3")
        ground = Net("GND")
        for power_net in (raw_5v, supply_3v3, ground):
            power_net.drive = POWER

        # I2C bus nets (from controller.pins)
        pins = spec["controller"]["pins"]
        sda_net_name = pins["i2c_sda"]["net"]
        scl_net_name = pins["i2c_scl"]["net"]
        i2c_sda = Net(sda_net_name)
        i2c_scl = Net(scl_net_name)

        # U1: Controller (XIAO ESP32-C3)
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

        # Power connections
        u1["VBUS"] += raw_5v
        u1["3V3_OUT"] += supply_3v3
        u1.p[13] += ground

        # I2C pins (D4=GPIO6, D5=GPIO7 from spec)
        sda_xiao_pin = pins["i2c_sda"]["xiao_pin"]  # "D4"
        scl_xiao_pin = pins["i2c_scl"]["xiao_pin"]  # "D5"
        u1[sda_xiao_pin] += i2c_sda
        u1[scl_xiao_pin] += i2c_scl

        # I2C devices: sensor + display
        # Both have header.pins and connections dicts
        devices_on_bus = []
        part_counter = 2

        for peripheral_key in ("sensor", "display"):
            periph = spec[peripheral_key]
            header_pins = periph["header"]["pins"]
            connections = periph["connections"]

            # Create connector part (generic 1x4)
            u_part = make_part(
                "Connector_Generic",
                "Conn_01x04",
                ref=f"U{part_counter}",
                ref_prefix="U",
                value=f"{periph['module']}: {' '.join(header_pins)}",
                footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
                description=f"Signal-named interface for {peripheral_key}",
            )

            # Wire each header pin to its connection net
            # header.pins is the physical order, connections maps signal to net
            for idx, signal in enumerate(header_pins, start=1):
                net_name = connections[signal]
                if net_name == "+3V3":
                    u_part[idx] += supply_3v3
                elif net_name == "GND":
                    u_part[idx] += ground
                elif net_name == sda_net_name:
                    u_part[idx] += i2c_sda
                elif net_name == scl_net_name:
                    u_part[idx] += i2c_scl
                else:
                    raise ValueError(f"Unknown net {net_name} in {peripheral_key}.connections")

            devices_on_bus.append(u_part)
            part_counter += 1

        # I2C pullup resistors (2.2k standard for 3.3V I2C)
        r1 = make_part("Device", "R", ref="R1", value="2.2k",
                       footprint="VoiceLamp:R_0603_1608Metric")
        r2 = make_part("Device", "R", ref="R2", value="2.2k",
                       footprint="VoiceLamp:R_0603_1608Metric")
        i2c_sda += r1[1]
        i2c_scl += r2[1]
        supply_3v3 += r1[2], r2[2]

        # Decoupling cap (100nF on 3.3V rail)
        c1 = make_part("Device", "C", ref="C1", value="100nF",
                       footprint="VoiceLamp:C_0603_1608Metric")
        supply_3v3 += c1[1]
        ground += c1[2]

        # Mark unused pins NC
        circuit.NC += u1.p[1, 2, 3, 4, 7, 8, 9, 10, 11, 15, 16, 17, 18, 19, 20, 21, 22]

        # Explicit net labels (for cross-domain validation)
        for net in (raw_5v, supply_3v3, ground, i2c_sda, i2c_scl):
            net.stub = True

    return circuit


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT))

    spec_path = ROOT / "spec" / "temp_display.yaml"
    spec = yaml.safe_load(spec_path.open(encoding="utf-8"))

    circuit = generate_i2c_circuit(spec)
    print(f"Generated circuit: {len(circuit.parts)} parts, {len([n for n in circuit.nets if n.name != '__NOCONNECT'])} nets")

    # Quick manifest to compare structure
    parts_summary = [(p.ref, p.value, p.footprint) for p in sorted(circuit.parts, key=lambda x: x.ref)
                     if not str(p.ref).startswith("#")]
    for ref, val, fp in parts_summary:
        print(f"  {ref:4} {str(val):30} {fp}")
