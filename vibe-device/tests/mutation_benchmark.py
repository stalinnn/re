"""
Mutation benchmark framework for cross-domain validation testing.

Each mutation class injects a parameter tamper into an isolated spec copy,
then the harness runs the validation pipeline and records whether the expected
detector caught it, at which stage, and whether the error message localizes
the fault correctly.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class MutationResult:
    mutation_id: str
    variant_id: int
    detected: bool
    detection_stage: str
    error_message: str
    localization_correct: bool


class MutationClass:
    """Base class for a cross-domain mutation category."""

    mutation_id: str = ""
    description: str = ""
    stage: str = "spec"

    def inject(self, spec: dict[str, Any], variant: int) -> dict[str, Any]:
        raise NotImplementedError

    def check_detection(self, errors: list[str]) -> bool:
        raise NotImplementedError

    def check_localization(self, errors: list[str]) -> bool:
        return self.check_detection(errors)

    def num_variants(self) -> int:
        return 3


class M1_GPIO_Conflict(MutationClass):
    mutation_id = "M1"
    description = "GPIO pin conflict between microphone and lamp"
    stage = "spec"

    def inject(self, spec: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(spec)
        pins = mutated["controller"]["pins"]
        if variant == 0:
            pins["lamp_pwm"]["gpio"] = pins["microphone_adc"]["gpio"]
        elif variant == 1:
            pins["lamp_pwm"]["gpio"] = 10
            pins["microphone_adc"]["gpio"] = 10
        else:
            pins["microphone_adc"]["gpio"] = 7
            pins["lamp_pwm"]["gpio"] = 7
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("GPIO assignments must be unique" in e for e in errors)

    def check_localization(self, errors: list[str]) -> bool:
        return any("controller GPIO" in e for e in errors)


class M2_Strapping_GPIO(MutationClass):
    mutation_id = "M2"
    description = "ESP32-C3 strapping GPIO usage (2/8/9)"
    stage = "spec"

    def inject(self, spec: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(spec)
        mutated["controller"]["pins"]["lamp_pwm"]["gpio"] = [2, 8, 9][variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("strapping GPIO" in e for e in errors)


class M7_Wall_Thickness(MutationClass):
    mutation_id = "M7"
    description = "Enclosure wall below printable minimum"
    stage = "spec"

    def inject(self, spec: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(spec)
        mutated["enclosure"]["wall_mm"] = [1.0, 0.8, 0.5][variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("wall is below the printable minimum" in e for e in errors)


class M9_Voltage_Overrange(MutationClass):
    mutation_id = "M9"
    description = "Microphone output exceeds ADC supply voltage"
    stage = "spec"

    def inject(self, spec: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(spec)
        mutated["microphone"]["output_peak_to_peak_max_v"] = [5.0, 6.0, 4.2][variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("exceeds the controller ADC supply" in e for e in errors)


class M10_Current_Overrange(MutationClass):
    mutation_id = "M10"
    description = "LED load current exceeds 300mA revision limit"
    stage = "spec"

    def inject(self, spec: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(spec)
        mutated["lamp_output"]["maximum_current_ma"] = [350, 500, 301][variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("300 mA low-voltage LED load" in e for e in errors)


class M11_Hole_Boundary(MutationClass):
    mutation_id = "M11"
    description = "Mounting hole outside PCB boundary"
    stage = "spec"

    def inject(self, spec: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(spec)
        placements = [
            [[-1.0, 4.0], [46.0, 4.0], [4.0, 38.0], [46.0, 38.0]],
            [[4.0, 4.0], [55.0, 4.0], [4.0, 38.0], [46.0, 38.0]],
            [[4.0, 4.0], [46.0, 4.0], [4.0, 50.0], [46.0, 38.0]],
        ]
        mutated["pcb"]["mounting_holes"]["centers_mm"] = placements[variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("mounting hole" in e and "outside the PCB" in e for e in errors)


SPEC_MUTATIONS: list[MutationClass] = [
    M1_GPIO_Conflict(),
    M2_Strapping_GPIO(),
    M7_Wall_Thickness(),
    M9_Voltage_Overrange(),
    M10_Current_Overrange(),
    M11_Hole_Boundary(),
]


class CrossDomainMutation:
    """Mutation applied to a generated artifact rather than the spec.

    These target validate_cross_domain(), which compares the (unmutated) spec
    against firmware/circuit/pcb_geometry/enclosure artifacts. The `target`
    selects which artifact dict to tamper.
    """

    mutation_id: str = ""
    description: str = ""
    stage: str = "cross_domain"
    target: str = ""  # firmware | firmware_constants | circuit | pcb_geometry

    def inject(self, artifact: dict[str, Any], variant: int) -> dict[str, Any]:
        raise NotImplementedError

    def check_detection(self, errors: list[str]) -> bool:
        raise NotImplementedError

    def check_localization(self, errors: list[str]) -> bool:
        return self.check_detection(errors)

    def num_variants(self) -> int:
        return 3


class M3_Firmware_Contract_Drift(CrossDomainMutation):
    mutation_id = "M3"
    description = "Firmware contract GPIO drifts from spec"
    target = "firmware"

    def inject(self, artifact: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(artifact)
        mutated["lamp_pwm_gpio"] = [20, 5, 10][variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("firmware lamp_pwm_gpio does not match" in e for e in errors)


class M4_Circuit_Net_Disconnection(CrossDomainMutation):
    mutation_id = "M4"
    description = "Circuit net not connected to controller pin"
    target = "circuit"

    def inject(self, artifact: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(artifact)
        # Each variant severs the logical D1 connection of U1 on the MIC_OUT net.
        # pin_is_on_net() checks for an endpoint with ref=U1 AND name=D1, so all
        # three break that logical link and must be detected.
        if "MIC_OUT" in mutated.get("nets", {}):
            endpoints = mutated["nets"]["MIC_OUT"]
            if variant == 0:
                mutated["nets"]["MIC_OUT"] = [e for e in endpoints if e.get("ref") != "U1"]
            elif variant == 1:
                for e in endpoints:
                    if e.get("ref") == "U1":
                        e["name"] = ""
            else:
                for e in endpoints:
                    if e.get("ref") == "U1":
                        e["name"] = "WRONG_PIN"
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("PCB net MIC_OUT is not connected to U1" in e for e in errors)


class M8_Compiled_Constant_Drift(CrossDomainMutation):
    mutation_id = "M8"
    description = "Compiled firmware constant drifts from spec"
    target = "firmware_constants"

    def inject(self, artifact: dict[str, int], variant: int) -> dict[str, int]:
        mutated = copy.deepcopy(artifact)
        mutated["lamp_pwm_gpio"] = [20, 5, 19][variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("compiled firmware constant lamp_pwm_gpio" in e for e in errors)


class M5_PCB_Interface_Offset(CrossDomainMutation):
    mutation_id = "M5"
    description = "PCB mechanical interface position offset"
    target = "pcb_geometry"

    def inject(self, artifact: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(artifact)
        deltas = [1.0, 2.5, 5.0]
        mutated["interfaces"]["usb_c"]["center_mm"][1] += deltas[variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("enclosure interfaces does not match" in e for e in errors)


class M6_PCB_Board_Size_Drift(CrossDomainMutation):
    mutation_id = "M6"
    description = "PCB board size drifts from spec"
    target = "pcb_geometry"

    def inject(self, artifact: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(artifact)
        sizes = [[51.0, 42.0, 1.6], [50.0, 43.0, 1.6], [50.0, 42.0, 2.0]]
        mutated["board"]["size_mm"] = sizes[variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("PCB dimensions do not match" in e for e in errors)


class M12_PCB_Hole_Drift(CrossDomainMutation):
    mutation_id = "M12"
    description = "PCB mounting hole position drifts from spec"
    target = "pcb_geometry"

    def inject(self, artifact: dict[str, Any], variant: int) -> dict[str, Any]:
        mutated = copy.deepcopy(artifact)
        deltas = [0.5, 1.0, 2.0]
        mutated["mounting_holes"][0]["center_mm"][0] += deltas[variant]
        return mutated

    def check_detection(self, errors: list[str]) -> bool:
        return any("PCB mounting holes do not match" in e for e in errors)


CROSS_DOMAIN_MUTATIONS: list[CrossDomainMutation] = [
    M3_Firmware_Contract_Drift(),
    M4_Circuit_Net_Disconnection(),
    M5_PCB_Interface_Offset(),
    M6_PCB_Board_Size_Drift(),
    M8_Compiled_Constant_Drift(),
    M12_PCB_Hole_Drift(),
]


# --- Harness ---------------------------------------------------------------

import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.cross_domain import (  # noqa: E402
    BOARD_PATH,
    CIRCUIT_PATH,
    ENCLOSURE_CONTRACT_PATH,
    FIRMWARE_CONTRACT_PATH,
    MECHANICAL_REPORT_PATH,
    SPEC_PATH,
    load_json,
    load_yaml,
    parse_firmware_constants,
    validate_cross_domain,
)
from tools.generate import validate_spec  # noqa: E402
from tools.pcb_geometry import extract_geometry  # noqa: E402


def _baseline_artifacts() -> dict[str, Any]:
    """Load the current on-disk artifacts once, as the clean baseline."""
    return {
        "spec": load_yaml(SPEC_PATH),
        "firmware": load_json(FIRMWARE_CONTRACT_PATH),
        "firmware_constants": parse_firmware_constants(),
        "circuit": load_json(CIRCUIT_PATH),
        "pcb_geometry": extract_geometry(BOARD_PATH, SPEC_PATH),
        "enclosure": load_json(ENCLOSURE_CONTRACT_PATH),
        "mechanical_report": load_json(MECHANICAL_REPORT_PATH),
    }


# Ablation configurations select which detectors are active.
# B0 full        = spec check + cross-domain with authoritative artifact re-parsing
#                  (extract_geometry re-reads .kicad_pcb, parse_firmware_constants re-reads .hpp)
# B1 tool-native = stand-in for KiCad ERC/DRC + SKiDL only; no cross-domain contract link
# B2 cached      = cross-domain contract check but trusting stale intermediate caches
#                  instead of re-parsing disk artifacts (isolates RQ2 re-parse gain / gate G5)
# B3 no firmware = spec check + cross-domain, but firmware contract bridge disabled
ABLATIONS = ("B0_full", "B1_tool_native", "B2_cached", "B3_no_firmware")


def _run_spec_mutation(
    mutation: MutationClass, variant: int, ablation: str, base: dict[str, Any]
) -> MutationResult:
    mutated_spec = mutation.inject(base["spec"], variant)
    errors: list[str] = []
    stage = ""
    if ablation in ("B0_full", "B2_cached", "B3_no_firmware"):
        errors = validate_spec(mutated_spec)
        if errors:
            stage = "spec"
    detected = mutation.check_detection(errors)
    return MutationResult(
        mutation_id=mutation.mutation_id,
        variant_id=variant,
        detected=detected,
        detection_stage=stage if detected else "",
        error_message=next((e for e in errors if mutation.check_detection([e])), ""),
        localization_correct=mutation.check_localization(errors) if detected else False,
    )


def _run_cross_domain_mutation(
    mutation: CrossDomainMutation, variant: int, ablation: str, base: dict[str, Any]
) -> MutationResult:
    firmware = base["firmware"]
    firmware_constants = base["firmware_constants"]
    circuit = base["circuit"]
    pcb_geometry = base["pcb_geometry"]

    if mutation.target == "firmware":
        firmware = mutation.inject(firmware, variant)
    elif mutation.target == "firmware_constants":
        firmware_constants = mutation.inject(firmware_constants, variant)
    elif mutation.target == "circuit":
        circuit = mutation.inject(circuit, variant)
    elif mutation.target == "pcb_geometry":
        pcb_geometry = mutation.inject(pcb_geometry, variant)

    # B1 tool-native: no cross-domain contract check at all
    if ablation == "B1_tool_native":
        return MutationResult(mutation.mutation_id, variant, False, "", "", False)

    # B2 cached: RQ2 ablation. Instead of re-parsing authoritative disk artifacts
    # (the .kicad_pcb via extract_geometry and the .hpp via parse_firmware_constants),
    # trust the clean intermediate caches. Tampering of the authoritative artifact is
    # therefore invisible for re-parse-sensitive targets (pcb_geometry, firmware_constants).
    effective_pcb = pcb_geometry
    effective_constants = firmware_constants
    if ablation == "B2_cached":
        if mutation.target == "pcb_geometry":
            effective_pcb = base["pcb_geometry_cached"]
        elif mutation.target == "firmware_constants":
            effective_constants = base["firmware_constants_cached"]

    # B3 no firmware contract: firmware artifact checks skipped
    if ablation == "B3_no_firmware" and mutation.target in ("firmware", "firmware_constants"):
        return MutationResult(mutation.mutation_id, variant, False, "", "", False)

    errors = validate_cross_domain(
        base["spec"],
        firmware,
        effective_constants,
        circuit,
        effective_pcb,
        base["enclosure"],
        base["mechanical_report"],
    )
    detected = mutation.check_detection(errors)
    return MutationResult(
        mutation_id=mutation.mutation_id,
        variant_id=variant,
        detected=detected,
        detection_stage="cross_domain" if detected else "",
        error_message=next((e for e in errors if mutation.check_detection([e])), ""),
        localization_correct=mutation.check_localization(errors) if detected else False,
    )


def run_benchmark() -> dict[str, Any]:
    base = _baseline_artifacts()
    # Cached snapshots for B2 ablation: freeze the clean intermediate artifacts to
    # simulate stale cache. When the disk artifacts (.kicad_pcb, .hpp) are tampered,
    # the cached-only validation is blind to the mutation, while re-parsing detects it.
    base["pcb_geometry_cached"] = copy.deepcopy(base["pcb_geometry"])
    base["firmware_constants_cached"] = copy.deepcopy(base["firmware_constants"])

    results: dict[str, list[MutationResult]] = {a: [] for a in ABLATIONS}

    for ablation in ABLATIONS:
        for mutation in SPEC_MUTATIONS:
            for variant in range(mutation.num_variants()):
                results[ablation].append(
                    _run_spec_mutation(mutation, variant, ablation, base)
                )
        for cd_mutation in CROSS_DOMAIN_MUTATIONS:
            for variant in range(cd_mutation.num_variants()):
                results[ablation].append(
                    _run_cross_domain_mutation(cd_mutation, variant, ablation, base)
                )

    return _summarize(results)


def _summarize(results: dict[str, list[MutationResult]]) -> dict[str, Any]:
    summary: dict[str, Any] = {"ablations": {}, "detection_matrix": {}}
    for ablation, items in results.items():
        total = len(items)
        detected = sum(1 for r in items if r.detected)
        localized = sum(1 for r in items if r.localization_correct)
        summary["ablations"][ablation] = {
            "total": total,
            "detected": detected,
            "escaped": total - detected,
            "detection_rate": round(detected / total, 4) if total else 0.0,
            "localization_rate": round(localized / total, 4) if total else 0.0,
        }
    # Per-mutation detection under B0 (full method)
    by_mutation: dict[str, dict[str, int]] = {}
    for r in results["B0_full"]:
        entry = by_mutation.setdefault(r.mutation_id, {"detected": 0, "total": 0})
        entry["total"] += 1
        if r.detected:
            entry["detected"] += 1
    summary["detection_matrix"] = {
        mid: {
            "detected": v["detected"],
            "total": v["total"],
            "rate": round(v["detected"] / v["total"], 4) if v["total"] else 0.0,
        }
        for mid, v in sorted(by_mutation.items())
    }
    return summary


if __name__ == "__main__":
    import json

    print(json.dumps(run_benchmark(), indent=2, ensure_ascii=False))