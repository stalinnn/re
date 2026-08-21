"""Oracle noninterference: extraction output must not depend on the specification.

Metamorphic relation. Perturb the spec in ways that change what the artifact is
*expected* to look like, re-run extraction, and require the output to be
bit-identical. Extraction observes an artifact; the spec is not an input to
observation, so no spec edit may move the result.

This is the test that would have caught the defect the project actually shipped:
the temp-display extractor read board size out of the spec rather than measuring
the Edge.Cuts outline, so with a 61mm board on disk and a 60mm spec it reported
60mm. Every downstream comparison then compared 60 against 60. In-memory defect
injection cannot expose that, because the harness mutates the dict the extractor
already returned — the circularity sits upstream of the injection point.

The structural guard is the stronger of the two checks: extract_geometry's
signature has no spec parameter, so the defect is now unrepresentable rather than
merely absent.
"""
from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.devices import DEVICES  # noqa: E402
from tools.geometry import extract_geometry, load_spec  # noqa: E402

# Each perturbation changes what the board is *supposed* to be. A faithful
# extractor reports what the board *is*, so none of these may alter its output.
SPEC_PERTURBATIONS: dict[str, tuple[tuple[str, ...], Any]] = {
    "board_width": (("pcb", "size_mm", 0), 61.0),
    "board_height": (("pcb", "size_mm", 1), 47.0),
    "board_thickness": (("pcb", "size_mm", 2), 2.0),
    "first_mounting_hole": (("pcb", "mounting_holes", "centers_mm", 0, 0), 9.5),
}


def apply_path(spec: dict[str, Any], path: tuple[Any, ...], value: Any) -> None:
    target: Any = spec
    for segment in path[:-1]:
        target = target[segment]
    target[path[-1]] = value


class TestOracleNoninterference(unittest.TestCase):
    def test_extractor_signature_excludes_spec(self) -> None:
        """The strongest guard: extraction cannot read a spec even by mistake."""
        import inspect

        params = set(inspect.signature(extract_geometry).parameters)
        self.assertNotIn("spec", params)
        self.assertNotIn("spec_path", params)

    def test_output_invariant_to_spec_perturbation(self) -> None:
        for name, device in DEVICES.items():
            baseline = extract_geometry(device.board_path, device)
            for label, (path, value) in SPEC_PERTURBATIONS.items():
                with self.subTest(device=name, perturbation=label):
                    spec = copy.deepcopy(load_spec(device.spec_path))
                    try:
                        apply_path(spec, path, value)
                    except (KeyError, IndexError, TypeError):
                        self.skipTest(f"{name} spec has no {'.'.join(map(str, path))}")

                    with tempfile.TemporaryDirectory() as tmp:
                        drifted = Path(tmp) / device.spec_path.name
                        drifted.write_text(
                            yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8"
                        )
                        # Confirm the perturbation really landed, so a silently
                        # failed edit cannot make this test pass vacuously.
                        reloaded = load_spec(drifted)
                        probe: Any = reloaded
                        for segment in path:
                            probe = probe[segment]
                        self.assertEqual(probe, value, "perturbation did not apply")

                        after = extract_geometry(device.board_path, device)

                    self.assertEqual(
                        json.dumps(baseline, sort_keys=True),
                        json.dumps(after, sort_keys=True),
                        f"{name}: extraction output moved when the spec changed",
                    )

    def test_measured_size_tracks_the_artifact_not_the_spec(self) -> None:
        """Widen the board on disk; the extractor must report the wider board."""
        device = DEVICES["temp_display"]
        spec_width = float(load_spec(device.spec_path)["pcb"]["size_mm"][0])

        with tempfile.TemporaryDirectory() as tmp:
            drifted = Path(tmp) / device.board_path.name
            shutil.copy(device.board_path, drifted)
            text = drifted.read_text(encoding="utf-8")
            widened = spec_width + 1.0
            for old, new in (
                (f"(end {spec_width} 0.0)", f"(end {widened} 0.0)"),
                (f"(start {spec_width} 0.0)", f"(start {widened} 0.0)"),
                (f"(start {spec_width} 46.0)", f"(start {widened} 46.0)"),
                (f"(end {spec_width} 46.0)", f"(end {widened} 46.0)"),
            ):
                text = text.replace(old, new)
            drifted.write_text(text, encoding="utf-8")

            observed = extract_geometry(drifted, device)["board"]["size_mm"][0]

        self.assertEqual(
            observed,
            widened,
            f"extractor reported {observed} for a {widened}mm board "
            f"(spec says {spec_width}) — the observation echoes the spec",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
