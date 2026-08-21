"""
Experiment: does oracle circularity make board-size drift structurally undetectable?

Injects real drift into the on-disk .kicad_pcb (not into an in-memory dict), then
runs both the pre-fix geometry extractor and the post-fix one against it.

Pre-fix extractor read board size from the spec while accepting the parsed board
as an argument, so its "observed" value echoed the expected value. This checks
whether adding a size comparison would have helped.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml
from kiutils.board import Board
from kiutils.items.fpitems import FpText

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BOARD_PATH = ROOT / "hardware" / "kicad" / "temp_display.kicad_pcb"
SPEC_PATH = ROOT / "spec" / "temp_display.yaml"


def extract_prefix(board: Board, spec: dict[str, Any]) -> dict[str, Any]:
    """Pre-fix extractor, recovered verbatim from git HEAD~1."""
    width, height, thickness = spec["pcb"]["size_mm"]
    placements = {}
    for footprint in board.footprints:
        reference = next(
            (i.text for i in footprint.graphicItems if isinstance(i, FpText) and i.type == "reference"),
            "",
        )
        if reference and footprint.position:
            placements[reference] = {
                "center_mm": [round(footprint.position.X, 4), round(footprint.position.Y, 4)],
            }
    return {
        "board": {
            "bounds_mm": [0.0, 0.0, float(width), float(height)],
            "size_mm": [float(width), float(height), float(thickness)],
        },
        "placements": dict(sorted(placements.items())),
    }


def inject_edge_drift(board_path: Path, delta_x: float) -> None:
    """Widen the Edge.Cuts outline on disk by delta_x mm."""
    text = board_path.read_text(encoding="utf-8")
    original_width = 60.0
    drifted = original_width + delta_x
    text = text.replace(
        f'(gr_line (start 0.0 0.0) (end {original_width} 0.0)',
        f'(gr_line (start 0.0 0.0) (end {drifted} 0.0)',
    )
    text = text.replace(
        f'(gr_line (start {original_width} 0.0) (end {original_width} 46.0)',
        f'(gr_line (start {drifted} 0.0) (end {drifted} 46.0)',
    )
    text = text.replace(
        f'(gr_line (start {original_width} 46.0) (end 0.0 46.0)',
        f'(gr_line (start {drifted} 46.0) (end 0.0 46.0)',
    )
    board_path.write_text(text, encoding="utf-8")


def size_check(geometry: dict[str, Any], spec: dict[str, Any]) -> list[str]:
    """The M6 check that was 'missing' from the pre-fix validator."""
    expected = [float(v) for v in spec["pcb"]["size_mm"]]
    actual = [float(v) for v in geometry.get("board", {}).get("size_mm", [])]
    if actual != expected:
        return ["PCB dimensions do not match specification"]
    return []


def run() -> None:
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        drifted_path = Path(tmp) / "drifted.kicad_pcb"
        shutil.copy(BOARD_PATH, drifted_path)
        inject_edge_drift(drifted_path, delta_x=1.0)

        parsed = Board.from_file(str(drifted_path), encoding="utf-8")

        # Confirm the drift really landed on disk.
        edge_xs = [
            c
            for item in parsed.graphicItems
            if getattr(item, "layer", None) == "Edge.Cuts"
            for c in (item.start.X, item.end.X)
        ]
        print(f"on-disk board width after injection: {max(edge_xs) - min(edge_xs)} mm")
        print(f"spec says:                           {spec['pcb']['size_mm'][0]} mm")
        print()

        pre = extract_prefix(parsed, spec)
        print(f"PRE-FIX  extractor reports size_mm = {pre['board']['size_mm']}")
        print(f"PRE-FIX  + M6 check              -> {size_check(pre, spec) or 'NO ERRORS (drift invisible)'}")
        print()

        from tools.pcb_geometry_temp_display import extract_geometry

        try:
            post = extract_geometry(drifted_path, SPEC_PATH)
            print(f"POST-FIX extractor reports size_mm = {post['board']['size_mm']}")
            print(f"POST-FIX + M6 check              -> {size_check(post, spec)}")
        except ValueError as exc:
            print(f"POST-FIX extractor rejected the artifact at parse time:\n  {exc}")


if __name__ == "__main__":
    run()
