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
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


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
)

DEVICES = {device.name: device for device in (VOICE_LAMP, TEMP_DISPLAY)}
