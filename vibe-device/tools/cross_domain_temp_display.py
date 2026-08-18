from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping

import yaml

ROOT = Path(__file__).resolve().parents[1]

SPEC_PATH = ROOT / "spec" / "temp_display.yaml"
FIRMWARE_CONTRACT_PATH = ROOT / "generated" / "contracts" / "temp_display_firmware.json"
FIRMWARE_HEADER_PATH = ROOT / "firmware" / "include" / "temp_display_contract.hpp"
CIRCUIT_PATH = ROOT / "hardware" / "generated" / "temp_display_circuit.json"

PIN_CONSTANTS = {
    "i2c_sda_gpio": "i2c_sda_gpio",
    "i2c_scl_gpio": "i2c_scl_gpio",
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def parse_firmware_constants(path: Path = FIRMWARE_HEADER_PATH) -> dict[str, int]:
    source = path.read_text(encoding="utf-8")
    constants: dict[str, int] = {}
    for contract_key, constant_name in PIN_CONSTANTS.items():
        match = re.search(rf"\b{re.escape(constant_name)}\s*=\s*(\d+)\s*;", source)
        if match is None:
            raise ValueError(f"firmware header is missing {constant_name}")
        constants[contract_key] = int(match.group(1))
    return constants


def pin_is_on_net(circuit: Mapping[str, Any], net: str, ref: str, pin_name: str) -> bool:
    return any(
        endpoint.get("ref") == ref and endpoint.get("name") == pin_name
        for endpoint in circuit.get("nets", {}).get(net, [])
    )


def validate_cross_domain(
    spec: Mapping[str, Any],
    firmware: Mapping[str, Any],
    firmware_constants: Mapping[str, int],
    circuit: Mapping[str, Any],
) -> list[str]:
    errors: list[str] = []
    pins = spec["controller"]["pins"]

    # 验证固件 GPIO 定义与规格一致
    for role_key in ("i2c_sda", "i2c_scl"):
        gpio_key = f"{role_key}_gpio"
        expected_gpio = pins[role_key]["gpio"]
        if firmware.get(gpio_key) != expected_gpio:
            errors.append(f"firmware {gpio_key} does not match specification")
        if firmware_constants.get(gpio_key) != expected_gpio:
            errors.append(f"compiled firmware constant {gpio_key} does not match specification")

    # 验证固件网络名与规格一致，以及 PCB 连接正确
    for role_key in ("i2c_sda", "i2c_scl"):
        net_key = f"{role_key}_net"
        expected_net = pins[role_key]["net"]
        expected_pin = pins[role_key]["xiao_pin"]
        if firmware.get(net_key) != expected_net:
            errors.append(f"firmware {net_key} does not match specification")
        if not pin_is_on_net(circuit, expected_net, "U1", expected_pin):
            errors.append(f"PCB net {expected_net} is not connected to U1 {expected_pin}")

    # 验证 I2C 总线拓扑：传感器和显示器共享 SDA/SCL
    i2c_sda_net = pins["i2c_sda"]["net"]
    i2c_scl_net = pins["i2c_scl"]["net"]
    
    # 检查传感器连接（U2: 1=VCC 2=GND 3=SDA 4=SCL）
    sensor_endpoints = circuit.get("nets", {})
    if not any(e.get("ref") == "U2" and e.get("pin") == "3" for e in sensor_endpoints.get(i2c_sda_net, [])):
        errors.append(f"sensor U2 pin 3 (SDA) not connected to {i2c_sda_net}")
    if not any(e.get("ref") == "U2" and e.get("pin") == "4" for e in sensor_endpoints.get(i2c_scl_net, [])):
        errors.append(f"sensor U2 pin 4 (SCL) not connected to {i2c_scl_net}")
    
    # 检查显示器连接（U3: 1=GND 2=VCC 3=SCL 4=SDA）
    if not any(e.get("ref") == "U3" and e.get("pin") == "4" for e in sensor_endpoints.get(i2c_sda_net, [])):
        errors.append(f"display U3 pin 4 (SDA) not connected to {i2c_sda_net}")
    if not any(e.get("ref") == "U3" and e.get("pin") == "3" for e in sensor_endpoints.get(i2c_scl_net, [])):
        errors.append(f"display U3 pin 3 (SCL) not connected to {i2c_scl_net}")
    
    # 检查上拉电阻连接（R1/R2）
    if not any(e.get("ref") == "R1" and e.get("pin") == "1" for e in sensor_endpoints.get(i2c_sda_net, [])):
        errors.append(f"I2C SDA pull-up R1 not connected to {i2c_sda_net}")
    if not any(e.get("ref") == "R2" and e.get("pin") == "1" for e in sensor_endpoints.get(i2c_scl_net, [])):
        errors.append(f"I2C SCL pull-up R2 not connected to {i2c_scl_net}")

    return errors


def validate_files() -> dict[str, Any]:
    spec = load_yaml(SPEC_PATH)
    firmware = load_json(FIRMWARE_CONTRACT_PATH)
    firmware_constants = parse_firmware_constants()
    circuit = load_json(CIRCUIT_PATH)
    
    errors = validate_cross_domain(spec, firmware, firmware_constants, circuit)
    if errors:
        raise ValueError("cross-domain validation failed:\n- " + "\n- ".join(errors))
    
    return {
        "status": "pass",
        "firmware_gpio": {
            "i2c_sda": firmware["i2c_sda_gpio"],
            "i2c_scl": firmware["i2c_scl_gpio"],
        },
        "circuit": str(CIRCUIT_PATH.relative_to(ROOT)).replace("\\", "/"),
        "verified_chains": [
            "spec GPIO → firmware contract → compiled constants",
            "spec nets → circuit connectivity → I2C bus topology",
            "sensor/display shared I2C + pull-up resistors",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(validate_files(), ensure_ascii=False))