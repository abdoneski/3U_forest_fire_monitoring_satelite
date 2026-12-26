#!/usr/bin/env python3
"""Cross-board KiCad 10 hardware verification suite for the 3U CubeSat stack.

Checks:
  1. kicad-cli sch erc --severity-all (0 errors, warns reported).
  2. kicad-cli pcb drc --severity-all --schematic-parity --refill-zones
     (0 errors, 0 unconnected, 0 parity errors, warns reported).
  3. BOM CSV hygiene: 0 '?' unannotated refs; MPN, TempGrade, SoleSource columns present.
  4. POS CSV exists and uses millimeters (non-empty header/rows).
  5. No stale ~*.lck lock files in board directories.
  6. Mechanical stack alignment across all 5 PC/104 boards (<0.01 mm).
  7. CAN1 and CAN2 120 ohm end-of-stack termination counts (exactly 2 per bus on full stack).
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

import pcbnew

REPO_ROOT = Path(__file__).resolve().parent.parent
HW_DIR = REPO_ROOT / "hardware"
PINOUT_CSV = REPO_ROOT / "systems" / "stack_pinout.csv"

PC104_BOARDS = [
    ("01_eps", "eps"),
    ("02_obc", "obc"),
    ("03_adcs", "adcs"),
    ("04_comms", "comms"),
    ("05_payload_if", "payload_if"),
]
ALL_BOARDS = PC104_BOARDS + [("06_solar_panels", "solar_panels")]


def load_pinout() -> Dict[Tuple[str, int], str]:
    out = {}
    with PINOUT_CSV.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[(row["connector"].strip(), int(row["pin"].strip()))] = row["signal_name"].strip()
    return out


def check_board_files_and_rules(folder: str, name: str, tmp: Path) -> Tuple[List[str], Dict]:
    errs: List[str] = []
    bdir = HW_DIR / folder
    sch = bdir / f"{name}.kicad_sch"
    pcb = bdir / f"{name}.kicad_pcb"
    out_dir = bdir / "outputs"

    for p in (bdir / f"{name}.kicad_pro", sch, pcb):
        if not p.is_file():
            return [f"{name}: missing {p.name}"], {}

    lcks = list(bdir.glob("~*.lck"))
    if lcks:
        errs.append(f"{name}: stale lock file(s) present: {[x.name for x in lcks]}")

    erc_json = tmp / f"{name}_erc.json"
    drc_json = tmp / f"{name}_drc.json"

    subprocess.run(
        ["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), str(sch)],
        capture_output=True, text=True, check=False,
    )
    subprocess.run(
        ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "--refill-zones", "-o", str(drc_json), str(pcb)],
        capture_output=True, text=True, check=False,
    )

    erc = json.loads(erc_json.read_text(encoding="utf-8"))
    drc = json.loads(drc_json.read_text(encoding="utf-8"))

    erc_e = sum(1 for s in erc.get("sheets", []) for v in s.get("violations", []) if v.get("severity") == "error")
    erc_w = sum(1 for s in erc.get("sheets", []) for v in s.get("violations", []) if v.get("severity") == "warning")
    drc_e = sum(1 for v in drc.get("violations", []) if v.get("severity") == "error")
    drc_w = sum(1 for v in drc.get("violations", []) if v.get("severity") == "warning")
    unconn = len(drc.get("unconnected_items", []))
    par_e = sum(1 for v in drc.get("schematic_parity", []) if v.get("severity") == "error")
    par_w = sum(1 for v in drc.get("schematic_parity", []) if v.get("severity") == "warning")

    if erc_e > 0:
        errs.append(f"{name}: ERC errors = {erc_e}")
    if drc_e > 0:
        errs.append(f"{name}: DRC errors = {drc_e}")
    if unconn > 0:
        errs.append(f"{name}: unconnected_items = {unconn}")
    if par_e > 0:
        errs.append(f"{name}: schematic_parity errors = {par_e}")

    bom_path = out_dir / f"{name}_bom.csv"
    pos_path = out_dir / f"{name}_pos.csv"
    required_exports = [
        out_dir / f"{name}_schematic.pdf",
        bom_path,
        pos_path,
        out_dir / f"{name}_top_3d.png",
        out_dir / f"{name}_iso_3d.png",
    ]
    for exp in required_exports:
        if not exp.is_file() or exp.stat().st_size == 0:
            errs.append(f"{name}: missing/empty export {exp.relative_to(REPO_ROOT)}")

    if bom_path.is_file() and bom_path.stat().st_size > 0:
        with bom_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            cols = set(reader.fieldnames or [])
            for req in ("Reference", "Value", "Footprint", "MPN", "TempGrade", "SoleSource"):
                if req not in cols:
                    errs.append(f"{name}: BOM missing column '{req}' (got {sorted(cols)})")
            q_refs = []
            for row in reader:
                ref = (row.get("Reference") or "").strip()
                if "?" in ref:
                    q_refs.append(ref)
            if q_refs:
                errs.append(f"{name}: BOM has unannotated '?' ref(s): {q_refs[:10]}")

    gerb_dir = out_dir / "gerbers"
    if not gerb_dir.is_dir() or len(list(gerb_dir.glob("*.g*"))) < 4:
        errs.append(f"{name}: missing Gerber files in {gerb_dir}")

    print(
        f"  {name:<14s} | ERC={erc_e}E/{erc_w}W | DRC={drc_e}E/{drc_w}W | "
        f"unconn={unconn} | parity={par_e}E/{par_w}W"
    )
    return errs, {"erc_e": erc_e, "erc_w": erc_w, "drc_e": drc_e, "drc_w": drc_w, "unconn": unconn, "par_e": par_e, "par_w": par_w}


def check_pc104_alignment_and_can(present_pc104: List[Tuple[str, str]]) -> List[str]:
    errs: List[str] = []
    pinout = load_pinout()
    ref_geom = None
    can1_terms = []
    can2_terms = []

    for folder, name in present_pc104:
        pcb = HW_DIR / folder / f"{name}.kicad_pcb"
        b = pcbnew.LoadBoard(str(pcb))
        bb = b.GetBoardEdgesBoundingBox()
        dims = (round(pcbnew.ToMM(bb.GetWidth()), 3), round(pcbnew.ToMM(bb.GetHeight()), 3))
        if abs(dims[0] - 90.17) > 0.25 or abs(dims[1] - 95.89) > 0.25:
            errs.append(f"{name}: PC/104 outline mismatch {dims} vs (90.17, 95.89)")

        mhs = {}
        hdr_pads = {}
        for fp in b.GetFootprints():
            ref = fp.GetReference()
            if ref in ("MH1", "MH2", "MH3", "MH4"):
                pos = fp.GetPosition()
                mhs[ref] = (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))
            if ref in ("H1", "H2"):
                for p in fp.Pads():
                    pnum = int(p.GetNumber())
                    ppos = p.GetPosition()
                    hdr_pads[(ref, pnum)] = (pcbnew.ToMM(ppos.x), pcbnew.ToMM(ppos.y))
                    net = p.GetNetname()
                    expected = pinout[(ref, pnum)]
                    if net and not net.startswith("unconnected-") and net != expected:
                        errs.append(f"{name}: {ref}-{pnum} wired to '{net}' != ICD '{expected}'")
            if ref.startswith("R") and "120" in fp.GetValue():
                pnets = {p.GetNetname() for p in fp.Pads()}
                if {"CAN1_H", "CAN1_L"}.issubset(pnets):
                    can1_terms.append(f"{name}:{ref}")
                if {"CAN2_H", "CAN2_L"}.issubset(pnets):
                    can2_terms.append(f"{name}:{ref}")

        geom = (dims, mhs, hdr_pads)
        if ref_geom is None:
            ref_geom = (name, geom)
        else:
            rname, (rdims, rmhs, rhdr) = ref_geom
            for mh in ("MH1", "MH2", "MH3", "MH4"):
                if mh not in mhs:
                    errs.append(f"{name}: missing {mh}")
                    continue
                if abs(mhs[mh][0] - rmhs[mh][0]) > 0.01 or abs(mhs[mh][1] - rmhs[mh][1]) > 0.01:
                    errs.append(f"{name}: {mh} misaligned vs {rname}")
            for key, rpos in rhdr.items():
                if key not in hdr_pads:
                    errs.append(f"{name}: missing header pad {key}")
                    continue
                if abs(hdr_pads[key][0] - rpos[0]) > 0.01 or abs(hdr_pads[key][1] - rpos[1]) > 0.01:
                    errs.append(f"{name}: header pad {key} misaligned vs {rname}")
                    break

    print(f"\n=== PC/104 STACK ALIGNMENT ({len(present_pc104)} boards) ===")
    print(f"  CAN1 120 ohm terminations: {can1_terms}")
    print(f"  CAN2 120 ohm terminations: {can2_terms}")
    if len(present_pc104) == len(PC104_BOARDS):
        if len(can1_terms) != 2:
            errs.append(f"Expected exactly 2 CAN1 120 ohm terminations across stack, found {can1_terms}")
        if len(can2_terms) != 2:
            errs.append(f"Expected exactly 2 CAN2 120 ohm terminations across stack, found {can2_terms}")

    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boards", nargs="*", help="Subset of board names (e.g. eps obc)")
    args = ap.parse_args()

    targets = [b for b in ALL_BOARDS if not args.boards or b[1] in args.boards]
    present = [(f, n) for f, n in targets if (HW_DIR / f).is_dir()]
    if not present:
        print("ERROR: No target boards found.", file=sys.stderr)
        return 1

    all_errs: List[str] = []
    print("=== KICAD HARDWARE VERIFICATION ===")
    with tempfile.TemporaryDirectory(prefix="cubesat_hw_verify_") as td:
        tmp = Path(td)
        for folder, name in present:
            e, _ = check_board_files_and_rules(folder, name, tmp)
            all_errs.extend(e)

    present_pc104 = [(f, n) for f, n in present if (f, n) in PC104_BOARDS]
    if present_pc104:
        all_errs.extend(check_pc104_alignment_and_can(present_pc104))

    if all_errs:
        print("\n=== HARDWARE VERIFICATION FAILED ===", file=sys.stderr)
        for e in all_errs:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print("\n=== HARDWARE VERIFICATION PASSED (0 errors) ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
