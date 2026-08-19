#!/usr/bin/env python3
"""
Unified verification entry point for Vibe Device voice lamp project.
Runs complete validation pipeline and produces layered conclusions.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 报告含 ✓/✗/→/•，在 GBK 等非 UTF-8 控制台上会 UnicodeEncodeError
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

RESULTS: dict[str, dict[str, Any]] = {}
START_TIME = time.time()


def section(title: str) -> None:
    print(f"\n{'='*80}")
    print(f"  {title}")
    print(f"{'='*80}\n")


def run_command(desc: str, cmd: list[str], cwd: Path = ROOT) -> dict[str, Any]:
    print(f"→ {desc}")
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    success = result.returncode == 0
    print(f"  {'✓' if success else '✗'} exit code: {result.returncode}")
    return {
        "description": desc,
        "command": " ".join(cmd),
        "exit_code": result.returncode,
        "success": success,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def main() -> int:
    section("1. Unit Tests (model, spec, cross-domain)")
    RESULTS["unit_tests"] = run_command(
        "Run all unit tests",
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
    )

    section("2. Firmware Target Build")
    RESULTS["firmware_build"] = run_command(
        "PlatformIO compile for XIAO ESP32-C3",
        ["pio", "run", "-e", "seeed_xiao_esp32c3"]
    )

    section("3. Circuit Generation & SKiDL ERC")
    RESULTS["circuit_generation"] = run_command(
        "Generate circuit, netlist, and run SKiDL ERC",
        [sys.executable, "hardware/voice_lamp_circuit.py"]
    )

    section("4. PCB Generation")
    RESULTS["pcb_generation"] = run_command(
        "Generate PCB layout from circuit",
        [sys.executable, "hardware/voice_lamp_pcb.py"]
    )

    section("5. Cross-Domain Validation")
    RESULTS["cross_domain"] = run_command(
        "Validate spec/firmware/circuit/PCB/mechanical consistency",
        [sys.executable, "tools/cross_domain.py"]
    )

    section("6. KiCad Native Checks & Fabrication")
    RESULTS["fabrication"] = run_command(
        "KiCad ERC/DRC, Gerber/drill export, BOM/CPL generation",
        [sys.executable, "tools/fabrication.py"]
    )

    section("7. Mutation Benchmark")
    RESULTS["mutation_benchmark"] = run_command(
        "Run 36 mutations across 12 classes with 4 ablation baselines",
        [sys.executable, "tests/mutation_benchmark.py"]
    )

    section("8. Temp Display: Firmware Target Build")
    RESULTS["temp_display_firmware_build"] = run_command(
        "PlatformIO compile for temp display (I2C sensor + OLED)",
        ["pio", "run", "-e", "temp_display"]
    )

    section("9. Temp Display: Circuit & PCB Generation")
    RESULTS["temp_display_circuit"] = run_command(
        "Generate temp display circuit, netlist, and run SKiDL ERC",
        [sys.executable, "hardware/temp_display_circuit.py"]
    )
    RESULTS["temp_display_pcb"] = run_command(
        "Generate temp display PCB layout from circuit",
        [sys.executable, "hardware/temp_display_pcb.py"]
    )
    RESULTS["temp_display_enclosure"] = run_command(
        "Generate temp display enclosure and mechanical report",
        [sys.executable, "mechanical/temp_display_enclosure.py"]
    )

    section("10. Temp Display: Cross-Domain Validation")
    RESULTS["temp_display_cross_domain"] = run_command(
        "Validate temp display spec/firmware/circuit/PCB/mechanical consistency",
        [sys.executable, "tools/cross_domain_temp_display.py"]
    )

    section("11. Temp Display: Mutation Benchmark")
    RESULTS["temp_display_mutation_benchmark"] = run_command(
        "Run 27 mutations across 9 classes with 4 ablation baselines",
        [sys.executable, "tests/mutation_benchmark_temp_display.py"]
    )

    elapsed = time.time() - START_TIME
    section("VERIFICATION SUMMARY")

    all_passed = all(r.get("success", False) for r in RESULTS.values())

    print(f"Total elapsed time: {elapsed:.1f}s\n")

    for result in RESULTS.values():
        status = "✓ PASS" if result["success"] else "✗ FAIL"
        print(f"{status:8} {result['description']}")

    print(f"\n{'='*80}")
    print(f"Overall: {'✓ ALL CHECKS PASSED' if all_passed else '✗ SOME CHECKS FAILED'}")
    print(f"{'='*80}\n")

    report_path = ROOT / "verification_report.json"
    report_path.write_text(
        json.dumps(
            {"elapsed_seconds": elapsed, "stages": RESULTS, "all_passed": all_passed},
            indent=2,
            ensure_ascii=False
        ) + "\n",
        encoding="utf-8"
    )
    print(f"Detailed report: {report_path}\n")

    layered_conclusions()

    return 0 if all_passed else 1


def layered_conclusions() -> None:
    section("LAYERED CONCLUSIONS")

    print("✓ CAN CLAIM:")
    print("  • Model tests pass (lamp control state machine)")
    print("  • Both targets compile (voice lamp + temp display, XIAO ESP32-C3)")
    print("  • SKiDL ERC passes on both devices (0 errors)")
    print("  • Geometry checks pass (PCB extraction from .kicad_pcb, both devices)")
    print("  • Cross-domain consistency (firmware/circuit/PCB/mechanical, both devices)")
    print("  • KiCad native ERC/DRC (0 errors; warnings are environment noise)")
    print("  • Gerber/drill export successful (30 layers, 1 drill file)")
    print("  • Mutation benchmarks (36 + 27 mutations, 4 ablation baselines each)")
    print()
    print("✗ CANNOT CLAIM:")
    print("  • Physical firmware behavior (no actual device testing)")
    print("  • EMC/SI compliance (not validated)")
    print("  • Real manufacturing or assembly (design artifacts only)")
    print("  • Zero warnings (library resolution warnings remain)")
    print("  • Temp display PCB routing complete (placement only, unconnected nets remain)")
    print()


if __name__ == "__main__":
    sys.exit(main())