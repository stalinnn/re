"""Per-device data for the shared geometry extractor.

The two extractors this replaces were line-for-line identical except for four
pieces of data: file paths, the interface-marker table, the set of interfaces a
board must carry, and which spec fields feed the enclosure contract. None of the
difference was structural, so none of it justifies a second copy of the code.

Keeping the descriptors here rather than in the extractor also preserves the
noninterference property the extractor now has: extraction reads a board file and
a descriptor, never a specification.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

ROOT = Path(__file__).resolve().parents[1]


def check_microphone_output_level(spec: Mapping[str, Any]) -> list[str]:
    """ADC cannot see more than its own supply rail."""
    mic = spec["microphone"]
    peak_v = mic["output_bias_v"] + mic["output_peak_to_peak_max_v"] / 2
    if peak_v > mic["supply_v"]:
        return ["microphone maximum output exceeds the controller ADC supply"]
    return []


def check_lamp_current_limit(spec: Mapping[str, Any]) -> list[str]:
    if spec["lamp_output"]["maximum_current_ma"] > 300:
        return ["revision A is limited to a 300 mA low-voltage LED load"]
    return []


@dataclass(frozen=True)
class Role:
    """One controller pin role, and the firmware keys that must agree with it.

    firmware_net_key is explicit because the two devices do not share a naming
    rule: the lamp uses microphone_net / lamp_net while the display uses
    i2c_sda_net / i2c_scl_net. Deriving it would silently break one of them.
    """

    key: str
    firmware_gpio_key: str
    firmware_net_key: str


@dataclass(frozen=True)
class BusMember:
    """A component pad that must sit on the net belonging to a role."""

    role_key: str
    ref: str
    pin: str
    label: str


@dataclass(frozen=True)
class SideCut:
    """A side-wall cutout (e.g., LED cable exit, USB)."""

    interface_key: str
    size_spec_key: tuple[str, ...] #width and height from spec
    wall: str  # "X+", "X-", "Y+", "Y-"
    z_reference: str = "controller_top"  # "controller_top" or "floor"


@dataclass(frozen=True)
class TopOpening:
    """A lid opening: circular or rectangular."""

    shape: str  # "circle" or "box"
    interface_key: str
    size_spec_key: tuple[str, ...]  # diameter for circle, (width, height) for box


@dataclass(frozen=True)
class VentArray:
    """An array of circular vents, positioned relative to a placement."""

    diameter_spec_key: tuple[str, ...]
    placement_ref: str
    offsets_mm: tuple[tuple[float, float], ...]  # relative to placement center


@dataclass(frozen=True)
class DeviceDescriptor:
    name: str
    board_path: Path
    spec_path: Path
    geometry_path: Path
    enclosure_contract_path: Path
    interface_markers: dict[str, tuple[str, str, list[float]]]
    required_interfaces: frozenset[str]
    enclosure_spec_fields: dict[str, tuple[str, ...]] = field(default_factory=dict)
    firmware_contract_path: Path | None = None
    pcb_contract_path: Path | None = None
    firmware_header_path: Path | None = None
    circuit_path: Path | None = None
    mechanical_report_path: Path | None = None
    roles: tuple[Role, ...] = ()
    bus_members: tuple[BusMember, ...] = ()
    side_cuts: tuple[SideCut, ...] = ()
    top_openings: tuple[TopOpening, ...] = ()
    vent_arrays: tuple[VentArray, ...] = ()
    # Names, not callables, and only because the implementations need build123d
    # geometry primitives that would make this module import mechanical.enclosure,
    # which already imports this one. Resolved in ADDITIVE_FEATURES there.
    additive_features: tuple[str, ...] = ()
    # Callables. An earlier revision held names and looked them up in a registry,
    # which bought nothing and cost type checking and IDE navigation.
    spec_validators: tuple[Callable[[Mapping[str, Any]], list[str]], ...] = ()
    pcb_contract_fields: tuple[str, ...] = ()  # top-level peripheral keys for PCB contract

    def enclosure_extras(self, spec: dict[str, Any]) -> dict[str, Any]:
        """Pull the device-specific scalars the enclosure generator needs."""
        extras: dict[str, Any] = {}
        for key, path in self.enclosure_spec_fields.items():
            value: Any = spec
            for segment in path:
                value = value[segment]
            extras[key] = value
        return extras


VOICE_LAMP = DeviceDescriptor(
    name="voice_lamp",
    board_path=ROOT / "hardware" / "kicad" / "voice_lamp.kicad_pcb",
    spec_path=ROOT / "spec" / "voice_lamp.yaml",
    geometry_path=ROOT / "hardware" / "generated" / "pcb_geometry.json",
    enclosure_contract_path=ROOT / "generated" / "contracts" / "enclosure.json",
    interface_markers={
        "MECH_USB_CUTOUT_SIDE_X_POS": ("usb_c", "side", [1.0, 0.0, 0.0]),
        "MECH_LED_CABLE_EXIT_SIDE_Y_POS": ("led_output", "side", [0.0, 1.0, 0.0]),
        "MECH_MIC_OPENING_TOP": ("microphone", "top", [0.0, 0.0, 1.0]),
    },
    required_interfaces=frozenset({"usb_c", "led_output", "microphone"}),
    enclosure_spec_fields={
        "controller_dimensions_mm": ("controller", "dimensions_mm"),
        "microphone_dimensions_mm": ("microphone", "dimensions_mm"),
    },
    firmware_contract_path=ROOT / "generated" / "contracts" / "firmware.json",
    pcb_contract_path=ROOT / "generated" / "contracts" / "pcb.json",
    firmware_header_path=ROOT / "firmware" / "include" / "device_contract.hpp",
    circuit_path=ROOT / "hardware" / "generated" / "circuit.json",
    mechanical_report_path=(
        ROOT / "mechanical" / "generated" / "mechanical_validation.json"
    ),
    roles=(
        Role("microphone_adc", "microphone_adc_gpio", "microphone_net"),
        Role("lamp_pwm", "lamp_pwm_gpio", "lamp_net"),
    ),
    # Point-to-point topology: each net terminates at the controller only, which
    # the shared role check already covers, so there are no extra members.
    bus_members=(),
    side_cuts=(
        SideCut(interface_key="usb_c", size_spec_key=("usb_cutout_mm",), wall="X+"),
        SideCut(interface_key="led_output", size_spec_key=("led_cable_cutout_mm",), wall="Y+"),
    ),
    top_openings=(
        TopOpening(
            shape="circle",
            interface_key="microphone",
            size_spec_key=("microphone_opening_diameter_mm",),
        ),
    ),
    vent_arrays=(
        VentArray(
            diameter_spec_key=("vent_hole_diameter_mm",),
            placement_ref="Q1",
            offsets_mm=((-4.5, -2.0), (-1.5, -2.0), (1.5, -2.0), (4.5, -2.0)),
        ),
    ),
    additive_features=("microphone_holder",),
    spec_validators=(check_microphone_output_level, check_lamp_current_limit),
    pcb_contract_fields=("microphone", "lamp_output"),
)

TEMP_DISPLAY = DeviceDescriptor(
    name="temp_display",
    board_path=ROOT / "hardware" / "kicad" / "temp_display.kicad_pcb",
    spec_path=ROOT / "spec" / "temp_display.yaml",
    geometry_path=ROOT / "hardware" / "generated" / "temp_display_pcb_geometry.json",
    enclosure_contract_path=(
        ROOT / "generated" / "contracts" / "temp_display_enclosure.json"
    ),
    interface_markers={
        "MECH_USB_CUTOUT_SIDE_Y_NEG": ("usb_c", "side", [0.0, -1.0, 0.0]),
        "MECH_DISPLAY_WINDOW_TOP": ("display", "top", [0.0, 0.0, 1.0]),
        "MECH_SENSOR_VENT_TOP": ("sensor", "top", [0.0, 0.0, 1.0]),
    },
    required_interfaces=frozenset({"usb_c", "display", "sensor"}),
    enclosure_spec_fields={
        "controller_dimensions_mm": ("controller", "dimensions_mm"),
        "sensor_dimensions_mm": ("sensor", "dimensions_mm"),
        "display_dimensions_mm": ("display", "dimensions_mm"),
        "display_screen_size_mm": ("display", "screen_size_mm"),
    },
    firmware_contract_path=(
        ROOT / "generated" / "contracts" / "temp_display_firmware.json"
    ),
    pcb_contract_path=(
        ROOT / "generated" / "contracts" / "temp_display_pcb.json"
    ),
    firmware_header_path=ROOT / "firmware" / "include" / "temp_display_contract.hpp",
    circuit_path=ROOT / "hardware" / "generated" / "temp_display_circuit.json",
    mechanical_report_path=(
        ROOT / "mechanical" / "generated" / "temp_display_mechanical_validation.json"
    ),
    roles=(
        Role("i2c_sda", "i2c_sda_gpio", "i2c_sda_net"),
        Role("i2c_scl", "i2c_scl_gpio", "i2c_scl_net"),
    ),
    # Shared-bus topology: sensor, display and both pull-ups hang off the same
    # two nets, so each pad must be asserted individually.
    bus_members=(
        BusMember("i2c_sda", "U2", "3", "sensor U2 pin 3 (SDA)"),
        BusMember("i2c_scl", "U2", "4", "sensor U2 pin 4 (SCL)"),
        BusMember("i2c_sda", "U3", "4", "display U3 pin 4 (SDA)"),
        BusMember("i2c_scl", "U3", "3", "display U3 pin 3 (SCL)"),
        BusMember("i2c_sda", "R1", "1", "I2C SDA pull-up R1"),
        BusMember("i2c_scl", "R2", "1", "I2C SCL pull-up R2"),
    ),
    side_cuts=(
        SideCut(interface_key="usb_c", size_spec_key=("usb_cutout_mm",), wall="Y-"),
    ),
    top_openings=(
        TopOpening(
            shape="box",
            interface_key="display",
            size_spec_key=("display_window_mm",),
        ),
        TopOpening(
            shape="circle",
            interface_key="sensor",
            size_spec_key=("sensor_vent_diameter_mm",),
        ),
    ),
    vent_arrays=(),
    additive_features=(),
    spec_validators=(),
    pcb_contract_fields=("sensor", "display"),
)

DEVICES: dict[str, DeviceDescriptor] = {
    device.name: device for device in (VOICE_LAMP, TEMP_DISPLAY)
}
