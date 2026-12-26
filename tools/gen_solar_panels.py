#!/usr/bin/env python3
"""Generate hardware/06_solar_panels (3U GaAs Solar Panel PCB, 82.6 x 320.0 mm, 4-layer)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_builder import BoardSpec, Component, build_board

REPO_ROOT = Path(__file__).resolve().parent.parent


class AutoRef:
    def __init__(self) -> None:
        self._cnt: Dict[str, int] = {}

    def next(self, prefix: str) -> str:
        n = self._cnt.get(prefix, 0) + 1
        self._cnt[prefix] = n
        return f"{prefix}{n}"


def make_solar_panels_spec() -> BoardSpec:
    ar = AutoRef()
    ox, oy, w, h = 100.0, 100.0, 82.6, 320.0
    spec = BoardSpec(
        name="solar_panels",
        title="3U Wildfire CubeSat - 7S GaAs Solar Panel Assembly",
        rev="1.1",
        out_dir=REPO_ROOT / "hardware" / "06_solar_panels",
        board_w=w,
        board_h=h,
        origin_x=ox,
        origin_y=oy,
        is_pc104=False,
        copper_layers=4,
        in1_net="GND",
        in2_net="PV_OUT",
        hv_nets={"PV_OUT", "PV_STR", "CELL_N1", "CELL_N2", "CELL_N3", "CELL_N4", "CELL_N5", "CELL_N6"},
        custom_mh={
            "MH1": (ox + 4.5, oy + 6.0),
            "MH2": (ox + w - 4.5, oy + 6.0),
            "MH3": (ox + 4.5, oy + h * 0.5),
            "MH4": (ox + w - 4.5, oy + h * 0.5),
            "MH5": (ox + 4.5, oy + h - 6.0),
            "MH6": (ox + w - 4.5, oy + h - 6.0),
        },
        pcb_zones={
            "CELL_STRING": (12.0, 18.0, 70.0, 260.0),
            "BYPASS_PROTECTION": (12.0, 262.0, 70.0, 310.0),
            "SENSORS_HARNESS": (12.0, 18.0, 70.0, 110.0),
        },
        silk_notes=[
            (w * 0.5, 4.0, "3U 7S GaAs SOLAR PANEL | Vmp=16.87V | Voc=18.9V", 1.2),
            (w * 0.5, h - 4.0, "4L 2OZ ENIG | BYPASS x7 | BLOCK x2 | TVS | SUN+NTC", 1.1),
        ],
    )
    spec.add_mounting_holes()

    # 7-series triple-junction GaAs solar cell interconnect headers + 7x parallel SS34 bypass diodes
    nodes = ["GND", "CELL_N1", "CELL_N2", "CELL_N3", "CELL_N4", "CELL_N5", "CELL_N6", "PV_STR"]
    for i in range(7):
        n_neg, n_pos = nodes[i], nodes[i + 1]
        spec.add(Component(
            ref=ar.next("J"), value=f"GAAS_CELL_{i + 1}",
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            group="CELL_STRING", pins={"1": n_pos, "2": n_neg}, pin_names={"1": "P+", "2": "P-"},
            description=f"Triple-junction GaAs cell #{i + 1} (Vmp=2.41V, Voc=2.70V)",
            mpn="TJ_3G30C_PAD", temp_grade="-100C to +110C",
        ))
        spec.add(Component(
            ref=ar.next("D"), value="SS34", footprint="Diode_SMD:D_SMA",
            group="BYPASS_PROTECTION", pins={"1": n_pos, "2": n_neg}, pin_names={"1": "K", "2": "A"},
            description=f"Cell #{i + 1} shading bypass Schottky diode", mpn="SS34", temp_grade="-55C to +125C",
        ))

    # Dual series redundant reverse-blocking Schottky diodes + SMBJ24A TVS
    spec.add(Component(
        ref=ar.next("D"), value="SS34", footprint="Diode_SMD:D_SMA",
        group="BYPASS_PROTECTION", pins={"1": "PV_OUT", "2": "PV_STR"}, pin_names={"1": "K", "2": "A"},
        description="Primary reverse-blocking Schottky", mpn="SS34", temp_grade="-55C to +125C",
    ))
    spec.add(Component(
        ref=ar.next("D"), value="SS34", footprint="Diode_SMD:D_SMA",
        group="BYPASS_PROTECTION", pins={"1": "PV_OUT", "2": "PV_STR"}, pin_names={"1": "K", "2": "A"},
        description="Redundant reverse-blocking Schottky", mpn="SS34", temp_grade="-55C to +125C",
    ))
    spec.add(Component(
        ref=ar.next("D"), value="SMBJ24A", footprint="Diode_SMD:D_SMB",
        group="BYPASS_PROTECTION", pins={"1": "PV_OUT", "2": "GND"}, pin_names={"1": "K", "2": "A"},
        description="Solar output ESD/surge TVS (24V standoff > Voc=18.9V)", mpn="SMBJ24A", temp_grade="-55C to +150C",
    ))

    # Coarse sun photodiode (BPW34S on official OptoDevice:Osram_BPW34S-SMD footprint!), THERM_SOL_X NTC thermistor, embedded MTQ coil header, redundant 6-pin harness
    spec.add(Component(
        ref=ar.next("D"), value="BPW34S", footprint="OptoDevice:Osram_BPW34S-SMD",
        group="SENSORS_HARNESS", pins={"1": "SUN_CATH", "2": "GND"}, pin_names={"1": "K", "2": "A"},
        description="Coarse sun-sensor silicon photodiode (SMD gull-wing)", mpn="BPW34S", temp_grade="-40C to +100C",
    ))
    spec.add(Component(
        ref=ar.next("R"), value="10k_NTC", footprint="Resistor_SMD:R_0603_1608Metric",
        group="SENSORS_HARNESS", pins={"1": "THERM_SOL_X", "2": "GND"},
        description="Solar panel temperature NTC thermistor (10k @25C)", mpn="NCP18XH103F03RB",
    ))
    spec.add(Component(
        ref=ar.next("J"), value="MTQ_COIL_IF",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
        group="SENSORS_HARNESS", pins={"1": "MTQ_P", "2": "MTQ_N"}, pin_names={"1": "COIL+", "2": "COIL-"}, mpn="61300211121",
        description="Embedded magnetorquer PCB coil header",
    ))
    spec.add(Component(
        ref=ar.next("J"), value="SOL_HARNESS_6P",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical",
        group="SENSORS_HARNESS",
        pins={"1": "PV_OUT", "2": "PV_OUT", "3": "GND", "4": "GND", "5": "THERM_SOL_X", "6": "SUN_CATH"},
        pin_names={"1": "PV+1", "2": "PV+2", "3": "GND1", "4": "GND2", "5": "NTC", "6": "SUN"}, mpn="61300621121",
        description="Redundant 6-pin output harness to EPS DMPPT",
    ))
    spec.add(Component(
        ref=ar.next("J"), value="MTQ_HARNESS_2P",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
        group="SENSORS_HARNESS", pins={"1": "MTQ_P", "2": "MTQ_N"}, pin_names={"1": "MTQ+", "2": "MTQ-"}, mpn="61300211121",
        description="Magnetorquer drive harness from ADCS",
    ))

    for c in spec.components:
        if c.group == "BYPASS_PROTECTION":
            c.pcb_layer = "B.Cu"

    return spec


if __name__ == "__main__":
    stats = build_board(make_solar_panels_spec())
    if int(stats["erc_errors"]) or int(stats["drc_errors"]) or int(stats["unconnected"]) or int(stats["parity_errors"]):
        raise SystemExit(1)
