"""
Disk-injection benchmark: mutate the authoritative artifacts on disk, not in memory.

The existing mutation benchmarks tamper with in-memory dicts that were loaded from
disk, which measures whether the validator has a check for each defect class. It
cannot see oracle circularity, because a circular extractor is handed the same
in-memory dict the harness just mutated.

This harness copies the whole project to a temp tree, edits the artifact files
themselves, and re-runs validation from those files. The gap between the two
measurements is the share of the reported detection rate that rests on artifacts
the validator never actually observed.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]

COPY_DIRS = ("spec", "firmware", "hardware", "mechanical", "tools", "generated", "tests")


@dataclass
class DiskMutation:
    mutation_id: str
    description: str
    target_file: str
    old: str
    new: str
    expected_error: str


MUTATIONS = [
    DiskMutation(
        "M6_disk", "Board outline widened on disk (Edge.Cuts)",
        "hardware/kicad/temp_display.kicad_pcb",
        "(gr_line (start 60.0 0.0) (end 60.0 46.0)",
        "(gr_line (start 61.0 0.0) (end 61.0 46.0)",
        "PCB dimensions do not match specification",
    ),
    DiskMutation(
        "M12_disk", "Mounting hole H2 shifted on disk",
        "hardware/kicad/temp_display.kicad_pcb",
        "(tstamp 75b0e131-1660-5dda-bf0d-464ac56d8d67)\n    (at 56.0 4.0 0.0)",
        "(tstamp 75b0e131-1660-5dda-bf0d-464ac56d8d67)\n    (at 57.5 4.0 0.0)",
        "PCB mounting holes",
    ),
    DiskMutation(
        "M8_disk", "Compiled firmware constant edited on disk",
        "firmware/include/temp_display_contract.hpp",
        "i2c_sda_gpio = 6",
        "i2c_sda_gpio = 20",
        "compiled firmware constant i2c_sda_gpio does not match specification",
    ),
    DiskMutation(
        "M3_disk", "Firmware contract JSON edited on disk",
        "generated/contracts/temp_display_firmware.json",
        '"i2c_sda_gpio": 6',
        '"i2c_sda_gpio": 20',
        "firmware i2c_sda_gpio does not match specification",
    ),
    DiskMutation(
        "M4_disk", "I2C_SDA net endpoint removed from circuit JSON on disk",
        "hardware/generated/temp_display_circuit.json",
        '{\n        "ref": "U1",\n        "pin": "5",\n        "name": "D4"\n      },\n      ',
        "",
        "PCB net I2C_SDA is not connected to U1 D4",
    ),
]

RUNNER = '''
import json, sys
from pathlib import Path
sys.path.insert(0, {root!r})
from tools.cross_domain_temp_display import validate_files
try:
    validate_files()
    print(json.dumps({{"errors": []}}))
except ValueError as exc:
    print(json.dumps({{"errors": str(exc).splitlines()}}))
except Exception as exc:
    print(json.dumps({{"errors": [f"{{type(exc).__name__}}: {{exc}}"]}}))
'''

# B2_cached ablation: identical on-disk mutation, but the validator consumes the
# stale cached geometry JSON instead of re-parsing the authoritative .kicad_pcb.
# The cache is never regenerated after the mutation, which is exactly the staleness
# a real pipeline suffers when a regeneration step is skipped.
RUNNER_CACHED = '''
import json, sys
from pathlib import Path
sys.path.insert(0, {root!r})
import tools.cross_domain_temp_display as cd

CACHE = Path({root!r}) / "hardware" / "generated" / "temp_display_pcb_geometry.json"

def stale_geometry(board_path=None, spec_path=None):
    return json.loads(CACHE.read_text(encoding="utf-8-sig"))

cd.extract_geometry = stale_geometry
try:
    cd.validate_files()
    print(json.dumps({{"errors": []}}))
except ValueError as exc:
    print(json.dumps({{"errors": str(exc).splitlines()}}))
except Exception as exc:
    print(json.dumps({{"errors": [f"{{type(exc).__name__}}: {{exc}}"]}}))
'''


# B4 intervention (after Canedo, arXiv:2608.17214): deliberately re-anchor the
# extractor on the specification, restoring the defect this project shipped, and
# measure what detection that costs. Only the board size is anchored, so the
# intervention isolates one defect class instead of disabling the extractor.
RUNNER_ANCHORED = '''
import json, sys
from pathlib import Path
sys.path.insert(0, {root!r})
import yaml
import tools.cross_domain_temp_display as cd
from tools.devices import TEMP_DISPLAY
from tools.geometry import extract_geometry as faithful

def spec_anchored(board_path=None, spec_path=None):
    geometry = faithful(board_path or TEMP_DISPLAY.board_path, TEMP_DISPLAY)
    spec = yaml.safe_load(TEMP_DISPLAY.spec_path.read_text(encoding="utf-8"))
    # The defect: report the specified size rather than the measured one, so the
    # observed value becomes an echo of the expected value.
    geometry["board"]["size_mm"] = [float(v) for v in spec["pcb"]["size_mm"]]
    return geometry

cd.extract_geometry = spec_anchored
try:
    cd.validate_files()
    print(json.dumps({{"errors": []}}))
except ValueError as exc:
    print(json.dumps({{"errors": str(exc).splitlines()}}))
except Exception as exc:
    print(json.dumps({{"errors": [f"{{type(exc).__name__}}: {{exc}}"]}}))
'''


def build_sandbox(dest: Path) -> None:
    for name in COPY_DIRS:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, dest / name, dirs_exist_ok=True)


def apply_mutation(sandbox: Path, mutation: DiskMutation) -> bool:
    target = sandbox / mutation.target_file
    text = target.read_text(encoding="utf-8-sig")
    if mutation.old not in text:
        return False
    target.write_text(text.replace(mutation.old, mutation.new, 1), encoding="utf-8")
    return True


def run_validation(sandbox: Path, runner: str = RUNNER) -> list[str]:
    script = sandbox / "_run_validation.py"
    script.write_text(runner.format(root=str(sandbox)), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(script)],
        cwd=sandbox, capture_output=True, text=True, encoding="utf-8",
    )
    for line in reversed((proc.stdout or "").splitlines()):
        if line.strip().startswith("{"):
            return json.loads(line)["errors"]
    return [f"harness failure: {(proc.stderr or '').strip()[-300:]}"]


def main() -> int:
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        clean = Path(tmp) / "clean"
        build_sandbox(clean)
        baseline = run_validation(clean)
        if baseline:
            print("BASELINE IS NOT CLEAN -- results below are meaningless:")
            for e in baseline:
                print("  ", e)
            return 1
        print("baseline: clean project passes validation\n")

        for mutation in MUTATIONS:
            sandbox = Path(tmp) / mutation.mutation_id
            build_sandbox(sandbox)
            if not apply_mutation(sandbox, mutation):
                results.append((mutation, None, None))
                continue
            b0 = any(
                mutation.expected_error in e for e in run_validation(sandbox, RUNNER)
            )
            b2 = any(
                mutation.expected_error in e
                for e in run_validation(sandbox, RUNNER_CACHED)
            )
            b4 = any(
                mutation.expected_error in e
                for e in run_validation(sandbox, RUNNER_ANCHORED)
            )
            results.append((mutation, b0, b2, b4))

    print(f"{'ID':<10} {'B0 reparse':<12} {'B2 cached':<12} {'B4 anchored':<13} description")
    print("-" * 94)
    for mutation, b0, b2, b4 in results:
        if b0 is None:
            print(f"{mutation.mutation_id:<10} {'SKIP':<12} {'SKIP':<12} {'SKIP':<13} {mutation.description}")
            continue
        print(
            f"{mutation.mutation_id:<10} "
            f"{('yes' if b0 else 'NO'):<12} "
            f"{('yes' if b2 else 'NO (escaped)'):<12} "
            f"{('yes' if b4 else 'NO (escaped)'):<13} "
            f"{mutation.description}"
        )

    real = [r for r in results if r[1] is not None]
    n = len(real)
    d0 = sum(1 for r in real if r[1])
    d2 = sum(1 for r in real if r[2])
    d4 = sum(1 for r in real if r[3])
    print(f"\nB0 (re-parse authoritative artifacts): {d0}/{n}")
    print(f"B2 (trust stale cached geometry JSON): {d2}/{n}")
    print(f"B4 (extractor re-anchored on the spec): {d4}/{n}")
    print(f"re-parsing gain over stale cache:  +{d0 - d2}/{n}")
    print(f"faithful-observation gain over anchoring: +{d0 - d4}/{n}")
    skipped = [r[0].mutation_id for r in results if r[1] is None]
    if skipped:
        print(f"could not inject (anchor text not found): {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
