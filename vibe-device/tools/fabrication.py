from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.pcb_geometry import extract_geometry

SPEC_PATH = ROOT / "spec" / "voice_lamp.yaml"
CIRCUIT_PATH = ROOT / "hardware" / "generated" / "circuit.json"
BOARD_PATH = ROOT / "hardware" / "kicad" / "voice_lamp.kicad_pcb"
SCHEMATIC_PATH = ROOT / "hardware" / "kicad" / "voice_lamp.kicad_sch"
FABRICATION_DIR = ROOT / "hardware" / "generated" / "fab"
BOM_PATH = FABRICATION_DIR / "voice_lamp_bom.csv"
CPL_PATH = FABRICATION_DIR / "voice_lamp_cpl.csv"
MANIFEST_PATH = FABRICATION_DIR / "fabrication_manifest.json"
ERC_REPORT_PATH = FABRICATION_DIR / "kicad-erc.json"
DRC_REPORT_PATH = FABRICATION_DIR / "kicad-drc.json"
GERBERS_DIR = FABRICATION_DIR / "gerbers"

KICAD_CLI = Path(r"C:\Users\hexd\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe")

BOM_FIELDS = (
    "Reference",
    "Value",
    "Description",
    "Footprint",
    "Assembly",
    "MPN",
    "LCSC",
    "Sourcing note",
)
CPL_FIELDS = (
    "Designator",
    "Mid X (mm)",
    "Mid Y (mm)",
    "Rotation (deg)",
    "Layer",
    "Value",
    "Footprint",
)



def load_yaml(path: Path) -> dict[str, Any]:
    import yaml

    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)



def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))



def write_csv(path: Path, fields: Iterable[str], rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(fields), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)



def sourcing_note(reference: str, value: str) -> str:
    notes = {
        "U1": "Manual assembly; verify XIAO ESP32-C3 carrier and socket header dimensions.",
        "U2": "Manual assembly; verify purchased MAX9814 module signal pin order before wiring.",
        "J1": "Manual assembly; select mating JST XH 2-pin horizontal connector for <=300mA LED.",
        "C1": "Manual assembly; select radial 47uF capacitor rated >=10V, D5mm, P2mm.",
        "Q1": "Select AO3400A-compatible SOT-23 NMOS with matching G/S/D pinout.",
        "F1": "Select resettable fuse with 350mA hold current and matching 1206 footprint.",
    }
    return notes.get(reference, f"Select component matching value {value} and footprint.")



def build_bom_rows(
    parts: Iterable[Mapping[str, Any]], manual_refs: set[str]
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for part in sorted(parts, key=lambda item: str(item["ref"])):
        reference = str(part["ref"])
        value = str(part["value"])
        rows.append(
            {
                "Reference": reference,
                "Value": value,
                "Description": str(part.get("description", "")),
                "Footprint": str(part.get("footprint", "")),
                "Assembly": "manual" if reference in manual_refs else "machine",
                "MPN": "",
                "LCSC": "",
                "Sourcing note": sourcing_note(reference, value),
            }
        )
    return rows



def build_cpl_rows(
    placements: Mapping[str, Mapping[str, Any]],
    parts: Iterable[Mapping[str, Any]],
    manual_refs: set[str],
) -> list[dict[str, Any]]:
    part_by_ref = {str(part["ref"]): part for part in parts}
    machine_refs = sorted(set(part_by_ref) - manual_refs)
    missing = [reference for reference in machine_refs if reference not in placements]
    if missing:
        raise ValueError(f"PCB geometry has no placement for machine references: {missing}")

    rows: list[dict[str, Any]] = []
    for reference in machine_refs:
        placement = placements[reference]
        if placement["side"] != "top":
            raise ValueError(f"machine reference {reference} is not on the top side")
        rows.append(
            {
                "Designator": reference,
                "Mid X (mm)": placement["center_mm"][0],
                "Mid Y (mm)": placement["center_mm"][1],
                "Rotation (deg)": placement["rotation_deg"],
                "Layer": placement["side"],
                "Value": part_by_ref[reference]["value"],
                "Footprint": part_by_ref[reference]["footprint"],
            }
        )
    return rows


def run_kicad_erc() -> dict[str, Any]:
    FABRICATION_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(KICAD_CLI), "sch", "erc",
        "--format", "json",
        "--units", "mm",
        "--severity-all",
        "--output", str(ERC_REPORT_PATH),
        str(SCHEMATIC_PATH)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if not ERC_REPORT_PATH.exists():
        raise RuntimeError(f"ERC failed: {result.stderr}")
    
    report = load_json(ERC_REPORT_PATH)
    errors = sum(
        len([v for v in sheet.get("violations", []) if v.get("severity") == "error"])
        for sheet in report.get("sheets", [])
    )
    warnings = sum(
        len([v for v in sheet.get("violations", []) if v.get("severity") == "warning"])
        for sheet in report.get("sheets", [])
    )
    return {"errors": errors, "warnings": warnings, "report_path": str(ERC_REPORT_PATH.relative_to(ROOT)).replace("\\", "/")}


def run_kicad_drc() -> dict[str, Any]:
    FABRICATION_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(KICAD_CLI), "pcb", "drc",
        "--format", "json",
        "--schematic-parity",
        "--units", "mm",
        "--severity-all",
        "--output", str(DRC_REPORT_PATH),
        str(BOARD_PATH)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if not DRC_REPORT_PATH.exists():
        raise RuntimeError(f"DRC failed: {result.stderr}")
    
    report = load_json(DRC_REPORT_PATH)
    errors = len([v for v in report.get("violations", []) if v.get("severity") == "error"])
    warnings = len([v for v in report.get("violations", []) if v.get("severity") == "warning"])
    schematic_parity_warnings = len(report.get("schematic_parity", []))
    return {
        "errors": errors,
        "warnings": warnings,
        "schematic_parity_warnings": schematic_parity_warnings,
        "report_path": str(DRC_REPORT_PATH.relative_to(ROOT)).replace("\\", "/")
    }


def export_gerbers() -> dict[str, Any]:
    GERBERS_DIR.mkdir(parents=True, exist_ok=True)
    
    gerber_cmd = [
        str(KICAD_CLI), "pcb", "export", "gerbers",
        "--output", str(GERBERS_DIR),
        str(BOARD_PATH)
    ]
    gerber_result = subprocess.run(gerber_cmd, capture_output=True, text=True, encoding="utf-8")
    if gerber_result.returncode not in (0, 5):
        raise RuntimeError(f"Gerber export failed: {gerber_result.stderr}")
    
    drill_cmd = [
        str(KICAD_CLI), "pcb", "export", "drill",
        "--format", "excellon",
        "--output", str(GERBERS_DIR),
        str(BOARD_PATH)
    ]
    drill_result = subprocess.run(drill_cmd, capture_output=True, text=True, encoding="utf-8")
    if drill_result.returncode not in (0, 5):
        raise RuntimeError(f"Drill export failed: {drill_result.stderr}")
    
    gerber_files = sorted(GERBERS_DIR.glob("*.g*"))
    drill_files = sorted(GERBERS_DIR.glob("*.drl"))
    
    return {
        "gerber_layers": len(gerber_files),
        "drill_files": len(drill_files),
        "output_dir": str(GERBERS_DIR.relative_to(ROOT)).replace("\\", "/")
    }



def generate_manufacturing_lists() -> dict[str, Any]:
    print("Running KiCad ERC...")
    erc_result = run_kicad_erc()
    print(f"ERC: {erc_result['errors']} errors, {erc_result['warnings']} warnings")
    if erc_result["errors"] > 0:
        raise RuntimeError(f"ERC gate failed: {erc_result['errors']} errors found")
    
    print("Running KiCad DRC...")
    drc_result = run_kicad_drc()
    print(f"DRC: {drc_result['errors']} errors, {drc_result['warnings']} warnings, {drc_result['schematic_parity_warnings']} schematic parity items")
    if drc_result["errors"] > 0:
        raise RuntimeError(f"DRC gate failed: {drc_result['errors']} errors found")
    
    print("Exporting Gerbers and drill files...")
    gerber_result = export_gerbers()
    print(f"Gerbers: {gerber_result['gerber_layers']} layers, {gerber_result['drill_files']} drill files")
    
    spec = load_yaml(SPEC_PATH)
    circuit = load_json(CIRCUIT_PATH)
    geometry = extract_geometry(BOARD_PATH, SPEC_PATH)
    parts = circuit["parts"]
    part_refs = {str(part["ref"]) for part in parts}
    manual_refs = {str(reference) for reference in spec["manufacturing"]["manual_assembly_refs"]}
    unknown_manual_refs = sorted(manual_refs - part_refs)
    if unknown_manual_refs:
        raise ValueError(f"manual assembly references are absent from circuit manifest: {unknown_manual_refs}")

    print("Generating BOM and CPL...")
    bom_rows = build_bom_rows(parts, manual_refs)
    cpl_rows = build_cpl_rows(geometry["placements"], parts, manual_refs)
    write_csv(BOM_PATH, BOM_FIELDS, bom_rows)
    write_csv(CPL_PATH, CPL_FIELDS, cpl_rows)

    manifest = {
        "status": "design_verified_gerber_exported",
        "source_pcb": str(BOARD_PATH.relative_to(ROOT)).replace("\\", "/"),
        "source_circuit": str(CIRCUIT_PATH.relative_to(ROOT)).replace("\\", "/"),
        "bom": str(BOM_PATH.relative_to(ROOT)).replace("\\", "/"),
        "cpl": str(CPL_PATH.relative_to(ROOT)).replace("\\", "/"),
        "component_count": len(bom_rows),
        "machine_placement_count": len(cpl_rows),
        "manual_assembly_refs": sorted(manual_refs),
        "mpn_bound": False,
        "lcsc_bound": False,
        "kicad_erc": erc_result,
        "kicad_drc": drc_result,
        "gerbers": gerber_result,
        "note": "Populate MPN/LCSC after selecting purchasable parts; verify U2 module pin order against the actual module.",
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(generate_manufacturing_lists(), ensure_ascii=False))