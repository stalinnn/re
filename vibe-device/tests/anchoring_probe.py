"""Probe: can the mechanical geometry checks fail when the PCB contract drifts?

Both sides of window_within_outer() come from the same contract: the opening
position flows from pcb_origin(contract) + interfaces[...]["center_mm"], and the
boundary flows from board size + wall + clearance. If a board-size drift moves
both together, the comparison cancels and the check cannot fail.

This mutates the contract the enclosure is generated from and reports which
mutations the mechanical validation actually rejects.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import mechanical.temp_display_enclosure as enc  # noqa: E402


def scale_board(factor: float) -> Callable[[dict[str, Any]], None]:
    """Grow/shrink the board, moving interfaces with it (a coordinated drift)."""

    def apply(c: dict[str, Any]) -> None:
        c["pcb"]["size_mm"][0] = round(c["pcb"]["size_mm"][0] * factor, 4)
        c["pcb"]["bounds_mm"][2] = round(c["pcb"]["bounds_mm"][2] * factor, 4)
        for entry in c["interfaces"].values():
            entry["center_mm"][0] = round(entry["center_mm"][0] * factor, 4)

    return apply


def board_only(delta: float) -> Callable[[dict[str, Any]], None]:
    """Change the board size but leave interface positions alone."""

    def apply(c: dict[str, Any]) -> None:
        c["pcb"]["size_mm"][0] = round(c["pcb"]["size_mm"][0] + delta, 4)
        c["pcb"]["bounds_mm"][2] = round(c["pcb"]["bounds_mm"][2] + delta, 4)

    return apply


def shove_display(delta: float) -> Callable[[dict[str, Any]], None]:
    """Push the display opening outward without changing the board."""

    def apply(c: dict[str, Any]) -> None:
        c["interfaces"]["display"]["center_mm"][0] += delta

    return apply


PERTURBATIONS: list[tuple[str, Callable[[dict[str, Any]], None]]] = [
    ("board scaled x1.5, interfaces move with it", scale_board(1.5)),
    ("board scaled x0.5, interfaces move with it", scale_board(0.5)),
    ("board +20mm, interfaces unchanged", board_only(20.0)),
    ("board -20mm, interfaces unchanged", board_only(-20.0)),
    ("display opening pushed +40mm", shove_display(40.0)),
    ("display opening pushed -40mm", shove_display(-40.0)),
]


def validate(contract: dict[str, Any]) -> list[str]:
    """Run the mechanical validation only; returns [] when it accepts."""
    dimensions = enc.enclosure_dimensions(contract)
    base = enc.make_base(contract, dimensions)
    lid = enc.make_lid(contract, dimensions)
    try:
        enc.validate_geometry(contract, dimensions, base, lid)
    except ValueError as exc:
        return [str(exc)]
    return []


def main() -> int:
    clean = json.loads(enc.CONTRACT_PATH.read_text(encoding="utf-8"))

    baseline = validate(copy.deepcopy(clean))
    if baseline:
        print("BASELINE REJECTED -- probe is meaningless:", baseline)
        return 1
    print("baseline: clean contract accepted\n")

    print(f"{'rejected':<10} perturbation")
    print("-" * 72)
    rejected = 0
    for label, apply in PERTURBATIONS:
        contract = copy.deepcopy(clean)
        apply(contract)
        try:
            errors = validate(contract)
        except Exception as exc:  # geometry kernel can refuse degenerate solids
            errors = [f"{type(exc).__name__}: {exc}"]
        if errors:
            rejected += 1
        print(f"{('yes' if errors else 'NO'):<10} {label}")
        if errors:
            print(f"{'':<10}   {errors[0][:110]}")

    print(f"\nmechanical validation rejected {rejected}/{len(PERTURBATIONS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
