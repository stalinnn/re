import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.cross_domain import (
    CIRCUIT_PATH,
    ENCLOSURE_CONTRACT_PATH,
    FIRMWARE_CONTRACT_PATH,
    MECHANICAL_REPORT_PATH,
    load_json,
    parse_firmware_constants,
    validate_cross_domain,
    validate_files,
)
from tools.generate import SPEC_PATH, generate, load_spec, validate_spec
from tools.lamp_model import Config, State, advance
from tools.pcb_geometry import extract_geometry


class SpecificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        generate()
        cls.spec = load_spec()

    def test_specification_has_no_cross_domain_errors(self) -> None:
        self.assertEqual([], validate_spec(self.spec))

    def test_generated_pin_contract_matches_specification(self) -> None:
        contract = json.loads((ROOT / "generated" / "contracts" / "firmware.json").read_text())
        pins = self.spec["controller"]["pins"]
        self.assertEqual(pins["microphone_adc"]["gpio"], contract["microphone_adc_gpio"])
        self.assertEqual(pins["lamp_pwm"]["gpio"], contract["lamp_pwm_gpio"])
        self.assertEqual(pins["microphone_adc"]["net"], contract["microphone_net"])
        self.assertEqual(pins["lamp_pwm"]["net"], contract["lamp_net"])


class CrossDomainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        generate()
        cls.spec = load_spec()
        cls.firmware = load_json(FIRMWARE_CONTRACT_PATH)
        cls.firmware_constants = parse_firmware_constants()
        cls.circuit = load_json(CIRCUIT_PATH)
        cls.pcb_geometry = extract_geometry()
        cls.enclosure = load_json(ENCLOSURE_CONTRACT_PATH)
        cls.mechanical_report = load_json(MECHANICAL_REPORT_PATH)

    def validation_errors(
        self,
        *,
        firmware: dict | None = None,
        pcb_geometry: dict | None = None,
    ) -> list[str]:
        return validate_cross_domain(
            self.spec,
            firmware or self.firmware,
            self.firmware_constants,
            self.circuit,
            pcb_geometry or self.pcb_geometry,
            self.enclosure,
            self.mechanical_report,
        )

    def test_current_artifacts_pass_cross_domain_validation(self) -> None:
        self.assertEqual("pass", validate_files()["status"])

    def test_modified_firmware_pin_fails_cross_domain_validation(self) -> None:
        modified = copy.deepcopy(self.firmware)
        modified["lamp_pwm_gpio"] = 20
        self.assertIn(
            "firmware lamp_pwm_gpio does not match specification",
            self.validation_errors(firmware=modified),
        )

    def test_modified_pcb_mechanical_parameter_fails_cross_domain_validation(self) -> None:
        modified = copy.deepcopy(self.pcb_geometry)
        modified["interfaces"]["usb_c"]["center_mm"][1] += 1.0
        self.assertIn(
            "enclosure interfaces does not match extracted PCB interfaces",
            self.validation_errors(pcb_geometry=modified),
        )


class LampControlTests(unittest.TestCase):
    config = Config(trigger_delta_mv=180, refractory_ms=800)

    def test_quiet_audio_does_not_toggle(self) -> None:
        state, toggled = advance(State(), self.config, 100, envelope_mv=80, baseline_mv=40)
        self.assertFalse(toggled)
        self.assertFalse(state.lamp_on)

    def test_sound_peak_toggles_lamp(self) -> None:
        state, toggled = advance(State(), self.config, 100, envelope_mv=240, baseline_mv=40)
        self.assertTrue(toggled)
        self.assertTrue(state.lamp_on)

    def test_sustained_sound_only_toggles_once(self) -> None:
        state, _ = advance(State(), self.config, 100, envelope_mv=240, baseline_mv=40)
        state, toggled = advance(state, self.config, 1000, envelope_mv=240, baseline_mv=40)
        self.assertFalse(toggled)
        self.assertTrue(state.lamp_on)

    def test_second_peak_after_release_and_refractory_toggles_off(self) -> None:
        state, _ = advance(State(), self.config, 100, envelope_mv=240, baseline_mv=40)
        state, _ = advance(state, self.config, 300, envelope_mv=60, baseline_mv=40)
        state, toggled = advance(state, self.config, 1000, envelope_mv=240, baseline_mv=40)
        self.assertTrue(toggled)
        self.assertFalse(state.lamp_on)


if __name__ == "__main__":
    unittest.main()