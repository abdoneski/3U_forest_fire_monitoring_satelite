#!/usr/bin/env python3
"""Reusable KiCad 10 project, schematic, 4-layer PCB, integer-grid A* router & exporter.

Designed for the 3U Wildfire-Monitoring CubeSat project:
- Parses official KiCad 10 `.kicad_sym` symbols (including `extends` inheritance)
  to guarantee datasheet-accurate pin numbers, names, and TRUE electrical pin types.
- Validates strict numeric-suffixed reference designators (`^[A-Z]+[0-9]+$`) so
  `kicad-cli sch export bom` produces zero `?` unannotated designators.
- Auto-inserts `power:PWR_FLAG` symbols on undriven power rails so unblinded
  `kicad-cli sch erc --severity-all` passes with 0 errors and 0 warnings.
- Syncs canonical net names and BOM fields (`MPN`, `TempGrade`, `SoleSource`) from
  the exported KiCad netlist into the PCB for 0 parity errors and 0 warnings.
- Embeds a 4-layer Isola 370HR, 2 oz (0.070 mm) copper, ENIG stackup and runs a
  geometric power-track widening pass (`_fatten_power_tracks`) after A* routing.
"""

from __future__ import annotations

import csv
import heapq
import json
import math
import re
import subprocess
import tempfile
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pcbnew

FP_ROOT = Path("/usr/share/kicad/footprints")
SYM_ROOT = Path("/usr/share/kicad/symbols")
REPO_ROOT = Path(__file__).resolve().parent.parent
STACK_PINOUT_CSV = REPO_ROOT / "systems" / "stack_pinout.csv"

# Locked PC/104 mechanical standard coordinates (mm) across all 5 stack boards
PC104_ORIGIN_X = 100.0
PC104_ORIGIN_Y = 100.0
PC104_W = 90.17
PC104_H = 95.89

PC104_MH = {
    "MH1": (105.08, 105.08),
    "MH2": (185.09, 105.08),
    "MH3": (105.08, 190.81),
    "MH4": (185.09, 190.81),
}

# PinSocket_2x26_P2.54mm_Vertical has origin at Pad 1 and extends +63.50 mm when rotated 90 deg.
PC104_H1_POS = (113.335, 108.50)
PC104_H1_ROT = 90.0
PC104_H2_POS = (113.335, 116.50)
PC104_H2_ROT = 90.0

REF_RE = re.compile(r"^[A-Z]+[0-9]+$")

# Qualified AEC-Q200 / industrial ordering codes for passives so zero BOM rows have MPN == Value
_DEFAULT_PASSIVE_MPN: Dict[str, str] = {
    "0.01R_1206": "WSL1206R0100FEA", "0.02R_1206": "WSL1206R0200FEA", "0.05R_1206": "WSL1206R0500FEA",
    "33R_1pct": "RC0603FR-0733RL", "100R": "RC0603FR-07100RL", "100R_1pct": "RC0603FR-07100RL",
    "120R_1pct": "RC0603FR-07120RL", "499R_1pct": "RC0603FR-07499RL", "590R_1pct": "RC0603FR-07590RL",
    "681R_1pct": "RC0603FR-07681RL", "732R_1pct": "RC0603FR-07732RL", "887R_1pct": "RC0603FR-07887RL",
    "1.10k_1pct": "RC0603FR-071K1L", "3.3k_1pct": "RC0603FR-073K3L", "5.11k_1pct": "RC0603FR-075K11L",
    "10k_1pct": "RC0603FR-0710KL", "10k_NTC": "NCP18XH103F03RB", "15k_1pct": "RC0603FR-0715KL",
    "26.7k_1pct": "RC0603FR-0726K7L", "27.4k_1pct": "RC0603FR-0727K4L", "31.6k_1pct": "RC0603FR-0731K6L",
    "38.3k_1pct": "RC0603FR-0738K3L", "42.2k_1pct": "RC0603FR-0742K2L", "47k": "RC0603FR-0747KL",
    "49.9k_1pct": "RC0603FR-0749K9L", "52.3k_1pct": "RC0603FR-0752K3L", "64.9k_1pct": "RC0603FR-0764K9L",
    "86.6k_1pct": "RC0603FR-0786K6L", "100k": "RC0603FR-07100KL", "100k_1pct": "RC0603FR-07100KL",
    "113k_1pct": "RC0603FR-07113KL", "162k_1pct": "RC0603FR-07162KL", "165k_1pct": "RC0603FR-07165KL",
    "255k_1pct": "RC0603FR-07255KL", "316k_1pct": "RC0603FR-07316KL", "330k_1pct": "RC0603FR-07330KL",
    "332k_1pct": "RC0603FR-07332KL", "402k_1pct": "RC0603FR-07402KL", "432k_1pct": "RC0603FR-07432KL",
    "1M_0805": "CRCW08051M00FKEA", "100R_2W_2512": "CRCW2512100RJNEG",
    "6.8pF_50V_C0G": "GCM1885C1H6R8CA16D", "7.5pF_50V_C0G": "GCM1885C1H7R5CA16D",
    "12pF_50V_C0G": "GCM1885C1H120JA16D", "13pF_50V_C0G": "GCM1885C1H130JA16D",
    "18pF_50V_C0G": "GCM1885C1H180JA16D", "27pF_50V_C0G": "GCM1885C1H270JA16D",
    "47pF_50V_C0G": "GCM1885C1H470JA16D", "100pF_50V_C0G": "GCM1885C1H101JA16D",
    "4.7nF_25V_X7R": "GCM188R71E472KA37D", "10nF_25V_X7R": "GCM188R71E103KA37D",
    "10nF_100V_X7R": "GCM21BR72A103KA37L", "100nF_25V_X7R": "GCM188R71E104KA57D",
    "1uF_16V_X7R": "GCM188R71C105KA64D", "1uF_25V_X7R": "GCM21BR71E105KA56L",
    "4.7uF_16V_X7R": "GCM21BR71C475KA73L", "10uF_16V_X7R": "GCM21BR71C106KE15L",
    "10uF_25V_X7R": "GCM31CR71E106KA56L", "10uF_50V_X7R": "GCM32ER71H106KA12L",
    "22uF_25V_X7R": "GRM31CR71E226KE15L",
}

_SOLE_SOURCE_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("STM32", "Yes (ST)"),
    ("MB85RS", "Yes (Infineon/RAMXEED)"),
    ("LT3652", "Yes (ADI)"),
    ("TPS", "Yes (TI)"),
    ("INA", "Yes (TI)"),
    ("TCA", "Yes (TI)"),
    ("AX5043", "Yes (onsemi)"),
    ("AT86RF233", "Yes (Microchip)"),
    ("MCP", "Yes (Microchip)"),
    ("BMI088", "Yes (Bosch)"),
    ("LIS3MDL", "Yes (ST)"),
    ("W25Q128", "No (Winbond/ISSI/GD)"),
)
_FP_CACHE: Dict[str, pcbnew.FOOTPRINT] = {}
_PADS_CACHE: Dict[str, List[str]] = {}
_DIMS_CACHE: Dict[Tuple[str, float, float], Tuple[float, float, float, float]] = {}
_SYM_LIB_CACHE: Dict[str, Dict[str, list]] = {}
_SYM_INFO_CACHE: Dict[str, dict] = {}

BIG_BLOCK = 1000000000
VALID_PIN_TYPES = {
    "input", "output", "bidirectional", "tri_state", "passive",
    "free", "unspecified", "power_in", "power_out", "open_collector",
    "open_emitter", "no_connect",
}


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"cubesat-3u-wildfire.{seed}"))


def snap(val: float, grid: float = 2.54) -> float:
    return round(round(val / grid) * grid, 4)


def _parse_sexp(text: str) -> list:
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+', text)
    stack: List[list] = [[]]
    for tok in tokens:
        if tok == "(":
            lst: list = []
            stack[-1].append(lst)
            stack.append(lst)
        elif tok == ")":
            stack.pop()
        else:
            if tok.startswith('"') and tok.endswith('"'):
                tok = tok[1:-1].replace('\\"', '"').replace("\\\\", "\\")
            stack[-1].append(tok)
    return stack[0][0]


def load_official_kicad_symbol(lib_sym_id: str) -> dict:
    """Parse an official KiCad 10 symbol (`Lib:Name`) from `/usr/share/kicad/symbols/`."""
    if lib_sym_id in _SYM_INFO_CACHE:
        return _SYM_INFO_CACHE[lib_sym_id]

    if ":" not in lib_sym_id:
        raise ValueError(f"Invalid lib_symbol '{lib_sym_id}', expected 'Library:SymbolName'")
    lib_name, sym_name = lib_sym_id.split(":", 1)

    if lib_name not in _SYM_LIB_CACHE:
        sym_path = SYM_ROOT / f"{lib_name}.kicad_sym"
        if not sym_path.is_file():
            raise FileNotFoundError(f"Official KiCad symbol library not found: {sym_path}")
        tree = _parse_sexp(sym_path.read_text(encoding="utf-8"))
        _SYM_LIB_CACHE[lib_name] = {
            it[1]: it for it in tree[1:] if isinstance(it, list) and it and it[0] == "symbol"
        }

    syms = _SYM_LIB_CACHE[lib_name]
    if sym_name not in syms:
        raise KeyError(f"Symbol '{sym_name}' not found in {lib_name}.kicad_sym")

    node = syms[sym_name]
    props: Dict[str, str] = {}
    ext: Optional[str] = None
    for sub in node[2:]:
        if isinstance(sub, list) and sub:
            if sub[0] == "extends":
                ext = sub[1]
            elif sub[0] == "property" and len(sub) >= 3:
                props[sub[1]] = sub[2]

    pnode = syms[ext] if ext else node
    for sub in pnode[2:]:
        if isinstance(sub, list) and sub and sub[0] == "property" and len(sub) >= 3:
            if sub[1] not in props or not props[sub[1]]:
                props[sub[1]] = sub[2]

    pin_names: Dict[str, str] = {}
    pin_types: Dict[str, str] = {}

    def walk_pins(items: list) -> None:
        for x in items:
            if isinstance(x, list) and x:
                if x[0] == "pin" and len(x) >= 2:
                    ptype = x[1] if x[1] in VALID_PIN_TYPES else "passive"
                    pnm, pnum = "", ""
                    for c in x[2:]:
                        if isinstance(c, list) and c:
                            if c[0] == "name" and len(c) >= 2:
                                pnm = c[1]
                            elif c[0] == "number" and len(c) >= 2:
                                pnum = c[1]
                    if pnum:
                        pin_names[pnum] = pnm or f"P{pnum}"
                        pin_types[pnum] = ptype
                elif x[0] == "symbol":
                    walk_pins(x[2:])

    walk_pins(pnode[2:])
    info = {
        "footprint": props.get("Footprint", ""),
        "datasheet": props.get("Datasheet", "~"),
        "description": props.get("Description", ""),
        "pin_names": pin_names,
        "pin_types": pin_types,
    }
    _SYM_INFO_CACHE[lib_sym_id] = info
    return info


def load_stack_pinout() -> Dict[Tuple[str, int], str]:
    mapping: Dict[Tuple[str, int], str] = {}
    with STACK_PINOUT_CSV.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            mapping[(row["connector"].strip(), int(row["pin"].strip()))] = row["signal_name"].strip()
    return mapping


def _load_cached_fp(fp_id: str) -> pcbnew.FOOTPRINT:
    if fp_id not in _FP_CACHE:
        lib_name, fp_name = fp_id.split(":", 1)
        fp = pcbnew.FootprintLoad(str(FP_ROOT / f"{lib_name}.pretty"), fp_name)
        if fp is None:
            raise FileNotFoundError(f"Footprint not found: {fp_id}")
        _FP_CACHE[fp_id] = fp
    return _FP_CACHE[fp_id]


def get_footprint_pads(fp_id: str) -> List[str]:
    """Return sorted unique non-empty copper pad numbers from a KiCad footprint."""
    if fp_id in _PADS_CACHE:
        return list(_PADS_CACHE[fp_id])
    fp = _load_cached_fp(fp_id)
    seen: List[str] = []
    for p in fp.Pads():
        num = p.GetNumber().strip()
        if num and num not in seen:
            seen.append(num)

    def sort_key(s: str):
        try:
            return (0, int(s), s)
        except ValueError:
            return (1, 0, s)

    res = sorted(seen, key=sort_key)
    _PADS_CACHE[fp_id] = res
    return list(res)


@dataclass
class Component:
    ref: str
    value: str
    footprint: str = ""
    group: str = "MISC"
    pins: Dict[str, str] = field(default_factory=dict)  # pad_num -> net_name ("" = NC)
    pin_names: Dict[str, str] = field(default_factory=dict)
    pin_types: Dict[str, str] = field(default_factory=dict)
    lib_symbol: Optional[str] = None
    description: str = ""
    datasheet: str = "~"
    in_bom: bool = True
    on_board: bool = True
    pcb_pos: Optional[Tuple[float, float]] = None
    pcb_rot: float = 0.0
    pcb_layer: str = "F.Cu"
    mpn: str = ""
    temp_grade: str = "-40C to +85C"
    sole_source: str = "No"
    sym_uuid: str = ""
    all_pads: List[str] = field(default_factory=list)


@dataclass
class BoardSpec:
    name: str
    title: str
    rev: str
    out_dir: Path
    board_w: float = PC104_W
    board_h: float = PC104_H
    origin_x: float = PC104_ORIGIN_X
    origin_y: float = PC104_ORIGIN_Y
    is_pc104: bool = True
    in1_net: str = "GND"
    in2_net: str = "3V3_AO"
    copper_layers: int = 6
    power_nets: Set[str] = field(default_factory=set)
    hv_nets: Set[str] = field(default_factory=set)
    pcb_zones: Dict[str, Tuple[float, float, float, float]] = field(default_factory=dict)
    components: List[Component] = field(default_factory=list)
    custom_mh: Optional[Dict[str, Tuple[float, float]]] = None
    mh_footprint: str = "MountingHole:MountingHole_3.2mm_M3"
    silk_notes: List[Tuple[float, float, str, float]] = field(default_factory=list)
    # 6-layer (PC/104) or 4-layer (solar panels) Isola 370HR, ENIG, IPC Class 3 <=8:1 via aspect ratio
    clearance_mm: float = 0.10
    signal_width_mm: float = 0.10
    power_width_mm: float = 0.50
    hv_width_mm: float = 0.80
    power_clearance_mm: float = 0.15
    hv_clearance_mm: float = 0.25
    via_size_mm: float = 0.40
    via_drill_mm: float = 0.20
    hole_clearance_mm: float = 0.15
    hole_to_hole_mm: float = 0.18
    edge_clearance_mm: float = 0.50
    # Track already-auto-numbered prefixes to ensure unique refs
    _seen_refs: Set[str] = field(default_factory=set)

    def add(self, comp: Component) -> Component:
        if not REF_RE.match(comp.ref):
            raise ValueError(
                f"{self.name}: reference '{comp.ref}' must match ^[A-Z]+[0-9]+$ "
                f"(no underscores or trailing letters) to avoid '?' BOM entries!"
            )
        if comp.ref in self._seen_refs:
            raise ValueError(f"{self.name}: duplicate reference '{comp.ref}'")
        self._seen_refs.add(comp.ref)

        if comp.lib_symbol:
            info = load_official_kicad_symbol(comp.lib_symbol)
            if not comp.footprint:
                comp.footprint = info["footprint"]
            if not comp.footprint:
                raise ValueError(f"{self.name}:{comp.ref} ({comp.lib_symbol}) has no default footprint; pass explicitly")
            merged_names = dict(info["pin_names"])
            merged_names.update(comp.pin_names)
            comp.pin_names = merged_names
            merged_types = dict(info["pin_types"])
            merged_types.update(comp.pin_types)
            comp.pin_types = merged_types
            if not comp.description:
                comp.description = info["description"]
            if comp.datasheet == "~" and info["datasheet"]:
                comp.datasheet = info["datasheet"]
            # Forbid wiring any official `no_connect` pin to a net
            for pnum, net in comp.pins.items():
                if net.strip() and comp.pin_types.get(pnum) == "no_connect":
                    raise ValueError(
                        f"{self.name}:{comp.ref} ({comp.lib_symbol}) attempts to wire NC pin {pnum} "
                        f"({comp.pin_names.get(pnum, '')}) to '{net}'"
                    )

        comp.all_pads = get_footprint_pads(comp.footprint)
        comp.sym_uuid = det_uuid(f"{self.name}.sym.{comp.ref}")
        unknown = set(comp.pins.keys()) - set(comp.all_pads)
        if unknown:
            raise ValueError(
                f"{self.name}:{comp.ref} ({comp.footprint}) specifies unknown pin(s) {sorted(unknown)}; "
                f"valid pads are {comp.all_pads}"
            )
        # Ensure official symbol pin count matches footprint pads if lib_symbol given
        if comp.lib_symbol:
            sym_only = set(comp.pin_types.keys()) - set(comp.all_pads)
            if sym_only:
                raise ValueError(
                    f"{self.name}:{comp.ref} ({comp.lib_symbol} vs {comp.footprint}): "
                    f"symbol pin(s) {sorted(sym_only)} missing from footprint pads {comp.all_pads}"
                )
        if not comp.mpn or comp.mpn == comp.value:
            comp.mpn = _DEFAULT_PASSIVE_MPN.get(comp.value, comp.mpn or comp.value)
        if comp.sole_source == "No":
            for pref, label in _SOLE_SOURCE_PREFIXES:
                if comp.mpn.startswith(pref):
                    comp.sole_source = label
                    break
        self.components.append(comp)
        return comp

    def add_pc104_headers(self, used_nets: Optional[Set[str]] = None) -> None:
        pinout = load_stack_pinout()
        for conn, pos, rot in (("H1", PC104_H1_POS, PC104_H1_ROT), ("H2", PC104_H2_POS, PC104_H2_ROT)):
            pins: Dict[str, str] = {}
            pnames: Dict[str, str] = {}
            ptypes: Dict[str, str] = {}
            for p in range(1, 53):
                net = pinout[(conn, p)]
                pnames[str(p)] = net
                ptypes[str(p)] = "passive"
                if used_nets is None or net in used_nets or net == "GND":
                    if net.startswith("SPARE_") or net.startswith("RESERVED_"):
                        pins[str(p)] = ""
                    else:
                        pins[str(p)] = net
                else:
                    pins[str(p)] = ""
            self.add(Component(
                ref=conn,
                value=f"PC104_{conn}_2x26",
                footprint="Connector_PinSocket_2.54mm:PinSocket_2x26_P2.54mm_Vertical",
                group="PC104_STACK",
                pins=pins,
                pin_names=pnames,
                pin_types=ptypes,
                description=f"PC/104 stacking connector {conn} (Samtec ESQ-126-14-G-D)",
                mpn="ESQ-126-14-G-D",
                temp_grade="-55C to +125C",
                sole_source="No",
                pcb_pos=pos,
                pcb_rot=rot,
            ))

    def add_mounting_holes(self) -> None:
        mhs = self.custom_mh if self.custom_mh is not None else PC104_MH
        for ref, pos in mhs.items():
            self.add(Component(
                ref=ref,
                value="M3_MountingHole",
                footprint=self.mh_footprint,
                group="MECHANICAL",
                pins={},
                description="Mechanical mounting hole (M3)",
                mpn="NPTH_M3",
                in_bom=False,
                on_board=True,
                pcb_pos=pos,
                pcb_rot=0.0,
            ))


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def validate_single_pin_nets(spec: BoardSpec, strict: bool = True) -> List[str]:
    """Ensure every non-empty net connects to >= 2 pins across the board."""
    counts: Counter[str] = Counter()
    where: Dict[str, List[str]] = {}
    for c in spec.components:
        for pnum, net in c.pins.items():
            n = net.strip()
            if not n:
                continue
            counts[n] += 1
            where.setdefault(n, []).append(f"{c.ref}.{pnum}")
    singles = [f"{n} (only {where[n][0]})" for n, cnt in sorted(counts.items()) if cnt == 1]
    if singles and strict:
        raise ValueError(f"{spec.name}: single-pin net(s) detected: {singles}")
    return singles


def write_kicad_pro(spec: BoardSpec) -> Path:
    pro_path = spec.out_dir / f"{spec.name}.kicad_pro"
    hv_list = sorted(spec.hv_nets)
    pwr_list = sorted(spec.power_nets - spec.hv_nets)
    netclass_assignments = {}
    for n in hv_list:
        netclass_assignments[n] = ["HV_VBAT"]
    for n in pwr_list:
        netclass_assignments[n] = ["POWER"]

    data = {
        "board": {
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.12,
                    "copper_line_width": spec.signal_width_mm,
                    "copper_text_size_h": 1.0,
                    "copper_text_size_v": 1.0,
                    "copper_text_thickness": 0.15,
                    "silk_line_width": 0.12,
                    "silk_text_size_h": 0.85,
                    "silk_text_size_v": 0.85,
                    "silk_text_thickness": 0.14,
                },
                "diff_pair_dimensions": [],
                "drc_exclusions": [],
                "rules": {
                    "allow_blind_buried_vias": False,
                    "allow_microvias": False,
                    "max_error": 0.005,
                    "min_clearance": spec.clearance_mm,
                    "min_copper_edge_clearance": spec.edge_clearance_mm,
                    "min_hole_clearance": spec.hole_clearance_mm,
                    "min_hole_to_hole": spec.hole_to_hole_mm,
                    "min_microvia_diameter": 0.2,
                    "min_microvia_drill": 0.1,
                    "min_resolved_spokes": 1,
                    "min_silk_clearance": 0.0,
                    "min_through_hole_diameter": 0.20,
                    "min_track_width": 0.10,
                    "min_via_annular_width": 0.10,
                    "min_via_diameter": 0.40,
                    "solder_mask_min_width": 0.0,
                    "solder_mask_to_copper_clearance": 0.0,
                    "use_height_for_length_calcs": True,
                },
                "track_widths": [0.0, 0.10, 0.12, 0.25, 0.50, 0.80],
                "via_dimensions": [
                    {"diameter": 0.0, "drill": 0.0},
                    {"diameter": spec.via_size_mm, "drill": spec.via_drill_mm},
                ],
            }
        },
        "boards": [],
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": f"{spec.name}.kicad_pro", "version": 3},
        "net_settings": {
            "classes": [
                {
                    "bus_width": 12,
                    "clearance": spec.clearance_mm,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "Default",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "priority": 2147483647,
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": spec.signal_width_mm,
                    "via_diameter": spec.via_size_mm,
                    "via_drill": spec.via_drill_mm,
                    "wire_width": 6,
                },
                {
                    "bus_width": 12,
                    "clearance": spec.clearance_mm,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "POWER",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "priority": 2,
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": spec.power_width_mm,
                    "via_diameter": spec.via_size_mm,
                    "via_drill": spec.via_drill_mm,
                    "wire_width": 10,
                },
                {
                    "bus_width": 12,
                    "clearance": spec.clearance_mm,
                    "diff_pair_gap": 0.25,
                    "diff_pair_via_gap": 0.25,
                    "diff_pair_width": 0.2,
                    "line_style": 0,
                    "microvia_diameter": 0.3,
                    "microvia_drill": 0.1,
                    "name": "HV_VBAT",
                    "pcb_color": "rgba(0, 0, 0, 0.000)",
                    "priority": 1,
                    "schematic_color": "rgba(0, 0, 0, 0.000)",
                    "track_width": spec.hv_width_mm,
                    "via_diameter": spec.via_size_mm,
                    "via_drill": spec.via_drill_mm,
                    "wire_width": 12,
                },
            ],
            "meta": {"version": 4},
            "netclass_assignments": netclass_assignments,
        },
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {
            "drawing": {
                "dashed_lines_dash_length_ratio": 12.0,
                "dashed_lines_gap_length_ratio": 3.0,
                "default_line_thickness": 6.0,
                "default_text_size": 50.0,
                "intersheets_ref_own_page": False,
                "intersheets_ref_prefix": "",
                "intersheets_ref_short": False,
                "intersheets_ref_show": False,
                "intersheets_ref_suffix": "",
                "junction_size_choice": 3,
                "label_size_ratio": 0.375,
                "pin_symbol_size": 25.0,
                "text_offset_ratio": 0.15,
            },
            "erc_exclusions": [],
            "meta": {"version": 1},
            "ngspice": {},
            "page_layout_descr_file": "",
            "plot_directory": "",
        },
        "sheets": [[det_uuid(f"{spec.name}.root_sheet"), "Root"]],
        "text_variables": {},
    }
    pro_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return pro_path


def _symbol_lib_entry(sym_name: str, comp: Component):
    pads = comp.all_pads
    n = len(pads)
    pin_len = 2.54
    pitch = 2.54
    pin_map: Dict[str, Tuple[float, float, int]] = {}

    if n == 0:
        w_half = 5.08
        h_half = 2.54
    elif n <= 2:
        w_half = 5.08
        h_half = 2.54
        if n == 1:
            pin_map[pads[0]] = (-w_half - pin_len, 0.0, 0)
        else:
            pin_map[pads[0]] = (-w_half - pin_len, 0.0, 0)
            pin_map[pads[1]] = (w_half + pin_len, 0.0, 180)
    else:
        left_count = (n + 1) // 2
        right_count = n - left_count
        rows = max(left_count, right_count)
        max_name_len = max((len(comp.pin_names.get(p, f"P{p}")) for p in pads), default=2)
        w_half = max(7.62, snap(max_name_len * 0.72 + 2.54, 2.54))
        h_half = snap((rows + 1) * pitch / 2.0, 2.54)
        top_y = snap((rows - 1) * pitch / 2.0, 2.54)
        for i in range(left_count):
            py = round(top_y - i * pitch, 4)
            pin_map[pads[i]] = (-w_half - pin_len, py, 0)
        for i in range(right_count):
            py = round(top_y - i * pitch, 4)
            pin_map[pads[left_count + i]] = (w_half + pin_len, py, 180)

    pin_lines = []
    for pnum, (px, py, ang) in pin_map.items():
        pname = _esc(comp.pin_names.get(pnum, f"P{pnum}"))
        ptype = comp.pin_types.get(pnum, "passive")
        if ptype not in VALID_PIN_TYPES:
            ptype = "passive"
        pin_lines.append(
            f'\t\t\t\t(pin {ptype} line (at {px:.4f} {py:.4f} {ang}) (length {pin_len:.4f})\n'
            f'\t\t\t\t\t(name "{pname}" (effects (font (size 1.016 1.016))))\n'
            f'\t\t\t\t\t(number "{_esc(pnum)}" (effects (font (size 1.016 1.016))))\n'
            f'\t\t\t\t)'
        )

    sub_name = _esc(sym_name.split(":", 1)[1])
    ref_y = round(h_half + 1.905, 4)
    val_y = round(-h_half - 1.905, 4)
    ref_prefix = comp.ref.rstrip("0123456789") or "U"

    sexpr = (
        f'\t\t(symbol "{_esc(sym_name)}"\n'
        f'\t\t\t(exclude_from_sim no)\n'
        f'\t\t\t(in_bom {"yes" if comp.in_bom else "no"})\n'
        f'\t\t\t(on_board {"yes" if comp.on_board else "no"})\n'
        f'\t\t\t(property "Reference" "{_esc(ref_prefix)}" '
        f'(at 0 {ref_y:.4f} 0) (effects (font (size 1.27 1.27))))\n'
        f'\t\t\t(property "Value" "{_esc(comp.value)}" '
        f'(at 0 {val_y:.4f} 0) (effects (font (size 1.27 1.27))))\n'
        f'\t\t\t(property "Footprint" "{_esc(comp.footprint)}" '
        f'(at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
        f'\t\t\t(property "Datasheet" "{_esc(comp.datasheet)}" '
        f'(at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
        f'\t\t\t(property "Description" "{_esc(comp.description)}" '
        f'(at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
        f'\t\t\t(symbol "{sub_name}_0_1"\n'
        f'\t\t\t\t(rectangle (start {-w_half:.4f} {h_half:.4f}) (end {w_half:.4f} {-h_half:.4f})\n'
        f'\t\t\t\t\t(stroke (width 0.254) (type default))\n'
        f'\t\t\t\t\t(fill (type background))\n'
        f'\t\t\t\t)\n'
        f'\t\t\t)\n'
        f'\t\t\t(symbol "{sub_name}_1_1"\n'
        + "\n".join(pin_lines)
        + "\n\t\t\t)\n\t\t)"
    )
    return sexpr, pin_map, (w_half, h_half)


def _pwr_flag_lib_entry() -> str:
    return (
        '\t\t(symbol "CubeSat:PWR_FLAG"\n'
        '\t\t\t(power)\n'
        '\t\t\t(pin_numbers (hide yes))\n'
        '\t\t\t(pin_names (offset 0) (hide yes))\n'
        '\t\t\t(exclude_from_sim no)\n'
        '\t\t\t(in_bom no)\n'
        '\t\t\t(on_board no)\n'
        '\t\t\t(property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
        '\t\t\t(property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.016 1.016))))\n'
        '\t\t\t(property "Footprint" "" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
        '\t\t\t(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
        '\t\t\t(property "Description" "Power flag for ERC verification" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
        '\t\t\t(symbol "PWR_FLAG_0_0"\n'
        '\t\t\t\t(pin power_out line (at 0 0 90) (length 0)\n'
        '\t\t\t\t\t(name "pwr" (effects (font (size 1.016 1.016))))\n'
        '\t\t\t\t\t(number "1" (effects (font (size 1.016 1.016))))\n'
        '\t\t\t\t)\n'
        '\t\t\t)\n'
        '\t\t\t(symbol "PWR_FLAG_0_1"\n'
        '\t\t\t\t(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27))\n'
        '\t\t\t\t\t(stroke (width 0) (type default))\n'
        '\t\t\t\t\t(fill (type none))\n'
        '\t\t\t\t)\n'
        '\t\t\t)\n'
        '\t\t)'
    )


def _find_pwr_flag_nets(spec: BoardSpec) -> List[str]:
    """Identify nets that feed >=1 `power_in` pin and have no `power_out` driver."""
    has_pwr_in: Set[str] = set()
    has_pwr_out: Set[str] = set()
    for c in spec.components:
        for pnum, net in c.pins.items():
            n = net.strip()
            if not n:
                continue
            pt = c.pin_types.get(pnum, "passive")
            if pt == "power_in":
                has_pwr_in.add(n)
            elif pt == "power_out":
                has_pwr_out.add(n)
    return sorted(has_pwr_in - has_pwr_out)


def write_kicad_sch(spec: BoardSpec) -> Path:
    sch_path = spec.out_dir / f"{spec.name}.kicad_sch"
    root_uuid = det_uuid(f"{spec.name}.root_sheet")

    lib_entries: List[str] = []
    comp_meta: Dict[str, Tuple[str, Dict[str, Tuple[float, float, int]], Tuple[float, float]]] = {}
    for c in spec.components:
        sym_id = f"CubeSat:{spec.name}_{c.ref}"
        sexpr, pmap, half_wh = _symbol_lib_entry(sym_id, c)
        lib_entries.append(sexpr)
        comp_meta[c.ref] = (sym_id, pmap, half_wh)

    pwr_flag_nets = _find_pwr_flag_nets(spec)
    if pwr_flag_nets:
        lib_entries.append(_pwr_flag_lib_entry())

    groups: List[str] = []
    by_group: Dict[str, List[Component]] = {}
    for c in spec.components:
        if c.group not in by_group:
            by_group[c.group] = []
            groups.append(c.group)
        by_group[c.group].append(c)

    margin_x, margin_y = 25.4, 27.94
    stub_len = 5.08
    label_pad = 25.40

    def layout_group(comps: List[Component]):
        inner_pad = 7.62
        target_w = 290.0
        gx, gy = inner_pad, 15.24
        row_h = 0.0
        local_pos: List[Tuple[Component, float, float, float, float]] = []
        used_w = 100.0
        for c in comps:
            _, _, (hw, hh) = comp_meta[c.ref]
            cw = snap(2 * (hw + stub_len + label_pad), 2.54)
            ch = snap(2 * hh + 17.78, 2.54)
            if gx > inner_pad and gx + cw > target_w:
                gx = inner_pad
                gy = snap(gy + row_h + 7.62, 2.54)
                row_h = 0.0
            cx = snap(gx + cw / 2.0, 2.54)
            cy = snap(gy + ch / 2.0, 2.54)
            local_pos.append((c, cx, cy, hw, hh))
            gx = snap(gx + cw + 5.08, 2.54)
            used_w = max(used_w, gx)
            row_h = max(row_h, ch)
        total_w = snap(used_w + inner_pad, 2.54)
        total_h = snap(gy + row_h + inner_pad, 2.54)
        return total_w, total_h, local_pos

    group_layouts = {g: layout_group(by_group[g]) for g in groups}

    # Estimate PWR_FLAG box height
    pf_w = 101.6
    pf_cols = 2
    pf_rows = (len(pwr_flag_nets) + pf_cols - 1) // pf_cols
    pf_h = snap(17.78 + max(1, pf_rows) * 10.16, 2.54) if pwr_flag_nets else 0.0

    # Pick A1 or A0 so all groups fit cleanly without clipping
    sheet_name = "A1"
    sheet_w, sheet_h = 841.0, 594.0
    max_y = sheet_h - 60.0
    test_x, test_y, test_col_w = margin_x, margin_y, 0.0
    for g in groups:
        tw, th, _ = group_layouts[g]
        if test_y > margin_y and test_y + th > max_y:
            test_x = snap(test_x + test_col_w + 15.24, 2.54)
            test_y = margin_y
            test_col_w = 0.0
        test_col_w = max(test_col_w, tw)
        test_y = snap(test_y + th + 10.16, 2.54)
    if pwr_flag_nets:
        if test_y > margin_y and test_y + pf_h > max_y:
            test_x = snap(test_x + test_col_w + 15.24, 2.54)
            test_col_w = 0.0
        test_col_w = max(test_col_w, pf_w)
    if test_x + test_col_w > sheet_w - 25.4:
        sheet_name = "A0"
        sheet_w, sheet_h = 1189.0, 841.0
        max_y = sheet_h - 60.0

    def _lbl(net: str, ox: float, ey: float, just: str, uid: str) -> str:
        return (
            f'\t(global_label "{_esc(net)}" (shape bidirectional) (at {ox:.4f} {ey:.4f} {180 if just == "right" else 0})\n'
            f'\t\t(effects (font (size 1.016 1.016)) (justify {just}))\n'
            f'\t\t(uuid "{uid}")\n'
            f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ox:.4f} {ey:.4f} 0)\n'
            f'\t\t\t(effects (font (size 1.016 1.016)) (hide yes))\n'
            f'\t\t)\n'
            f'\t)'
        )

    placed_symbols: List[str] = []
    wires: List[str] = []
    labels: List[str] = []
    no_connects: List[str] = []
    graphics: List[str] = []

    col_x, cur_y, col_max_w = margin_x, margin_y, 0.0

    for g in groups:
        tw, th, lp = group_layouts[g]
        if cur_y > margin_y and cur_y + th > max_y:
            col_x = snap(col_x + col_max_w + 15.24, 2.54)
            cur_y = margin_y
            col_max_w = 0.0

        graphics.append(
            f'\t(rectangle (start {col_x:.4f} {cur_y:.4f}) (end {col_x + tw:.4f} {cur_y + th:.4f})\n'
            f'\t\t(stroke (width 0.35) (type dash) (color 40 75 130 1))\n'
            f'\t\t(fill (type none))\n'
            f'\t\t(uuid "{det_uuid(f"{spec.name}.grpbox.{g}")}")\n'
            f'\t)'
        )
        graphics.append(
            f'\t(text "{_esc(g.replace("_", " "))}" (exclude_from_sim no)\n'
            f'\t\t(at {col_x + 3.81:.4f} {cur_y + 6.35:.4f} 0)\n'
            f'\t\t(effects (font (size 3.5 3.5) bold) (justify left bottom))\n'
            f'\t\t(uuid "{det_uuid(f"{spec.name}.grptxt.{g}")}")\n'
            f'\t)'
        )

        for c, lcx, lcy, hw, hh in lp:
            sx = snap(col_x + lcx, 2.54)
            sy = snap(cur_y + lcy, 2.54)
            sym_id, pmap, _ = comp_meta[c.ref]
            ref_y = round(sy - hh - 2.54, 4)
            val_y = round(sy + hh + 2.54, 4)

            pin_inst_lines = [
                f'\t\t(pin "{_esc(pnum)}" (uuid "{det_uuid(f"{spec.name}.pin.{c.ref}.{pnum}")}"))'
                for pnum in c.all_pads
            ]
            placed_symbols.append(
                f'\t(symbol\n'
                f'\t\t(lib_id "{_esc(sym_id)}")\n'
                f'\t\t(at {sx:.4f} {sy:.4f} 0)\n'
                f'\t\t(unit 1)\n'
                f'\t\t(exclude_from_sim no)\n'
                f'\t\t(in_bom {"yes" if c.in_bom else "no"})\n'
                f'\t\t(on_board {"yes" if c.on_board else "no"})\n'
                f'\t\t(dnp no)\n'
                f'\t\t(uuid "{c.sym_uuid}")\n'
                f'\t\t(property "Reference" "{_esc(c.ref)}" (at {sx:.4f} {ref_y:.4f} 0) '
                f'(effects (font (size 1.27 1.27) bold)))\n'
                f'\t\t(property "Value" "{_esc(c.value)}" (at {sx:.4f} {val_y:.4f} 0) '
                f'(effects (font (size 1.27 1.27))))\n'
                f'\t\t(property "Footprint" "{_esc(c.footprint)}" (at {sx:.4f} {sy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(property "Datasheet" "{_esc(c.datasheet)}" (at {sx:.4f} {sy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(property "Description" "{_esc(c.description)}" (at {sx:.4f} {sy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(property "MPN" "{_esc(c.mpn)}" (at {sx:.4f} {sy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(property "TempGrade" "{_esc(c.temp_grade)}" (at {sx:.4f} {sy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(property "SoleSource" "{_esc(c.sole_source)}" (at {sx:.4f} {sy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                + ("\n".join(pin_inst_lines) + "\n" if pin_inst_lines else "")
                + f'\t\t(instances\n'
                f'\t\t\t(project "{_esc(spec.name)}"\n'
                f'\t\t\t\t(path "/{root_uuid}"\n'
                f'\t\t\t\t\t(reference "{_esc(c.ref)}")\n'
                f'\t\t\t\t\t(unit 1)\n'
                f'\t\t\t\t)\n'
                f'\t\t\t)\n'
                f'\t\t)\n'
                f'\t)'
            )

            for pnum in c.all_pads:
                px, py, ang = pmap[pnum]
                ex = round(sx + px, 4)
                ey = round(sy - py, 4)
                net = c.pins.get(pnum, "").strip()
                if not net:
                    no_connects.append(
                        f'\t(no_connect (at {ex:.4f} {ey:.4f}) '
                        f'(uuid "{det_uuid(f"{spec.name}.nc.{c.ref}.{pnum}")}"))'
                    )
                else:
                    if ang == 0:
                        ox = round(ex - stub_len, 4)
                        just = "right"
                    else:
                        ox = round(ex + stub_len, 4)
                        just = "left"
                    wires.append(
                        f'\t(wire (pts (xy {ex:.4f} {ey:.4f}) (xy {ox:.4f} {ey:.4f}))\n'
                        f'\t\t(stroke (width 0) (type default))\n'
                        f'\t\t(uuid "{det_uuid(f"{spec.name}.w.{c.ref}.{pnum}")}")\n'
                        f'\t)'
                    )
                    labels.append(_lbl(net, ox, ey, just, det_uuid(f"{spec.name}.lbl.{c.ref}.{pnum}")))

        col_max_w = max(col_max_w, tw)
        cur_y = snap(cur_y + th + 10.16, 2.54)

    # Auto-place PWR_FLAG symbols on undriven power_in rails for unblinded ERC=0E/0W
    if pwr_flag_nets:
        if cur_y > margin_y and cur_y + pf_h > max_y:
            col_x = snap(col_x + col_max_w + 15.24, 2.54)
            cur_y = margin_y
        graphics.append(
            f'\t(rectangle (start {col_x:.4f} {cur_y:.4f}) (end {col_x + pf_w:.4f} {cur_y + pf_h:.4f})\n'
            f'\t\t(stroke (width 0.35) (type dash) (color 140 60 40 1))\n'
            f'\t\t(fill (type none))\n'
            f'\t\t(uuid "{det_uuid(f"{spec.name}.grpbox.PWR_FLAGS")}")\n'
            f'\t)'
        )
        graphics.append(
            f'\t(text "ERC POWER FLAGS" (exclude_from_sim no)\n'
            f'\t\t(at {col_x + 3.81:.4f} {cur_y + 6.35:.4f} 0)\n'
            f'\t\t(effects (font (size 3.0 3.0) bold) (justify left bottom))\n'
            f'\t\t(uuid "{det_uuid(f"{spec.name}.grptxt.PWR_FLAGS")}")\n'
            f'\t)'
        )
        for i, pnet in enumerate(pwr_flag_nets):
            c_idx = i % pf_cols
            r_idx = i // pf_cols
            fx = snap(col_x + 15.24 + c_idx * 45.72, 2.54)
            fy = snap(cur_y + 15.24 + r_idx * 10.16, 2.54)
            fref = f"#FLG{i + 1:02d}"
            fuid = det_uuid(f"{spec.name}.flg.{pnet}")
            placed_symbols.append(
                f'\t(symbol\n'
                f'\t\t(lib_id "CubeSat:PWR_FLAG")\n'
                f'\t\t(at {fx:.4f} {fy:.4f} 0)\n'
                f'\t\t(unit 1)\n'
                f'\t\t(exclude_from_sim no)\n'
                f'\t\t(in_bom no)\n'
                f'\t\t(on_board no)\n'
                f'\t\t(dnp no)\n'
                f'\t\t(uuid "{fuid}")\n'
                f'\t\t(property "Reference" "{fref}" (at {fx:.4f} {fy - 2.54:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(property "Value" "PWR_FLAG" (at {fx:.4f} {fy - 3.81:.4f} 0) '
                f'(effects (font (size 1.016 1.016))))\n'
                f'\t\t(property "Footprint" "" (at {fx:.4f} {fy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(property "Datasheet" "" (at {fx:.4f} {fy:.4f} 0) '
                f'(effects (font (size 1.016 1.016)) (hide yes)))\n'
                f'\t\t(pin "1" (uuid "{det_uuid(f"{spec.name}.flgpin.{pnet}")}"))\n'
                f'\t\t(instances\n'
                f'\t\t\t(project "{_esc(spec.name)}"\n'
                f'\t\t\t\t(path "/{root_uuid}"\n'
                f'\t\t\t\t\t(reference "{fref}")\n'
                f'\t\t\t\t\t(unit 1)\n'
                f'\t\t\t\t)\n'
                f'\t\t\t)\n'
                f'\t\t)\n'
                f'\t)'
            )
            ox = round(fx + stub_len, 4)
            wires.append(
                f'\t(wire (pts (xy {fx:.4f} {fy:.4f}) (xy {ox:.4f} {fy:.4f}))\n'
                f'\t\t(stroke (width 0) (type default))\n'
                f'\t\t(uuid "{det_uuid(f"{spec.name}.flgw.{pnet}")}")\n'
                f'\t)'
            )
            labels.append(_lbl(pnet, ox, fy, "left", det_uuid(f"{spec.name}.flglbl.{pnet}")))

    parts = [
        '(kicad_sch',
        '\t(version 20250114)',
        '\t(generator "eeschema")',
        '\t(generator_version "10.0")',
        f'\t(uuid "{root_uuid}")',
        f'\t(paper "{sheet_name}")',
        '\t(title_block',
        f'\t\t(title "{_esc(spec.title)}")',
        '\t\t(date "2026-12-26")',
        f'\t\t(rev "{_esc(spec.rev)}")',
        '\t\t(company "3U Wildfire-Monitoring CubeSat Project")',
        '\t\t(comment 1 "Careful COTS LEO Design - PC/104 Standard - 2oz Cu ENIG")',
        '\t)',
        '\t(lib_symbols',
        "\n".join(lib_entries),
        '\t)',
    ]
    if graphics:
        parts.append("\n".join(graphics))
    if no_connects:
        parts.append("\n".join(no_connects))
    if wires:
        parts.append("\n".join(wires))
    if labels:
        parts.append("\n".join(labels))
    if placed_symbols:
        parts.append("\n".join(placed_symbols))
    parts.extend([
        '\t(sheet_instances',
        '\t\t(path "/"',
        '\t\t\t(page "1")',
        '\t\t)',
        '\t)',
        '\t(embedded_fonts no)',
        ')',
    ])
    sch_path.write_text("\n".join(parts) + "\n", encoding="utf-8")

    sym_lib_path = spec.out_dir / f"{spec.name}_local.kicad_sym"
    sym_lib_path.write_text(
        '(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n\t(generator_version "10.0")\n'
        + "\n".join(lib_entries) + "\n)\n",
        encoding="utf-8",
    )
    slt_path = spec.out_dir / "sym-lib-table"
    slt_path.write_text(
        '(sym_lib_table\n\t(version 7)\n'
        f'\t(lib (name "CubeSat")(type "KiCad")(uri "${{KIPRJMOD}}/{spec.name}_local.kicad_sym")(options "")(descr "Local generated symbols"))\n'
        ')\n',
        encoding="utf-8",
    )
    return sch_path


def _extract_canonical_netlist(sch_path: Path) -> Dict[Tuple[str, str], str]:
    """Export schematic netlist via kicad-cli and map (ref, pad) -> canonical net name."""
    pad_to_net: Dict[Tuple[str, str], str] = {}
    with tempfile.TemporaryDirectory(prefix="kicad_net_") as td:
        net_path = Path(td) / "net.net"
        subprocess.run(
            ["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_path), str(sch_path)],
            capture_output=True, text=True, check=True,
        )
        tree = _parse_sexp(net_path.read_text(encoding="utf-8"))
    nets_node = next((it for it in tree[1:] if isinstance(it, list) and it and it[0] == "nets"), None)
    if nets_node is None:
        return pad_to_net
    for net_it in nets_node[1:]:
        if not (isinstance(net_it, list) and net_it and net_it[0] == "net"):
            continue
        net_name = ""
        for sub in net_it[1:]:
            if isinstance(sub, list) and sub and sub[0] == "name" and len(sub) >= 2:
                net_name = sub[1]
            elif isinstance(sub, list) and sub and sub[0] == "node":
                ref = ""
                pin = ""
                for kv in sub[1:]:
                    if isinstance(kv, list) and len(kv) >= 2:
                        if kv[0] == "ref":
                            ref = kv[1]
                        elif kv[0] == "pin":
                            pin = kv[1]
                if ref and pin and net_name:
                    pad_to_net[(ref, pin)] = net_name
    return pad_to_net


def _add_board_outline(board: pcbnew.BOARD, x0: float, y0: float, w: float, h: float) -> None:
    pts = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    edge_id = board.GetLayerID("Edge.Cuts")
    for i in range(4):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(edge_id)
        s.SetStart(pcbnew.VECTOR2I_MM(pts[i][0], pts[i][1]))
        s.SetEnd(pcbnew.VECTOR2I_MM(pts[(i + 1) % 4][0], pts[(i + 1) % 4][1]))
        s.SetWidth(pcbnew.FromMM(0.12))
        board.Add(s)


def _add_plane_zone(board: pcbnew.BOARD, layer_name: str, net_obj, x0: float, y0: float, w: float, h: float, inset: float = 0.60) -> pcbnew.ZONE:
    z = pcbnew.ZONE(board)
    z.SetLayer(board.GetLayerID(layer_name))
    z.SetNet(net_obj)
    z.SetLocalClearance(pcbnew.FromMM(0.18))
    z.SetMinThickness(pcbnew.FromMM(0.16))
    z.SetThermalReliefGap(pcbnew.FromMM(0.20))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline()
    ol.NewOutline()
    for px, py in [
        (x0 + inset, y0 + inset),
        (x0 + w - inset, y0 + inset),
        (x0 + w - inset, y0 + h - inset),
        (x0 + inset, y0 + h - inset),
    ]:
        ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
    board.Add(z)
    return z


def _pad_bbox_mm(pad: pcbnew.PAD) -> Tuple[float, float, float, float]:
    bb = pad.GetBoundingBox()
    return (
        pcbnew.ToMM(bb.GetLeft()),
        pcbnew.ToMM(bb.GetTop()),
        pcbnew.ToMM(bb.GetRight()),
        pcbnew.ToMM(bb.GetBottom()),
    )


def _fp_body_bbox_mm(fp: pcbnew.FOOTPRINT, inflate_mm: float = 0.20) -> Tuple[float, float, float, float]:
    xs1, ys1, xs2, ys2 = [], [], [], []
    for p in fp.Pads():
        bx1, by1, bx2, by2 = _pad_bbox_mm(p)
        xs1.append(bx1)
        ys1.append(by1)
        xs2.append(bx2)
        ys2.append(by2)
    try:
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy is not None:
            cbb = cy.BBox()
            if cbb.GetWidth() > 0 and cbb.GetHeight() > 0:
                xs1.append(pcbnew.ToMM(cbb.GetLeft()))
                ys1.append(pcbnew.ToMM(cbb.GetTop()))
                xs2.append(pcbnew.ToMM(cbb.GetRight()))
                ys2.append(pcbnew.ToMM(cbb.GetBottom()))
    except Exception:
        pass
    if xs1:
        return (min(xs1) - inflate_mm, min(ys1) - inflate_mm, max(xs2) + inflate_mm, max(ys2) + inflate_mm)
    bb = fp.GetBoundingBox()
    return (
        pcbnew.ToMM(bb.GetLeft()) - inflate_mm,
        pcbnew.ToMM(bb.GetTop()) - inflate_mm,
        pcbnew.ToMM(bb.GetRight()) + inflate_mm,
        pcbnew.ToMM(bb.GetBottom()) + inflate_mm,
    )


def _fp_place_dims_mm(fp_id: str, rot_deg: float = 0.0, moat: float = 0.20) -> Tuple[float, float, float, float]:
    key = (fp_id, rot_deg, moat)
    if key in _DIMS_CACHE:
        return _DIMS_CACHE[key]
    fp = pcbnew.Cast_to_FOOTPRINT(_load_cached_fp(fp_id).Duplicate(False))
    fp.SetOrientationDegrees(rot_deg)
    fp.SetPosition(pcbnew.VECTOR2I_MM(0.0, 0.0))
    res = _fp_body_bbox_mm(fp, inflate_mm=moat)
    _DIMS_CACHE[key] = res
    return res


def _auto_place_group_footprints(
    spec: BoardSpec,
    placed_boxes_f: List[Tuple[float, float, float, float]],
    placed_boxes_b: List[Tuple[float, float, float, float]],
    fps_by_ref: Dict[str, pcbnew.FOOTPRINT],
) -> None:
    unplaced = [c for c in spec.components if c.pcb_pos is None]
    if not unplaced:
        return

    def is_tht_comp(c: Component) -> bool:
        fp = fps_by_ref[c.ref]
        return any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in fp.Pads())

    def moat_for(c: Component) -> float:
        if len(c.all_pads) >= 32:
            return 3.8
        if len(c.all_pads) >= 16:
            return 2.6
        if len(c.all_pads) >= 8:
            return 1.3
        return 0.25

    def area(c: Component) -> float:
        m = moat_for(c)
        x1, y1, x2, y2 = _fp_place_dims_mm(c.footprint, c.pcb_rot, m)
        return (x2 - x1) * (y2 - y1)

    unplaced.sort(key=lambda c: (0 if is_tht_comp(c) else 1, -len(c.all_pads), c.group, -area(c)))

    default_zone = (
        2.5,
        21.5 if spec.is_pc104 else 4.5,
        spec.board_w - 2.5,
        spec.board_h - 4.0,
    )

    def overlaps_list(box: Tuple[float, float, float, float], blist: List[Tuple[float, float, float, float]], pad: float) -> bool:
        bx1, by1, bx2, by2 = box
        for ox1, oy1, ox2, oy2 in blist:
            if not (bx2 + pad <= ox1 or bx1 - pad >= ox2 or by2 + pad <= oy1 or by1 - pad >= oy2):
                return True
        return False

    for c in unplaced:
        tht = is_tht_comp(c)
        on_back = (c.pcb_layer == "B.Cu")
        rel_x1, rel_y1, rel_x2, rel_y2 = spec.pcb_zones.get(c.group, default_zone)
        zx1 = spec.origin_x + rel_x1
        zy1 = spec.origin_y + rel_y1
        zx2 = spec.origin_x + rel_x2
        zy2 = spec.origin_y + rel_y2

        def _overlaps(box, pad):
            if tht:
                return overlaps_list(box, placed_boxes_f, pad) or overlaps_list(box, placed_boxes_b, pad)
            return overlaps_list(box, placed_boxes_b if on_back else placed_boxes_f, pad)

        moat = moat_for(c)
        raw_l, raw_t, raw_r, raw_b = _fp_place_dims_mm(c.footprint, c.pcb_rot, 0.25)
        m_l, m_t, m_r, m_b = _fp_place_dims_mm(c.footprint, c.pcb_rot, moat)

        search_plans = [
            (zx1, zy1, zx2, zy2, m_l, m_t, m_r, m_b, 0.35),
            (zx1, zy1, zx2, zy2, raw_l, raw_t, raw_r, raw_b, 0.25),
            (spec.origin_x + default_zone[0], spec.origin_y + default_zone[1],
             spec.origin_x + default_zone[2], spec.origin_y + default_zone[3], m_l, m_t, m_r, m_b, 0.30),
            (spec.origin_x + default_zone[0], spec.origin_y + default_zone[1],
             spec.origin_x + default_zone[2], spec.origin_y + default_zone[3], raw_l, raw_t, raw_r, raw_b, 0.20),
        ]

        placed = False
        for sx1, sy1, sx2, sy2, dl, dt, dr, db, p_gap in search_plans:
            fw = dr - dl
            fh = db - dt
            step = 0.75
            y = sy1
            while y + fh <= sy2 + 0.01:
                x = sx1
                while x + fw <= sx2 + 0.01:
                    cand = (x, y, x + fw, y + fh)
                    if not _overlaps(cand, pad=p_gap):
                        cx = round((x - dl) * 4.0) / 4.0
                        cy = round((y - dt) * 4.0) / 4.0
                        cand_s = (cx + dl, cy + dt, cx + dr, cy + db)
                        if not _overlaps(cand_s, pad=0.15):
                            c.pcb_pos = (cx, cy)
                            fps_by_ref[c.ref].SetPosition(pcbnew.VECTOR2I_MM(cx, cy))
                            if tht:
                                placed_boxes_f.append(cand_s)
                                placed_boxes_b.append(cand_s)
                            elif on_back:
                                placed_boxes_b.append(cand_s)
                            else:
                                placed_boxes_f.append(cand_s)
                            placed = True
                            break
                    x += step
                if placed:
                    break
                y += step
            if placed:
                break

        if not placed:
            raise RuntimeError(f"Could not place footprint {spec.name}:{c.ref} ({c.footprint}, {c.pcb_layer}) without overlap!")


def _seg_to_point_dist(x1: float, y1: float, x2: float, y2: float, px: float, py: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _seg_to_seg_dist(ax1: float, ay1: float, ax2: float, ay2: float, bx1: float, by1: float, bx2: float, by2: float) -> float:
    # Fast bbox reject checked by caller; exact endpoint-to-segment + intersection test
    def ccw(p1x, p1y, p2x, p2y, p3x, p3y):
        return (p3y - p1y) * (p2x - p1x) > (p2y - p1y) * (p3x - p1x)

    if (ccw(ax1, ay1, bx1, by1, bx2, by2) != ccw(ax2, ay2, bx1, by1, bx2, by2)) and (
        ccw(ax1, ay1, ax2, ay2, bx1, by1) != ccw(ax1, ay1, ax2, ay2, bx2, by2)
    ):
        return 0.0
    return min(
        _seg_to_point_dist(ax1, ay1, ax2, ay2, bx1, by1),
        _seg_to_point_dist(ax1, ay1, ax2, ay2, bx2, by2),
        _seg_to_point_dist(bx1, by1, bx2, by2, ax1, ay1),
        _seg_to_point_dist(bx1, by1, bx2, by2, ax2, ay2),
    )


def _fatten_power_tracks(board: pcbnew.BOARD, spec: BoardSpec) -> int:
    """Geometrically widen power & HV tracks without violating DRC clearances or board edge."""
    hv_nets = set(spec.hv_nets)
    pwr_nets = set(spec.power_nets) | hv_nets
    if not pwr_nets:
        return 0

    edge_x1, edge_y1 = spec.origin_x + spec.edge_clearance_mm, spec.origin_y + spec.edge_clearance_mm
    edge_x2, edge_y2 = spec.origin_x + spec.board_w - spec.edge_clearance_mm, spec.origin_y + spec.board_h - spec.edge_clearance_mm

    # Collect obstacle pads, vias, holes, and tracks by layer
    layer_pads: Dict[int, List[Tuple[str, float, float, float, float]]] = {}
    holes: List[Tuple[str, float, float, float]] = []
    f_cu = board.GetLayerID("F.Cu")
    b_cu = board.GetLayerID("B.Cu")
    pth_lids = [f_cu, b_cu, board.GetLayerID("In2.Cu")]
    if spec.copper_layers >= 6:
        pth_lids.extend([board.GetLayerID("In3.Cu"), board.GetLayerID("In4.Cu")])
    for fp in board.GetFootprints():
        for p in fp.Pads():
            attr = p.GetAttribute()
            pos = p.GetPosition()
            px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            net_nm = p.GetNetname()
            if attr == pcbnew.PAD_ATTRIB_NPTH:
                holes.append(("", px, py, pcbnew.ToMM(p.GetDrillSize().x) * 0.5))
                continue
            if not p.IsOnCopperLayer():
                continue
            bx1, by1, bx2, by2 = _pad_bbox_mm(p)
            if attr == pcbnew.PAD_ATTRIB_PTH:
                holes.append((net_nm, px, py, pcbnew.ToMM(p.GetDrillSize().x) * 0.5))
                for lid in pth_lids:
                    layer_pads.setdefault(lid, []).append((net_nm, bx1, by1, bx2, by2))
            else:
                lset = p.GetLayerSet()
                if lset.Contains(b_cu):
                    layer_pads.setdefault(b_cu, []).append((net_nm, bx1, by1, bx2, by2))
                if lset.Contains(f_cu):
                    layer_pads.setdefault(f_cu, []).append((net_nm, bx1, by1, bx2, by2))

    vias: List[Tuple[str, float, float, float]] = []
    tracks_by_layer: Dict[int, List[Tuple[pcbnew.PCB_TRACK, str, float, float, float, float]]] = {}
    for tr in board.GetTracks():
        if tr.GetClass() == "PCB_VIA":
            pos = tr.GetPosition()
            vias.append((tr.GetNetname(), pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y), pcbnew.ToMM(tr.GetWidth(f_cu)) * 0.5))
        else:
            st, en = tr.GetStart(), tr.GetEnd()
            tracks_by_layer.setdefault(tr.GetLayer(), []).append(
                (tr, tr.GetNetname(), pcbnew.ToMM(st.x), pcbnew.ToMM(st.y), pcbnew.ToMM(en.x), pcbnew.ToMM(en.y))
            )

    # Track current widths (mm)
    cur_w: Dict[int, float] = {}
    for lid, tlist in tracks_by_layer.items():
        for tr, *_ in tlist:
            cur_w[id(tr)] = pcbnew.ToMM(tr.GetWidth())

    widened = 0
    for lid, tlist in tracks_by_layer.items():
        pads = layer_pads.get(lid, [])
        for tr, net_nm, x1, y1, x2, y2 in tlist:
            if net_nm not in pwr_nets:
                continue
            is_hv = net_nm in hv_nets
            target_widths = (0.80, 0.55, 0.40, 0.28, 0.20) if is_hv else (0.50, 0.35, 0.25, 0.18)
            req_clr = spec.hv_clearance_mm if is_hv else spec.power_clearance_mm
            orig_w = cur_w[id(tr)]
            sminx, smaxx = min(x1, x2), max(x1, x2)
            sminy, smaxy = min(y1, y2), max(y1, y2)

            chosen = orig_w
            # Pre-filter nearby foreign tracks once per segment (100x faster than full O(N^2) per width!)
            max_r = target_widths[0] * 0.5 + req_clr + 0.5
            near_tracks = [
                (otr, onet, ox1, oy1, ox2, oy2, cur_w[id(otr)] * 0.5)
                for otr, onet, ox1, oy1, ox2, oy2 in tlist
                if onet != net_nm
                and not (max(ox1, ox2) + max_r < sminx or min(ox1, ox2) - max_r > smaxx or max(oy1, oy2) + max_r < sminy or min(oy1, oy2) - max_r > smaxy)
            ]
            near_pads = [
                (bx1, by1, bx2, by2)
                for pnet, bx1, by1, bx2, by2 in pads
                if pnet != net_nm
                and not (bx2 + max_r < sminx or bx1 - max_r > smaxx or by2 + max_r < sminy or by1 - max_r > smaxy)
            ]
            near_vias = [
                (vx, vy, vr)
                for vnet, vx, vy, vr in vias
                if vnet != net_nm
                and not (vx + max_r < sminx or vx - max_r > smaxx or vy + max_r < sminy or vy - max_r > smaxy)
            ]
            for w_cand in target_widths:
                if w_cand <= orig_w + 0.01:
                    continue
                r = w_cand * 0.5
                if sminx - r < edge_x1 or smaxx + r > edge_x2 or sminy - r < edge_y1 or smaxy + r > edge_y2:
                    continue
                ok = True
                pad_lim = r + req_clr + 0.02
                for bx1, by1, bx2, by2 in near_pads:
                    if bx2 + pad_lim < sminx or bx1 - pad_lim > smaxx or by2 + pad_lim < sminy or by1 - pad_lim > smaxy:
                        continue
                    cx, cy = (bx1 + bx2) * 0.5, (by1 + by2) * 0.5
                    for tt in (0.0, 0.25, 0.5, 0.75, 1.0):
                        px, py = x1 + tt * (x2 - x1), y1 + tt * (y2 - y1)
                        clx = max(bx1, min(bx2, px))
                        cly = max(by1, min(by2, py))
                        if math.hypot(px - clx, py - cly) < pad_lim:
                            ok = False
                            break
                    if not ok:
                        break
                    for qx, qy in ((bx1, by1), (bx2, by1), (bx1, by2), (bx2, by2), (cx, cy)):
                        if _seg_to_point_dist(x1, y1, x2, y2, qx, qy) < pad_lim:
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    continue
                for hnet, hx, hy, hr in holes:
                    if hnet == net_nm:
                        continue
                    if _seg_to_point_dist(x1, y1, x2, y2, hx, hy) < r + hr + spec.hole_clearance_mm + 0.02:
                        ok = False
                        break
                if not ok:
                    continue
                for vx, vy, vr in near_vias:
                    if _seg_to_point_dist(x1, y1, x2, y2, vx, vy) < r + vr + req_clr + 0.02:
                        ok = False
                        break
                if not ok:
                    continue
                for _, _, ox1, oy1, ox2, oy2, orad in near_tracks:
                    lim = r + orad + req_clr + 0.02
                    if max(ox1, ox2) + lim < sminx or min(ox1, ox2) - lim > smaxx or max(oy1, oy2) + lim < sminy or min(oy1, oy2) - lim > smaxy:
                        continue
                    if _seg_to_seg_dist(x1, y1, x2, y2, ox1, oy1, ox2, oy2) < lim:
                        ok = False
                        break
                if ok:
                    chosen = w_cand
                    break

            if chosen > orig_w + 0.01:
                tr.SetWidth(pcbnew.FromMM(chosen))
                cur_w[id(tr)] = chosen
                widened += 1

    return widened


def _route_board(
    board: pcbnew.BOARD,
    spec: BoardSpec,
    priority_nets: Optional[List[str]] = None,
    hist_guard: Optional[List[int]] = None,
) -> Tuple[int, int, List[str], List[Tuple[float, float]]]:
    """Fast 0.25 mm integer-grid multi-layer A* router with unbroken In1.Cu GND plane.

    Supports both 6-layer PC/104 (5 routing layers: F.Cu, B.Cu, In2.Cu, In3.Cu, In4.Cu)
    and 4-layer boards (3 routing layers: F.Cu, B.Cu, In2.Cu), with full-pad copper cell
    protection and multi-cell pad A* seeding.
    """
    GRID = 0.25  # mm
    ox, oy = spec.origin_x, spec.origin_y
    nx = int(math.ceil(spec.board_w / GRID)) + 1
    ny = int(math.ceil(spec.board_h / GRID)) + 1
    total_cells = nx * ny

    f_cu = board.GetLayerID("F.Cu")
    b_cu = board.GetLayerID("B.Cu")
    if spec.copper_layers >= 6:
        layer_ids = (f_cu, b_cu, board.GetLayerID("In2.Cu"), board.GetLayerID("In3.Cu"), board.GetLayerID("In4.Cu"))
        layer_is_h = (True, False, True, False, True)
    else:
        layer_ids = (f_cu, b_cu, board.GetLayerID("In2.Cu"))
        layer_is_h = (True, False, True)
    n_layers = len(layer_ids)
    all_layer_idxs = tuple(range(n_layers))
    layer_offsets = tuple(i * total_cells for i in all_layer_idxs)
    clr = spec.clearance_mm
    sig_w = spec.signal_width_mm
    via_d = spec.via_size_mm
    via_r = via_d * 0.5

    occs = tuple([0] * total_cells for _ in all_layer_idxs)
    occ0 = occs[0]
    net_to_id: Dict[str, int] = {}
    id_to_net: Dict[int, str] = {}
    for ni_name in sorted({p.GetNetname() for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname()}):
        nid = len(net_to_id) + 1
        net_to_id[ni_name] = nid
        id_to_net[nid] = ni_name
    nc_id = len(net_to_id) + 1000

    def to_g(x: float, y: float) -> Tuple[int, int]:
        return (int(round((x - ox) / GRID)), int(round((y - oy) / GRID)))

    def to_w(gx: int, gy: int) -> Tuple[float, float]:
        return (round(ox + gx * GRID, 4), round(oy + gy * GRID, 4))

    def mark_copper(arr: List[int], gx: int, gy: int, nid: int):
        k = gy * nx + gx
        cur = arr[k]
        if cur == BIG_BLOCK:
            return
        if cur == 0 or cur == -nid or cur == nid:
            arr[k] = nid
        else:
            arr[k] = BIG_BLOCK

    def mark_halo(arr: List[int], gx: int, gy: int, nid: int):
        k = gy * nx + gx
        cur = arr[k]
        if cur == BIG_BLOCK or cur == nid:
            return
        if cur == 0 or cur == -nid:
            arr[k] = -nid
        else:
            arr[k] = BIG_BLOCK

    def claim_track_cell(arr: List[int], gx: int, gy: int, nid: int, wide: bool = False):
        mark_copper(arr, gx, gy, nid)
        if wide:
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                tx, ty = gx + ddx, gy + ddy
                if 0 <= tx < nx and 0 <= ty < ny:
                    mark_halo(arr, tx, ty, nid)

    def claim_via_cell(gx: int, gy: int, nid: int):
        for arr in occs:
            mark_copper(arr, gx, gy, nid)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            tx, ty = gx + dx, gy + dy
            if 0 <= tx < nx and 0 <= ty < ny:
                for arr in occs:
                    mark_halo(arr, tx, ty, nid)

    b_margin = max(2, int(math.ceil((spec.edge_clearance_mm + 0.15) / GRID)))
    for gy in range(ny):
        for gx in range(nx):
            if gx < b_margin or gx >= nx - b_margin or gy < b_margin or gy >= ny - b_margin:
                k = gy * nx + gx
                for arr in occs:
                    arr[k] = BIG_BLOCK

    all_pads: List[Tuple[int, str, float, float, float, float, float, float, bool, int, pcbnew.PAD]] = []
    net_pads: Dict[str, List[Tuple[float, float, bool, int, float, float, float, float]]] = {}
    hole_list: List[Tuple[float, float, float]] = []

    for fp in board.GetFootprints():
        for p in fp.Pads():
            pos = p.GetPosition()
            px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            net_name = p.GetNetname()
            if net_name.startswith("unconnected-"):
                net_name = ""
            attr = p.GetAttribute()
            if attr == pcbnew.PAD_ATTRIB_NPTH:
                dr = pcbnew.ToMM(p.GetDrillSize().x) * 0.5
                hole_list.append((px, py, dr))
                continue
            if not p.IsOnCopperLayer():
                continue
            is_tht = (attr == pcbnew.PAD_ATTRIB_PTH)
            smd_l = 1 if (not is_tht and p.GetLayerSet().Contains(b_cu) and not p.GetLayerSet().Contains(f_cu)) else 0
            if is_tht:
                dr = pcbnew.ToMM(p.GetDrillSize().x) * 0.5
                hole_list.append((px, py, dr))
            bx1, by1, bx2, by2 = _pad_bbox_mm(p)
            nid = net_to_id[net_name] if net_name else nc_id
            all_pads.append((nid, net_name, bx1, by1, bx2, by2, px, py, is_tht, smd_l, p))
            if net_name:
                net_pads.setdefault(net_name, []).append((px, py, is_tht, smd_l, bx1, by1, bx2, by2))

    for hx, hy, dr in hole_list:
        rad_cu = dr + spec.hole_clearance_mm + sig_w * 0.5 + 0.05
        gx1, gy1 = max(0, int((hx - rad_cu - ox) / GRID)), max(0, int((hy - rad_cu - oy) / GRID))
        gx2, gy2 = min(nx - 1, int((hx + rad_cu - ox) / GRID) + 1), min(ny - 1, int((hy + rad_cu - oy) / GRID) + 1)
        if dr >= 1.2:
            for gy in range(gy1, gy2 + 1):
                for gx in range(gx1, gx2 + 1):
                    if math.hypot(ox + gx * GRID - hx, oy + gy * GRID - hy) <= rad_cu:
                        k = gy * nx + gx
                        for arr in occs:
                            arr[k] = BIG_BLOCK

    def _pad_grid_cells(bx1: float, by1: float, bx2: float, by2: float, px: float, py: float) -> List[Tuple[int, int]]:
        cells: List[Tuple[int, int]] = []
        gx0, gy0 = to_g(px, py)
        if 0 <= gx0 < nx and 0 <= gy0 < ny:
            cells.append((gx0, gy0))
        ix1 = max(0, int(math.ceil((bx1 + 0.04 - ox) / GRID)))
        iy1 = max(0, int(math.ceil((by1 + 0.04 - oy) / GRID)))
        ix2 = min(nx - 1, int(math.floor((bx2 - 0.04 - ox) / GRID)))
        iy2 = min(ny - 1, int(math.floor((by2 - 0.04 - oy) / GRID)))
        if ix2 - ix1 <= 12 and iy2 - iy1 <= 12:
            for gy in range(iy1, iy2 + 1):
                for gx in range(ix1, ix2 + 1):
                    if (gx, gy) != (gx0, gy0):
                        cells.append((gx, gy))
        return cells

    pad_copper_cells: List[Tuple[int, int, int, bool, int]] = []
    for nid, _, bx1, by1, bx2, by2, px, py, is_tht, smd_l, _ in all_pads:
        layers = occs if is_tht else (occs[smd_l],)
        for gx, gy in _pad_grid_cells(bx1, by1, bx2, by2, px, py):
            k = gy * nx + gx
            for arr in layers:
                if arr[k] != BIG_BLOCK:
                    arr[k] = nid
            pad_copper_cells.append((nid, gx, gy, is_tht, smd_l))

    for nid, _, bx1, by1, bx2, by2, px, py, is_tht, smd_l, _ in all_pads:
        layers = occs if is_tht else (occs[smd_l],)
        m_eff = (clr + sig_w * 0.5 + 0.08) if is_tht else (clr + sig_w * 0.5 + 0.005)
        gx1 = max(0, int(math.floor((bx1 - m_eff - ox) / GRID)))
        gy1 = max(0, int(math.floor((by1 - m_eff - oy) / GRID)))
        gx2 = min(nx - 1, int(math.ceil((bx2 + m_eff - ox) / GRID)))
        gy2 = min(ny - 1, int(math.ceil((by2 + m_eff - oy) / GRID)))
        for gy in range(gy1, gy2 + 1):
            wy = oy + gy * GRID
            ny_cl = by1 if wy < by1 else (by2 if wy > by2 else wy)
            for gx in range(gx1, gx2 + 1):
                wx = ox + gx * GRID
                nx_cl = bx1 if wx < bx1 else (bx2 if wx > bx2 else wx)
                if math.hypot(wx - nx_cl, wy - ny_cl) <= m_eff:
                    k = gy * nx + gx
                    for arr in layers:
                        cur = arr[k]
                        if cur == 0:
                            arr[k] = -nid
                        elif cur == -nid or cur == nid or cur == BIG_BLOCK:
                            pass
                        elif cur < 0:
                            arr[k] = BIG_BLOCK

    for nid, gx, gy, is_tht, smd_l in pad_copper_cells:
        k = gy * nx + gx
        if is_tht:
            for arr in occs:
                arr[k] = nid
        else:
            occs[smd_l][k] = nid

    # Honor board-level rule-area keepout zones (e.g., 4.0 mm radial MH* keep-outs)
    for z in board.Zones():
        if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
            zbb = z.GetBoundingBox()
            z_cx = pcbnew.ToMM(zbb.GetLeft() + zbb.GetRight()) * 0.5
            z_cy = pcbnew.ToMM(zbb.GetTop() + zbb.GetBottom()) * 0.5
            z_rad = max(pcbnew.ToMM(zbb.GetWidth()), pcbnew.ToMM(zbb.GetHeight())) * 0.5 + 0.15
            zx1 = max(0, int(math.floor((pcbnew.ToMM(zbb.GetLeft()) - 0.15 - ox) / GRID)))
            zy1 = max(0, int(math.floor((pcbnew.ToMM(zbb.GetTop()) - 0.15 - oy) / GRID)))
            zx2 = min(nx - 1, int(math.ceil((pcbnew.ToMM(zbb.GetRight()) + 0.15 - ox) / GRID)))
            zy2 = min(ny - 1, int(math.ceil((pcbnew.ToMM(zbb.GetBottom()) + 0.15 - oy) / GRID)))
            for gy in range(zy1, zy2 + 1):
                wy = oy + gy * GRID
                ro = gy * nx
                for gx in range(zx1, zx2 + 1):
                    if math.hypot(ox + gx * GRID - z_cx, wy - z_cy) <= z_rad:
                        for arr in occs:
                            arr[ro + gx] = BIG_BLOCK

    # Honor footprint rule-area keepout zones (e.g., Bosch BMI088 under-body no-tracks zone)
    for fp in board.GetFootprints():
        is_b_fp = any(
            p.GetLayerSet().Contains(b_cu) and not p.GetLayerSet().Contains(f_cu)
            for p in fp.Pads() if p.IsOnCopperLayer()
        )
        k_arr = occs[1] if is_b_fp else occs[0]
        for z in fp.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
                zbb = z.GetBoundingBox()
                zx1 = max(0, int(math.floor((pcbnew.ToMM(zbb.GetLeft()) - 0.10 - ox) / GRID)))
                zy1 = max(0, int(math.floor((pcbnew.ToMM(zbb.GetTop()) - 0.10 - oy) / GRID)))
                zx2 = min(nx - 1, int(math.ceil((pcbnew.ToMM(zbb.GetRight()) + 0.10 - ox) / GRID)))
                zy2 = min(ny - 1, int(math.ceil((pcbnew.ToMM(zbb.GetBottom()) + 0.10 - oy) / GRID)))
                for gy in range(zy1, zy2 + 1):
                    ro = gy * nx
                    for gx in range(zx1, zx2 + 1):
                        k_arr[ro + gx] = BIG_BLOCK

    via_pad_margin = via_r + clr + 0.04
    via_static = [0] * total_cells
    via_dyn_block = [False] * total_cells
    for gy in range(ny):
        for gx in range(nx):
            if gx < b_margin + 1 or gx >= nx - b_margin - 1 or gy < b_margin + 1 or gy >= ny - b_margin - 1:
                via_static[gy * nx + gx] = BIG_BLOCK
    for hx, hy, dr in hole_list:
        hrad = dr + spec.via_drill_mm * 0.5 + spec.hole_to_hole_mm + 0.08
        gx1, gy1 = max(0, int((hx - hrad - ox) / GRID)), max(0, int((hy - hrad - oy) / GRID))
        gx2, gy2 = min(nx - 1, int((hx + hrad - ox) / GRID) + 1), min(ny - 1, int((hy + hrad - oy) / GRID) + 1)
        for gy in range(gy1, gy2 + 1):
            wy = oy + gy * GRID
            for gx in range(gx1, gx2 + 1):
                if math.hypot(ox + gx * GRID - hx, wy - hy) < hrad:
                    via_static[gy * nx + gx] = BIG_BLOCK
    for pnid, _, bx1, by1, bx2, by2, _, _, is_tht, _, _ in all_pads:
        pm = (via_pad_margin + 0.06) if is_tht else via_pad_margin
        gx1 = max(0, int(math.floor((bx1 - pm - ox) / GRID)))
        gy1 = max(0, int(math.floor((by1 - pm - oy) / GRID)))
        gx2 = min(nx - 1, int(math.ceil((bx2 + pm - ox) / GRID)))
        gy2 = min(ny - 1, int(math.ceil((by2 + pm - oy) / GRID)))
        for gy in range(gy1, gy2 + 1):
            wy = oy + gy * GRID
            ny_cl = by1 if wy < by1 else (by2 if wy > by2 else wy)
            for gx in range(gx1, gx2 + 1):
                k = gy * nx + gx
                if via_static[k] == BIG_BLOCK:
                    continue
                wx = ox + gx * GRID
                nx_cl = bx1 if wx < bx1 else (bx2 if wx > bx2 else wx)
                if math.hypot(wx - nx_cl, wy - ny_cl) < pm:
                    cur = via_static[k]
                    if cur == 0 or cur == pnid:
                        via_static[k] = pnid
                    else:
                        via_static[k] = BIG_BLOCK

    def via_legal(gx: int, gy: int, nid: int) -> bool:
        if gx < b_margin + 1 or gx >= nx - b_margin - 1 or gy < b_margin + 1 or gy >= ny - b_margin - 1:
            return False
        k = gy * nx + gx
        if via_dyn_block[k]:
            return False
        vs = via_static[k]
        if vs != 0 and vs != nid:
            return False
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            tk = (gy + dy) * nx + (gx + dx)
            for arr in occs:
                cv = arr[tk]
                if cv > 0 and cv != nid:
                    return False
        for arr in occs:
            cv = arr[k]
            if cv != 0 and cv != nid and cv != -nid:
                return False
        return True

    def add_track(net_obj, layer_id: int, x1: float, y1: float, x2: float, y2: float, w_mm: float):
        if math.hypot(x2 - x1, y2 - y1) < 0.005:
            return
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I_MM(x1, y1))
        t.SetEnd(pcbnew.VECTOR2I_MM(x2, y2))
        t.SetWidth(pcbnew.FromMM(w_mm))
        t.SetLayer(layer_id)
        t.SetNet(net_obj)
        board.Add(t)

    def mark_via_dyn(gx: int, gy: int):
        for dy in (-1, 0, 1):
            ty = gy + dy
            if 0 <= ty < ny:
                for dx in (-1, 0, 1):
                    tx = gx + dx
                    if 0 <= tx < nx:
                        via_dyn_block[ty * nx + tx] = True

    def add_via(net_obj, nid: int, gx: int, gy: int):
        vx, vy = to_w(gx, gy)
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I_MM(vx, vy))
        v.SetWidth(pcbnew.FromMM(via_d))
        v.SetDrill(pcbnew.FromMM(spec.via_drill_mm))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(f_cu, b_cu)
        v.SetNet(net_obj)
        board.Add(v)
        mark_via_dyn(gx, gy)
        claim_via_cell(gx, gy, nid)

    def bfs_plane_escape(nid: int, gx0: int, gy0: int, start_l: int = 0, max_dist: int = 24) -> Optional[List[Tuple[int, int]]]:
        q = [(gx0, gy0, 0)]
        seen = {(gx0, gy0)}
        parent: Dict[Tuple[int, int], Tuple[int, int]] = {}
        occ_s = occs[start_l]
        while q:
            x, y, d = q.pop(0)
            if d >= 2 and via_legal(x, y, nid):
                path = [(x, y)]
                cur = (x, y)
                while cur in parent:
                    cur = parent[cur]
                    path.append(cur)
                path.reverse()
                return path
            if d >= max_dist:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_, ny_ = x + dx, y + dy
                if (nx_, ny_) in seen or nx_ < b_margin or nx_ >= nx - b_margin or ny_ < b_margin or ny_ >= ny - b_margin:
                    continue
                val = occ_s[ny_ * nx + nx_]
                if val == 0 or val == nid or val == -nid:
                    seen.add((nx_, ny_))
                    parent[(nx_, ny_)] = (x, y)
                    q.append((nx_, ny_, d + 1))
        return None

    def flush_grid_path(net_obj, nid: int, path: List[Tuple[int, int, int]], sx: float, sy: float, dx: float, dy: float, w_mm: float):
        wide = (w_mm > sig_w + 0.01)
        x0, y0 = to_w(path[0][1], path[0][2])
        add_track(net_obj, layer_ids[path[0][0]], sx, sy, x0, y0, sig_w)
        claim_track_cell(occs[path[0][0]], path[0][1], path[0][2], nid, wide=False)

        seg_start = path[0]
        for k in range(1, len(path)):
            prev = path[k - 1]
            cur = path[k]
            arr = occs[cur[0]]
            if cur[0] != prev[0]:
                ax, ay = to_w(seg_start[1], seg_start[2])
                bx, by = to_w(prev[1], prev[2])
                add_track(net_obj, layer_ids[prev[0]], ax, ay, bx, by, w_mm)
                add_via(net_obj, nid, prev[1], prev[2])
                seg_start = cur
            else:
                claim_track_cell(arr, cur[1], cur[2], nid, wide=wide)
                if k == len(path) - 1:
                    ax, ay = to_w(seg_start[1], seg_start[2])
                    bx, by = to_w(cur[1], cur[2])
                    add_track(net_obj, layer_ids[cur[0]], ax, ay, bx, by, w_mm)
                else:
                    nxt = path[k + 1]
                    if nxt[0] == cur[0] and ((cur[1] - prev[1], cur[2] - prev[2]) != (nxt[1] - cur[1], nxt[2] - cur[2])):
                        ax, ay = to_w(seg_start[1], seg_start[2])
                        bx, by = to_w(cur[1], cur[2])
                        add_track(net_obj, layer_ids[cur[0]], ax, ay, bx, by, w_mm)
                        seg_start = cur

        xe, ye = to_w(path[-1][1], path[-1][2])
        add_track(net_obj, layer_ids[path[-1][0]], xe, ye, dx, dy, sig_w)

    ic_pen_f = [0] * total_cells
    ic_pen_b = [0] * total_cells
    via_guard = list(hist_guard) if hist_guard is not None else [0] * total_cells
    for fp in board.GetFootprints():
        if len(fp.Pads()) >= 8:
            bx1, by1, bx2, by2 = _fp_body_bbox_mm(fp, inflate_mm=1.25)
            gx1 = max(0, int((bx1 - ox) / GRID))
            gy1 = max(0, int((by1 - oy) / GRID))
            gx2 = min(nx - 1, int((bx2 - ox) / GRID))
            gy2 = min(ny - 1, int((by2 - oy) / GRID))
            is_b_fp = any(
                p.GetLayerSet().Contains(b_cu) and not p.GetLayerSet().Contains(f_cu)
                for p in fp.Pads() if p.IsOnCopperLayer()
            )
            pen_arr = ic_pen_b if is_b_fp else ic_pen_f
            for gy in range(gy1, gy2 + 1):
                ro = gy * nx
                for gx in range(gx1, gx2 + 1):
                    pen_arr[ro + gx] = 18

    # Soft via-escape guard (+10) on all routing layers around non-GND SMD pads so transit traces
    # take open alleys instead of sitting directly over/under an SMD pad's via-escape cells.
    gnd_nid = net_to_id.get(spec.in1_net, -1)
    for pnid, _, _, _, _, _, ppx, ppy, is_tht, _, _ in all_pads:
        if is_tht or pnid == gnd_nid or pnid == nc_id:
            continue
        pgx, pgy = to_g(ppx, ppy)
        for dy in (-1, 0, 1):
            ty = pgy + dy
            if 0 <= ty < ny:
                ro = ty * nx
                for dx in (-1, 0, 1):
                    tx = pgx + dx
                    if 0 <= tx < nx:
                        via_guard[ro + tx] += 10

    def _extremal_pts(pts: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
        if len(pts) <= 4:
            return pts
        mnx = min(pts, key=lambda p: p[0])
        mxx = max(pts, key=lambda p: p[0])
        mny = min(pts, key=lambda p: p[1])
        mxy = max(pts, key=lambda p: p[1])
        out: List[Tuple[int, int]] = []
        for q in (mnx, mxx, mny, mxy):
            if q not in out:
                out.append(q)
        return out

    def astar_tree(
        nid: int,
        src_layers: List[Tuple[int, int, int]],
        targets: set,
        target_pts: List[Tuple[int, int]],
        weight: float = 1.65,
        max_steps: int = 25000,
        use_ic_pen: bool = True,
    ):
        for s in src_layers:
            if s in targets:
                return [s]

        pts = _extremal_pts(target_pts)
        npts = len(pts)
        p0x, p0y = pts[0]
        p1x, p1y = pts[1] if npts > 1 else (p0x, p0y)
        p2x, p2y = pts[2] if npts > 2 else (p0x, p0y)
        p3x, p3y = pts[3] if npts > 3 else (p0x, p0y)

        tc = total_cells
        targets_int = {tl * tc + ty * nx + tx for tl, tx, ty in targets}
        pq: List[Tuple[float, float, int]] = []
        g_best: Dict[int, float] = {}
        came: Dict[int, int] = {}

        def _h(qx: int, qy: int) -> int:
            if npts == 1:
                return abs(p0x - qx) + abs(p0y - qy)
            d0 = abs(p0x - qx) + abs(p0y - qy)
            d1 = abs(p1x - qx) + abs(p1y - qy)
            d = d0 if d0 < d1 else d1
            if npts >= 3:
                d2 = abs(p2x - qx) + abs(p2y - qy)
                if d2 < d:
                    d = d2
            if npts == 4:
                d3 = abs(p3x - qx) + abs(p3y - qy)
                if d3 < d:
                    d = d3
            return d

        for sl, sx, sy in src_layers:
            st = sl * tc + sy * nx + sx
            if st not in g_best:
                g_best[st] = 0.0
                heapq.heappush(pq, (weight * _h(sx, sy), 0.0, st))

        bm = b_margin
        nx_max = nx - bm
        ny_max = ny - bm
        ic_arrs = (ic_pen_f, ic_pen_b) + (None,) * (n_layers - 2)
        heappop = heapq.heappop
        heappush = heapq.heappush
        vd_blk = via_dyn_block
        vs_arr = via_static
        loffs = layer_offsets
        l_is_h = layer_is_h

        steps = 0
        while pq and steps < max_steps:
            _, g, st = heappop(pq)
            if st in targets_int:
                res: List[Tuple[int, int, int]] = []
                cur = st
                while True:
                    ll, rem = divmod(cur, tc)
                    yy, xx = divmod(rem, nx)
                    res.append((ll, xx, yy))
                    if cur not in came:
                        break
                    cur = came[cur]
                res.reverse()
                return res
            if g > g_best.get(st, 1e18):
                continue
            steps += 1
            l, cell_i = divmod(st, tc)
            y, x = divmod(cell_i, nx)
            occl = occs[l]
            l_off = loffs[l]
            is_h = l_is_h[l]
            ic_arr = ic_arrs[l] if use_ic_pen else None

            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_ = x + ddx
                ny_ = y + ddy
                if nx_ < bm or nx_ >= nx_max or ny_ < bm or ny_ >= ny_max:
                    continue
                nci = cell_i + ddx + ddy * nx
                nxt = l_off + nci
                val = occl[nci]
                if val != 0 and val != nid and val != -nid and nxt not in targets_int:
                    continue
                step_c = 1.0 if ((is_h and ddy == 0) or ((not is_h) and ddx == 0)) else 2.6
                if use_ic_pen:
                    step_c += via_guard[nci]
                    if ic_arr is not None:
                        step_c += ic_arr[nci]
                ng = g + step_c
                if ng < g_best.get(nxt, 1e18):
                    g_best[nxt] = ng
                    came[nxt] = st
                    heappush(pq, (ng + weight * _h(nx_, ny_), ng, nxt))

            if not vd_blk[cell_i] and (vs_arr[cell_i] == 0 or vs_arr[cell_i] == nid) and via_legal(x, y, nid):
                f_add = weight * _h(x, y)
                ng = g + 4.0
                for nl in all_layer_idxs:
                    if nl == l:
                        continue
                    nxt = loffs[nl] + cell_i
                    other = occs[nl][cell_i]
                    if other == 0 or other == nid or other == -nid or nxt in targets_int:
                        if ng < g_best.get(nxt, 1e18):
                            g_best[nxt] = ng
                            came[nxt] = st
                            heappush(pq, (ng + f_add, ng, nxt))
        return None

    # 1. Unbroken solid In1.Cu GND plane
    plane_nets = {spec.in1_net}
    plane_anchors: Dict[str, List[Tuple[float, float, bool, int, float, float, float, float]]] = {}
    fallback_plane_pads: Dict[str, List[Tuple[float, float, bool, int, float, float, float, float]]] = {}
    for pnet in sorted(plane_nets):
        if pnet not in net_pads:
            continue
        nid = net_to_id[pnet]
        net_obj = board.FindNet(pnet)
        for px, py, is_tht, smd_l, bx1, by1, bx2, by2 in net_pads[pnet]:
            if is_tht:
                plane_anchors.setdefault(pnet, []).append((px, py, True, 0, bx1, by1, bx2, by2))
        handled_pads = set()
        for fp in board.GetFootprints():
            f_pads = [p for p in fp.Pads() if p.IsOnCopperLayer() and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.GetNetname() == pnet]
            if len(f_pads) < 2:
                continue
            big_ep = None
            for p in f_pads:
                sz = p.GetSize()
                if pcbnew.ToMM(sz.x) * pcbnew.ToMM(sz.y) >= 1.8:
                    big_ep = p
                    break
            if big_ep is None:
                continue
            ep_l = 1 if (big_ep.GetLayerSet().Contains(b_cu) and not big_ep.GetLayerSet().Contains(f_cu)) else 0
            ep_occ = occs[ep_l]
            ep_lid = layer_ids[ep_l]
            epos = big_ep.GetPosition()
            epx, epy = pcbnew.ToMM(epos.x), pcbnew.ToMM(epos.y)
            ebx1, eby1, ebx2, eby2 = _pad_bbox_mm(big_ep)
            egx, egy = to_g(epx, epy)
            if via_legal(egx, egy, nid):
                add_via(net_obj, nid, egx, egy)
                plane_anchors.setdefault(pnet, []).append((epx, epy, True, ep_l, ebx1, eby1, ebx2, eby2))
                handled_pads.add((round(epx, 3), round(epy, 3), ep_l))
                for p in f_pads:
                    if p is big_ep:
                        continue
                    pp = p.GetPosition()
                    px, py = pcbnew.ToMM(pp.x), pcbnew.ToMM(pp.y)
                    mx, my = (epx, py) if abs(px - epx) >= abs(py - epy) else (px, epy)
                    add_track(net_obj, ep_lid, px, py, mx, my, sig_w)
                    add_track(net_obj, ep_lid, mx, my, epx, epy, sig_w)
                    sx_g, sy_g = to_g(px, py)
                    mx_g, my_g = to_g(mx, my)
                    for step_x in range(min(sx_g, mx_g), max(sx_g, mx_g) + 1):
                        mark_copper(ep_occ, step_x, sy_g, nid)
                    for step_y in range(min(sy_g, my_g), max(sy_g, my_g) + 1):
                        mark_copper(ep_occ, sx_g, step_y, nid)
                    handled_pads.add((round(px, 3), round(py, 3), ep_l))

        for px, py, is_tht, smd_l, bx1, by1, bx2, by2 in net_pads[pnet]:
            if is_tht or (round(px, 3), round(py, 3), smd_l) in handled_pads:
                continue
            gx0, gy0 = to_g(px, py)
            if via_legal(gx0, gy0, nid):
                add_via(net_obj, nid, gx0, gy0)
                plane_anchors.setdefault(pnet, []).append((px, py, True, smd_l, bx1, by1, bx2, by2))
                continue
            esc = bfs_plane_escape(nid, gx0, gy0, start_l=smd_l, max_dist=24)
            if esc is not None:
                gp = [(smd_l, gx, gy) for gx, gy in esc]
                vx, vy = to_w(esc[-1][0], esc[-1][1])
                flush_grid_path(net_obj, nid, gp, px, py, vx, vy, sig_w)
                add_via(net_obj, nid, esc[-1][0], esc[-1][1])
                plane_anchors.setdefault(pnet, []).append((vx, vy, True, smd_l, vx - 0.1, vy - 0.1, vx + 0.1, vy + 0.1))
            else:
                fallback_plane_pads.setdefault(pnet, []).append((px, py, False, smd_l, bx1, by1, bx2, by2))

    route_items: List[Tuple[str, List[Tuple[float, float, bool, int, float, float, float, float]]]] = []
    for net_name, pads in net_pads.items():
        if net_name in plane_nets:
            if net_name in fallback_plane_pads and net_name in plane_anchors:
                for pad_tup in fallback_plane_pads[net_name]:
                    fx, fy = pad_tup[0], pad_tup[1]
                    nearest = min(plane_anchors[net_name], key=lambda a: abs(a[0] - fx) + abs(a[1] - fy))
                    route_items.append((net_name, [pad_tup, nearest]))
            continue
        if len(pads) >= 2:
            route_items.append((net_name, list(pads)))

    def _pad_start_nodes(px: float, py: float, is_tht: bool, smd_l: int, bx1: float, by1: float, bx2: float, by2: float) -> List[Tuple[int, int, int]]:
        if is_tht:
            gx0, gy0 = to_g(px, py)
            return [(ll, gx0, gy0) for ll in all_layer_idxs]
        cells = _pad_grid_cells(bx1, by1, bx2, by2, px, py)
        return [(smd_l, gx, gy) for gx, gy in cells]

    def _record_path_into_set(path: List[Tuple[int, int, int]], dest_set: set, dest_pts: List[Tuple[int, int]]):
        seen_xy = set(dest_pts)
        for k, node in enumerate(path):
            dest_set.add(node)
            xy = (node[1], node[2])
            if xy not in seen_xy:
                seen_xy.add(xy)
                dest_pts.append(xy)
            if k > 0 and path[k - 1][0] != node[0]:
                vx, vy = path[k - 1][1], path[k - 1][2]
                for vl in all_layer_idxs:
                    dest_set.add((vl, vx, vy))

    # Direct-bridge adjacent same-net pins on the same footprint (e.g., TPS26631 IN pins 1-2-3, OUT 18-19-20)
    pre_bridged_pairs: Set[Tuple[str, Tuple[int, int], Tuple[int, int]]] = set()
    for fp in board.GetFootprints():
        by_net_fp: Dict[str, List[Tuple[float, float, int]]] = {}
        for p in fp.Pads():
            if not p.IsOnCopperLayer() or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            nn = p.GetNetname()
            if not nn or nn.startswith("unconnected-") or nn in plane_nets:
                continue
            pp = p.GetPosition()
            pl = 1 if (p.GetLayerSet().Contains(b_cu) and not p.GetLayerSet().Contains(f_cu)) else 0
            by_net_fp.setdefault(nn, []).append((pcbnew.ToMM(pp.x), pcbnew.ToMM(pp.y), pl))
        for nn, plist in by_net_fp.items():
            if len(plist) < 2:
                continue
            nid = net_to_id[nn]
            net_obj = board.FindNet(nn)
            for i in range(len(plist)):
                x1, y1, l1 = plist[i]
                for j in range(i + 1, len(plist)):
                    x2, y2, l2 = plist[j]
                    if l1 != l2 or math.hypot(x2 - x1, y2 - y1) > 1.35:
                        continue
                    # Only bridge if aligned along X or Y and no foreign pad sits between them
                    if abs(x1 - x2) < 0.15 or abs(y1 - y2) < 0.15:
                        blocked = False
                        for pnid, _, bx1, by1, bx2, by2, px, py, _, pl, _ in all_pads:
                            if pnid != nid and pl == l1:
                                if abs(x1 - x2) < 0.15 and abs(px - x1) < 0.4 and min(y1, y2) + 0.05 < py < max(y1, y2) - 0.05:
                                    blocked = True; break
                                if abs(y1 - y2) < 0.15 and abs(py - y1) < 0.4 and min(x1, x2) + 0.05 < px < max(x1, x2) - 0.05:
                                    blocked = True; break
                        if not blocked:
                            add_track(net_obj, layer_ids[l1], x1, y1, x2, y2, 0.22)
                            g1, g2 = to_g(x1, y1), to_g(x2, y2)
                            for gx in range(min(g1[0], g2[0]), max(g1[0], g2[0]) + 1):
                                for gy in range(min(g1[1], g2[1]), max(g1[1], g2[1]) + 1):
                                    mark_copper(occs[l1], gx, gy, nid)
                            pre_bridged_pairs.add((nn, g1, g2))
                            pre_bridged_pairs.add((nn, g2, g1))

    routed_cnt = 0
    failed_cnt = 0
    net_uf: Dict[str, List[int]] = {}
    net_comp_cells: Dict[str, Dict[int, set]] = {}
    net_comp_pts: Dict[str, Dict[int, List[Tuple[int, int]]]] = {}

    def uf_find(par: List[int], i: int) -> int:
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i

    for net_name, pads in route_items:
        nid = net_to_id[net_name]
        net_obj = board.FindNet(net_name)
        n = len(pads)
        par = list(range(n))
        comp_cells: Dict[int, set] = {}
        comp_pts: Dict[int, List[Tuple[int, int]]] = {}
        for i, pt in enumerate(pads):
            nodes = _pad_start_nodes(*pt)
            comp_cells[i] = set(nodes)
            comp_pts[i] = [(nodes[0][1], nodes[0][2])]

        # Merge any already direct-bridged same-IC pin pairs into the same union-find component
        for i in range(n):
            gi = to_g(pads[i][0], pads[i][1])
            for j in range(i + 1, n):
                gj = to_g(pads[j][0], pads[j][1])
                if (net_name, gi, gj) in pre_bridged_pairs:
                    ri, rj = uf_find(par, i), uf_find(par, j)
                    if ri != rj:
                        comp_cells[ri] |= comp_cells.pop(rj)
                        comp_pts[ri].extend(comp_pts.pop(rj))
                        par[rj] = ri
                        routed_cnt += 1

        short_pairs = []
        for i in range(n):
            xi, yi, _, li = pads[i][:4]
            for j in range(i + 1, n):
                xj, yj, _, lj = pads[j][:4]
                if li != lj:
                    continue
                d = abs(xi - xj) + abs(yi - yj)
                if d <= 3.5:
                    blocked_mid = False
                    if abs(yi - yj) < 0.25:
                        lo, hi = min(xi, xj), max(xi, xj)
                        for pnid, _, _, _, _, _, px, py, _, pl, _ in all_pads:
                            if pnid != nid and pl == li and abs(py - yi) < 0.25 and lo + 0.1 < px < hi - 0.1:
                                blocked_mid = True
                                break
                    elif abs(xi - xj) < 0.25:
                        lo, hi = min(yi, yj), max(yi, yj)
                        for pnid, _, _, _, _, _, px, py, _, pl, _ in all_pads:
                            if pnid != nid and pl == li and abs(px - xi) < 0.25 and lo + 0.1 < py < hi - 0.1:
                                blocked_mid = True
                                break
                    if not blocked_mid:
                        short_pairs.append((d, i, j))
        short_pairs.sort()
        for _, i, j in short_pairs:
            ri, rj = uf_find(par, i), uf_find(par, j)
            if ri == rj:
                continue
            src_nodes = _pad_start_nodes(*pads[i])
            path = astar_tree(nid, src_nodes, comp_cells[rj], comp_pts[rj], weight=1.1, max_steps=15000, use_ic_pen=False)
            if path is not None:
                tx, ty = to_w(path[-1][1], path[-1][2])
                flush_grid_path(net_obj, nid, path, pads[i][0], pads[i][1], tx, ty, sig_w)
                routed_cnt += 1
                comp_cells[ri] |= comp_cells.pop(rj)
                comp_pts[ri].extend(comp_pts.pop(rj))
                _record_path_into_set(path, comp_cells[ri], comp_pts[ri])
                par[rj] = ri

        net_uf[net_name] = par
        net_comp_cells[net_name] = comp_cells
        net_comp_pts[net_name] = comp_pts

    ic_pad_xy = set()
    for fp in board.GetFootprints():
        if len(fp.Pads()) >= 8:
            for p in fp.Pads():
                if p.IsOnCopperLayer():
                    pp = p.GetPosition()
                    ic_pad_xy.add((round(pcbnew.ToMM(pp.x), 2), round(pcbnew.ToMM(pp.y), 2)))

    pri_rank = {nm: idx for idx, nm in enumerate(priority_nets or [])}

    def net_priority(item):
        nm, pads = item
        if nm in pri_rank:
            return (-2, pri_rank[nm], len(pads), 0.0)
        touches_ic = 0 if any((round(p[0], 2), round(p[1], 2)) in ic_pad_xy for p in pads) else 1
        span = (max(p[0] for p in pads) - min(p[0] for p in pads)) + (max(p[1] for p in pads) - min(p[1] for p in pads))
        return (1 if len(pads) >= 8 else 0, touches_ic, len(pads), span)

    route_items.sort(key=net_priority)

    all_missed: List[Tuple[str, int, object, int, int, tuple]] = []
    for net_name, pads in route_items:
        nid = net_to_id[net_name]
        net_obj = board.FindNet(net_name)
        par = net_uf[net_name]
        comp_cells = net_comp_cells[net_name]
        comp_pts = net_comp_pts[net_name]

        roots = sorted({uf_find(par, i) for i in range(len(pads))})
        if len(roots) <= 1:
            continue
        main_r = max(roots, key=lambda r: len(comp_cells[r]))
        for i in range(len(pads)):
            ri = uf_find(par, i)
            if ri == main_r:
                continue
            src_nodes = _pad_start_nodes(*pads[i])
            path = astar_tree(nid, src_nodes, comp_cells[main_r], comp_pts[main_r], weight=1.50, max_steps=35000, use_ic_pen=True)
            if path is None:
                all_missed.append((net_name, nid, net_obj, i, main_r, pads[i]))
                continue
            tx, ty = to_w(path[-1][1], path[-1][2])
            flush_grid_path(net_obj, nid, path, pads[i][0], pads[i][1], tx, ty, sig_w)
            routed_cnt += 1
            if ri in comp_cells:
                comp_cells[main_r] |= comp_cells.pop(ri)
                comp_pts[main_r].extend(comp_pts.pop(ri))
            _record_path_into_set(path, comp_cells[main_r], comp_pts[main_r])
            par[ri] = main_r

    print(f"  [ROUTE] {spec.name}: pass1 routed={routed_cnt}, deferred={len(all_missed)}", flush=True)
    missed_names: List[str] = []
    missed_xy: List[Tuple[float, float]] = []
    for nm, nid, net_obj, pi, main_r, pad_tup in all_missed:
        par = net_uf[nm]
        if uf_find(par, pi) == uf_find(par, main_r):
            continue
        mr = uf_find(par, main_r)
        comp_cells = net_comp_cells[nm]
        comp_pts = net_comp_pts[nm]
        ri = uf_find(par, pi)
        src_nodes = _pad_start_nodes(*pad_tup)
        path = astar_tree(nid, src_nodes, comp_cells[mr], comp_pts[mr], weight=1.15, max_steps=120000, use_ic_pen=False)
        if path is None:
            dst_set = set(src_nodes)
            dst_pts = [(src_nodes[0][1], src_nodes[0][2])]
            tree_seeds = list(comp_cells[mr])
            if len(tree_seeds) > 256:
                tree_seeds = tree_seeds[::max(1, len(tree_seeds) // 256)]
            rev_path = astar_tree(nid, tree_seeds, dst_set, dst_pts, weight=1.15, max_steps=120000, use_ic_pen=False)
            if rev_path is not None:
                rev_path.reverse()
                path = rev_path
        if path is None:
            path = astar_tree(nid, src_nodes, comp_cells[mr], comp_pts[mr], weight=2.2, max_steps=120000, use_ic_pen=False)
        if path is None:
            failed_cnt += 1
            if nm not in missed_names:
                missed_names.append(nm)
            missed_xy.append((pad_tup[0], pad_tup[1]))
            print(f"  [ROUTE MISS] {spec.name}: net={nm} ({pad_tup[0]:.2f},{pad_tup[1]:.2f})")
        else:
            tx, ty = to_w(path[-1][1], path[-1][2])
            flush_grid_path(net_obj, nid, path, pad_tup[0], pad_tup[1], tx, ty, sig_w)
            routed_cnt += 1
            if ri in comp_cells and ri != mr:
                comp_cells[mr] |= comp_cells.pop(ri)
                comp_pts[mr].extend(comp_pts.pop(ri))
            _record_path_into_set(path, comp_cells[mr], comp_pts[mr])
            par[ri] = mr

    return routed_cnt, failed_cnt, missed_names, missed_xy


def _inject_2oz_enig_stackup(pcb_path: Path, copper_layers: int = 6) -> None:
    """Update `.kicad_pcb` `(setup ...)` with Isola 370HR, 2 oz outer/power Cu, ENIG finish."""
    txt = pcb_path.read_text(encoding="utf-8")
    if "(stackup" in txt:
        return
    if copper_layers >= 6:
        # Mirror-symmetric 2/2/1/1/2/2 oz Isola 370HR stackup, EXACT 1.600 mm finished thickness
        stackup_block = (
            '\t\t(stackup\n'
            '\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))\n'
            '\t\t\t(layer "F.Paste" (type "Top Solder Paste"))\n'
            '\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.015))\n'
            '\t\t\t(layer "F.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.180) (material "Isola 370HR") (epsilon_r 4.0) (loss_tangent 0.02))\n'
            '\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "dielectric 2" (type "core") (thickness 0.330) (material "Isola 370HR") (epsilon_r 4.1) (loss_tangent 0.02))\n'
            '\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.035))\n'
            '\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.200) (material "Isola 370HR") (epsilon_r 4.0) (loss_tangent 0.02))\n'
            '\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.035))\n'
            '\t\t\t(layer "dielectric 4" (type "core") (thickness 0.330) (material "Isola 370HR") (epsilon_r 4.1) (loss_tangent 0.02))\n'
            '\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.180) (material "Isola 370HR") (epsilon_r 4.0) (loss_tangent 0.02))\n'
            '\t\t\t(layer "B.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.015))\n'
            '\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))\n'
            '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))\n'
            '\t\t\t(copper_finish "ENIG")\n'
            '\t\t\t(dielectric_constraints no)\n'
            '\t\t)\n'
        )
    else:
        # Mirror-symmetric 2/2/2/2 oz Isola 370HR stackup, EXACT 1.600 mm finished thickness
        stackup_block = (
            '\t\t(stackup\n'
            '\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))\n'
            '\t\t\t(layer "F.Paste" (type "Top Solder Paste"))\n'
            '\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.015))\n'
            '\t\t\t(layer "F.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.210) (material "Isola 370HR") (epsilon_r 4.0) (loss_tangent 0.02))\n'
            '\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "dielectric 2" (type "core") (thickness 0.870) (material "Isola 370HR") (epsilon_r 4.1) (loss_tangent 0.02))\n'
            '\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.210) (material "Isola 370HR") (epsilon_r 4.0) (loss_tangent 0.02))\n'
            '\t\t\t(layer "B.Cu" (type "copper") (thickness 0.070))\n'
            '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.015))\n'
            '\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))\n'
            '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))\n'
            '\t\t\t(copper_finish "ENIG")\n'
            '\t\t\t(dielectric_constraints no)\n'
            '\t\t)\n'
        )
    marker = "\t(setup\n"
    idx = txt.find(marker)
    if idx >= 0:
        pos = idx + len(marker)
        pcb_path.write_text(txt[:pos] + stackup_block + txt[pos:], encoding="utf-8")


def write_kicad_pcb(spec: BoardSpec, sch_path: Path) -> Tuple[Path, int, int, int]:
    pcb_path = spec.out_dir / f"{spec.name}.kicad_pcb"
    pad_to_canon = _extract_canonical_netlist(sch_path)

    board = pcbnew.BOARD()
    board.SetCopperLayerCount(spec.copper_layers)

    tb = board.GetTitleBlock()
    tb.SetTitle(spec.title)
    tb.SetDate("2026-12-26")
    tb.SetRevision(spec.rev)
    tb.SetCompany("3U Wildfire-Monitoring CubeSat Project")

    ds = board.GetDesignSettings()
    ds.m_CopperEdgeClearance = pcbnew.FromMM(spec.edge_clearance_mm)
    ds.m_MinClearance = pcbnew.FromMM(spec.clearance_mm)
    ds.m_TrackMinWidth = pcbnew.FromMM(0.10)
    ds.m_ViasMinSize = pcbnew.FromMM(0.40)
    ds.m_SolderMaskMinWidth = 0
    ds.m_SolderMaskMargin = 0

    _add_board_outline(board, spec.origin_x, spec.origin_y, spec.board_w, spec.board_h)

    all_net_names = sorted(
        {n for c in spec.components for n in c.pins.values() if n}
        | set(pad_to_canon.values())
        | {n for n in (spec.in1_net, spec.in2_net) if n}
    )
    net_map: Dict[str, pcbnew.NETINFO_ITEM] = {}
    for code, nname in enumerate(all_net_names, start=1):
        ni = pcbnew.NETINFO_ITEM(board, nname, code)
        board.Add(ni)
        net_map[nname] = ni

    placed_boxes_f: List[Tuple[float, float, float, float]] = []
    placed_boxes_b: List[Tuple[float, float, float, float]] = []
    fps_by_ref: Dict[str, pcbnew.FOOTPRINT] = {}
    for c in spec.components:
        fp = pcbnew.Cast_to_FOOTPRINT(_load_cached_fp(c.footprint).Duplicate(False))
        lib_name, fp_name = c.footprint.split(":", 1)
        fp.SetFPID(pcbnew.LIB_ID(lib_name, fp_name))
        fp.SetReference(c.ref)
        fp.SetValue(c.value)
        fp.SetPath(pcbnew.KIID_PATH(f"/{c.sym_uuid}"))
        fp.SetExcludedFromBOM(not c.in_bom)
        fp.SetExcludedFromPosFiles(not c.on_board or c.ref.startswith("MH") or c.ref.startswith("TP"))
        for fname, fval in (
            ("Description", c.description),
            ("Datasheet", c.datasheet),
            ("MPN", c.mpn),
            ("TempGrade", c.temp_grade),
            ("SoleSource", c.sole_source),
        ):
            try:
                fp.SetField(fname, fval)
                fld = fp.GetField(fname)
                if fld is not None:
                    fld.SetVisible(False)
                    fld.SetLayer(pcbnew.F_Fab)
            except Exception:
                pass
        fp.SetOrientationDegrees(c.pcb_rot)
        if c.pcb_pos is not None:
            fp.SetPosition(pcbnew.VECTOR2I_MM(c.pcb_pos[0], c.pcb_pos[1]))
        fp.Reference().SetTextSize(pcbnew.VECTOR2I_MM(0.80, 0.80))
        fp.Reference().SetTextThickness(pcbnew.FromMM(0.12))
        fp.Value().SetVisible(False)
        for p in fp.Pads():
            pnum = p.GetNumber().strip()
            net_name = pad_to_canon.get((c.ref, pnum), c.pins.get(pnum, ""))
            if net_name and net_name in net_map:
                p.SetNet(net_map[net_name])
        board.Add(fp)
        if c.pcb_layer == "B.Cu":
            fp.SetLayerAndFlip(board.GetLayerID("B.Cu"))
            fp.Reference().SetLayer(pcbnew.B_Fab)
        else:
            fp.Reference().SetLayer(pcbnew.F_Fab)
        fps_by_ref[c.ref] = fp
        if c.pcb_pos is not None:
            if c.ref.startswith("MH"):
                cx, cy = c.pcb_pos
                mh_bb = (cx - 4.35, cy - 4.35, cx + 4.35, cy + 4.35)
                placed_boxes_f.append(mh_bb)
                placed_boxes_b.append(mh_bb)
                kz = pcbnew.ZONE(board)
                kz.SetIsRuleArea(True)
                kz.SetDoNotAllowZoneFills(True)
                kz.SetDoNotAllowTracks(True)
                kz.SetDoNotAllowVias(True)
                kz.SetDoNotAllowFootprints(False)
                kz.SetDoNotAllowPads(False)
                lset = pcbnew.LSET()
                for lname in (("F.Cu", "B.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu") if spec.copper_layers >= 6 else ("F.Cu", "B.Cu", "In1.Cu", "In2.Cu")):
                    lset.AddLayer(board.GetLayerID(lname))
                kz.SetLayerSet(lset)
                ol = kz.Outline()
                ol.NewOutline()
                for k_i in range(16):
                    ang = (2.0 * math.pi * k_i) / 16.0
                    ol.Append(pcbnew.FromMM(cx + 4.15 * math.cos(ang)), pcbnew.FromMM(cy + 4.15 * math.sin(ang)))
                board.Add(kz)
            else:
                bb = _fp_body_bbox_mm(fp, inflate_mm=0.20)
                is_tht = any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in fp.Pads())
                if is_tht:
                    placed_boxes_f.append(bb)
                    placed_boxes_b.append(bb)
                elif c.pcb_layer == "B.Cu":
                    placed_boxes_b.append(bb)
                else:
                    placed_boxes_f.append(bb)

    _auto_place_group_footprints(spec, placed_boxes_f, placed_boxes_b, fps_by_ref)

    for rx, ry, text, sz in spec.silk_notes:
        t = pcbnew.PCB_TEXT(board)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetText(text)
        sz_eff = max(0.85, sz)
        t.SetPosition(pcbnew.VECTOR2I_MM(spec.origin_x + rx, spec.origin_y + ry))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetTextSize(pcbnew.VECTOR2I_MM(sz_eff, sz_eff))
        t.SetTextThickness(pcbnew.FromMM(max(0.14, sz_eff * 0.16)))
        board.Add(t)

    if spec.in1_net in net_map:
        _add_plane_zone(board, "In1.Cu", net_map[spec.in1_net], spec.origin_x, spec.origin_y, spec.board_w, spec.board_h, inset=0.60)
    if spec.in2_net in net_map:
        pwr_layer = "In4.Cu" if spec.copper_layers >= 6 else "In2.Cu"
        _add_plane_zone(board, pwr_layer, net_map[spec.in2_net], spec.origin_x, spec.origin_y, spec.board_w, spec.board_h, inset=0.60)

    print(f"  [STEP] {spec.name}: placement done ({len(spec.components)} comps); routing...", flush=True)
    priority_nets: List[str] = []
    GRID = 0.25
    hnx = int(math.ceil(spec.board_w / GRID)) + 1
    hny = int(math.ceil(spec.board_h / GRID)) + 1
    hist_guard = [0] * (hnx * hny)
    routed, failed = 0, 1
    for attempt in range(8):
        for tr in list(board.GetTracks()):
            board.Remove(tr)
        routed, failed, missed_names, missed_xy = _route_board(
            board, spec, priority_nets=priority_nets, hist_guard=hist_guard,
        )
        print(f"  [STEP] {spec.name}: attempt {attempt + 1} routed={routed} misses={failed}", flush=True)
        if failed == 0:
            break
        # Classic McMurchie-Ebeling PathFinder history bubble around missed pad coordinates
        for mpx, mpy in missed_xy:
            mgx = int(round((mpx - spec.origin_x) / GRID))
            mgy = int(round((mpy - spec.origin_y) / GRID))
            for dy in (-3, -2, -1, 0, 1, 2, 3):
                ty = mgy + dy
                if 0 <= ty < hny:
                    ro = ty * hnx
                    for dx in (-3, -2, -1, 0, 1, 2, 3):
                        tx = mgx + dx
                        if 0 <= tx < hnx:
                            hist_guard[ro + tx] += 35
        for nm in missed_names:
            if nm in priority_nets:
                priority_nets.remove(nm)
            priority_nets.insert(0, nm)
        if len(priority_nets) > 40:
            priority_nets = priority_nets[:40]

    print(f"  [STEP] {spec.name}: widening power/HV tracks...", flush=True)
    widened = _fatten_power_tracks(board, spec)
    print(f"  [STEP] {spec.name}: widened {widened} tracks; saving PCB...", flush=True)
    pcbnew.SaveBoard(str(pcb_path), board)
    _inject_2oz_enig_stackup(pcb_path, copper_layers=spec.copper_layers)
    return pcb_path, routed, failed, widened


def export_board_outputs(spec: BoardSpec) -> Dict[str, str]:
    out = spec.out_dir / "outputs"
    gerb = out / "gerbers"
    gerb.mkdir(parents=True, exist_ok=True)
    sch = spec.out_dir / f"{spec.name}.kicad_sch"
    pcb = spec.out_dir / f"{spec.name}.kicad_pcb"

    erc_json = out / f"{spec.name}_erc.json"
    drc_json = out / f"{spec.name}_drc.json"

    def run(cmd: List[str], check: bool = False):
        return subprocess.run(cmd, capture_output=True, text=True, check=check)

    r_erc = run([
        "kicad-cli", "sch", "erc",
        "--format", "json", "--severity-all",
        "-o", str(erc_json), str(sch),
    ])
    r_drc = run([
        "kicad-cli", "pcb", "drc",
        "--format", "json", "--severity-all",
        "--schematic-parity", "--refill-zones", "--save-board",
        "-o", str(drc_json), str(pcb),
    ])

    run(["kicad-cli", "sch", "export", "pdf", "-o", str(out / f"{spec.name}_schematic.pdf"), str(sch)], check=True)
    run([
        "kicad-cli", "sch", "export", "bom",
        "--fields", "Reference,Value,Footprint,MPN,TempGrade,SoleSource,${QUANTITY},${DNP}",
        "--labels", "Reference,Value,Footprint,MPN,TempGrade,SoleSource,Qty,DNP",
        "-o", str(out / f"{spec.name}_bom.csv"), str(sch),
    ], check=True)
    run(["kicad-cli", "pcb", "export", "gerbers", "-o", str(gerb) + "/", str(pcb)], check=True)
    run(["kicad-cli", "pcb", "export", "drill", "-o", str(gerb) + "/", str(pcb)], check=True)
    run(["kicad-cli", "pcb", "export", "pos", "--units", "mm", "--format", "csv", "-o", str(out / f"{spec.name}_pos.csv"), str(pcb)], check=True)
    run([
        "kicad-cli", "pcb", "render",
        "-w", "1400", "-h", "1050", "--side", "top", "--quality", "basic",
        "-o", str(out / f"{spec.name}_top_3d.png"), str(pcb),
    ], check=True)
    run([
        "kicad-cli", "pcb", "render",
        "-w", "1400", "-h", "1050", "--perspective", "--rotate", "-45,0,35",
        "--quality", "basic",
        "-o", str(out / f"{spec.name}_iso_3d.png"), str(pcb),
    ], check=True)

    # Clean up any stale KiCad lock files
    for lck in spec.out_dir.glob("~*.lck"):
        try:
            lck.unlink()
        except OSError:
            pass

    erc_data = json.loads(erc_json.read_text(encoding="utf-8"))
    erc_errors = sum(1 for s in erc_data.get("sheets", []) for v in s.get("violations", []) if v.get("severity") == "error")
    erc_warns = sum(1 for s in erc_data.get("sheets", []) for v in s.get("violations", []) if v.get("severity") == "warning")

    drc_data = json.loads(drc_json.read_text(encoding="utf-8"))
    drc_errors = sum(1 for v in drc_data.get("violations", []) if v.get("severity") == "error")
    drc_warns = sum(1 for v in drc_data.get("violations", []) if v.get("severity") == "warning")
    unconn = len(drc_data.get("unconnected_items", []))
    parity_errs = sum(1 for v in drc_data.get("schematic_parity", []) if v.get("severity") == "error")
    parity_warns = sum(1 for v in drc_data.get("schematic_parity", []) if v.get("severity") == "warning")

    return {
        "erc_rc": str(r_erc.returncode),
        "erc_errors": str(erc_errors),
        "erc_warnings": str(erc_warns),
        "drc_rc": str(r_drc.returncode),
        "drc_errors": str(drc_errors),
        "drc_warnings": str(drc_warns),
        "unconnected": str(unconn),
        "parity_errors": str(parity_errs),
        "parity_warnings": str(parity_warns),
    }


def build_board(spec: BoardSpec) -> Dict[str, str]:
    validate_single_pin_nets(spec, strict=True)
    spec.out_dir.mkdir(parents=True, exist_ok=True)
    pro = write_kicad_pro(spec)
    sch = write_kicad_sch(spec)
    pcb, routed, failed, widened = write_kicad_pcb(spec, sch)
    stats = export_board_outputs(spec)
    stats.update({
        "name": spec.name,
        "components": str(len(spec.components)),
        "routed_edges": str(routed),
        "route_misses": str(failed),
        "widened_tracks": str(widened),
        "pro": str(pro),
        "sch": str(sch),
        "pcb": str(pcb),
    })
    print(
        f"[{spec.name}] comps={len(spec.components)} routed={routed} widened={widened} misses={failed} | "
        f"ERC={stats['erc_errors']}E/{stats['erc_warnings']}W | "
        f"DRC={stats['drc_errors']}E/{stats['drc_warnings']}W | "
        f"unconn={stats['unconnected']} | parity={stats['parity_errors']}E/{stats['parity_warnings']}W"
    )
    return stats
