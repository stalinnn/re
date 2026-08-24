"""Measure how much per-device duplication remains, pair by pair.

High identity ratio means the pair differs only in data and can be collapsed the
way tools/geometry.py collapsed the two extractors. A lower ratio means real
structural difference (different bus topology, different mechanical features)
that a device descriptor alone will not absorb.
"""
from __future__ import annotations

import difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PAIRS = [
    ("tools/cross_domain.py", "tools/cross_domain_temp_display.py", "cross-domain validate"),
    ("tools/generate.py", "tools/generate_temp_display.py", "contract generate"),
    ("mechanical/voice_lamp_enclosure.py", "mechanical/temp_display_enclosure.py", "enclosure"),
    ("hardware/voice_lamp_circuit.py", "hardware/temp_display_circuit.py", "circuit"),
    ("hardware/voice_lamp_pcb.py", "hardware/temp_display_pcb.py", "pcb layout"),
    ("tests/mutation_benchmark.py", "tests/mutation_benchmark_temp_display.py", "mutation bench"),
]


def main() -> None:
    print(f"{'module':<22} {'lines':<14} {'identical':<11} verdict")
    print("-" * 70)
    total_a = total_b = 0
    for left, right, label in PAIRS:
        pa, pb = ROOT / left, ROOT / right
        if not (pa.exists() and pb.exists()):
            print(f"{label:<22} (missing file)")
            continue
        a = pa.read_text(encoding="utf-8").splitlines()
        b = pb.read_text(encoding="utf-8").splitlines()
        ratio = difflib.SequenceMatcher(None, a, b).ratio()
        total_a += len(a)
        total_b += len(b)
        if ratio > 0.9:
            verdict = "data only -> collapsible"
        elif ratio > 0.6:
            verdict = "structural difference"
        else:
            verdict = "largely distinct"
        print(f"{label:<22} {len(a):>4} / {len(b):<6} {ratio:>8.1%}    {verdict}")
    print(f"\nper-device code still cloned: {total_a} + {total_b} = {total_a + total_b} lines")


if __name__ == "__main__":
    main()
