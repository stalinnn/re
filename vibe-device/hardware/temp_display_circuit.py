from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from skidl import Circuit, KICAD10, Net, Part, POWER, lib_search_paths, set_default_tool
from skidl.logger import erc_logger

ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = ROOT / "spec" / "temp_display.yaml"
SYMBOL_DIR = ROOT / "hardware" / "libraries" / "symbols"
XIAO_SYMBOL_LIBRARY = SYMBOL_DIR / "Seeed_Studio_XIAO_Series.kicad_sym"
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
        # 电源网络
        raw_5v = Net("+5V_USB")
        supply_3v3 = Net("+3V3")
        ground = Net("GND")
        
        # I2C 总线（传感器和显示器共享）
        i2c_sda = Net(spec["controller"]["pins"]["i2c_sda"]["net"])
        i2c_scl = Net(spec["controller"]["pins"]["i2c_scl"]["net"])
        
        for power_net in (raw_5v, supply_3v3, ground):
            power_net.drive = POWER

        # U1: XIAO ESP32-C3 控制器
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
        
        # U2: SHT31 温湿度传感器接口（信号名连接，不指定物理焊盘号）
        u2 = make_part(
            "Connector_Generic",
            "Conn_01x04",
            ref="U2",
            ref_prefix="U",
            value="SHT31 breakout: VCC GND SDA SCL",
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
            description="Signal-named interface; verify physical pin order on purchased module",
        )
        
        # U3: SSD1306 OLED 显示器接口（信号名连接）
        u3 = make_part(
            "Connector_Generic",
            "Conn_01x04",
            ref="U3",
            ref_prefix="U",
            value="SSD1306 OLED: GND VCC SCL SDA",
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
            description="Signal-named interface; verify physical pin order on purchased module",
        )
        
        # 电源连接
        u1["VBUS"] += raw_5v
        u1["3V3_OUT"] += supply_3v3
        u1.p[13] += ground  # GND 焊盘号
        
        # I2C 总线连接（XIAO D4/D5 对应 GPIO 6/7）
        u1["D4"] += i2c_sda  # GPIO 6
        u1["D5"] += i2c_scl  # GPIO 7
        
        # 传感器连接（通过焊盘号，顺序：VCC GND SDA SCL）
        u2[1] += supply_3v3  # VCC
        u2[2] += ground       # GND
        u2[3] += i2c_sda      # SDA
        u2[4] += i2c_scl      # SCL
        
        # 显示器连接（通过焊盘号，顺序：GND VCC SCL SDA）
        u3[1] += ground       # GND
        u3[2] += supply_3v3   # VCC
        u3[3] += i2c_scl      # SCL
        u3[4] += i2c_sda      # SDA
        
        # I2C 上拉电阻（2.2k，标准 3.3V I2C 上拉值）
        r1 = make_part(
            "Device",
            "R",
            ref="R1",
            value="2.2k",
            footprint="VoiceLamp:R_0603_1608Metric",
        )
        r2 = make_part(
            "Device",
            "R",
            ref="R2",
            value="2.2k",
            footprint="VoiceLamp:R_0603_1608Metric",
        )
        
        # 上拉连接
        i2c_sda += r1[1]
        i2c_scl += r2[1]
        supply_3v3 += r1[2], r2[2]
        
        # 去耦电容（100nF，XIAO 3.3V 输出滤波）
        c1 = make_part(
            "Device",
            "C",
            ref="C1",
            value="100nF",
            footprint="VoiceLamp:C_0603_1608Metric",
        )
        supply_3v3 += c1[1]
        ground += c1[2]
        
        # 标记未连接引脚（焊盘 5=D4、6=D5 已用于 I2C，13=GND，14=VBUS，12=3V3_OUT）
        circuit.NC += u1.p[1, 2, 3, 4, 7, 8, 9, 10, 11, 15, 16, 17, 18, 19, 20, 21, 22]
        
        # 标记网络为显式标签（跨域验证需要）
        for net in (raw_5v, supply_3v3, ground, i2c_sda, i2c_scl):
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


def generate_outputs() -> dict[str, int | str]:
    spec = load_spec()
    circuit = build_circuit(spec)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    circuit.ERC()
    erc_summary: dict[str, int | str] = {
        "engine": "SKiDL",
        "errors": erc_logger.error.count,
        "warnings": erc_logger.warning.count,
        "status": "pass" if erc_logger.error.count == 0 else "fail",
    }
    (OUTPUT_DIR / "temp_display_skidl_erc.json").write_text(
        json.dumps(erc_summary, indent=2) + "\n", encoding="utf-8"
    )
    if erc_logger.error.count:
        raise RuntimeError(f"SKiDL ERC failed: {erc_summary}")

    circuit.generate_netlist(
        file_=str(OUTPUT_DIR / "temp_display.net"),
        tool=KICAD10,
        do_backup=False,
    )
    (OUTPUT_DIR / "temp_display_circuit.json").write_text(
        json.dumps(circuit_manifest(circuit), indent=2) + "\n", encoding="utf-8"
    )
    return erc_summary


if __name__ == "__main__":
    print(json.dumps(generate_outputs()))