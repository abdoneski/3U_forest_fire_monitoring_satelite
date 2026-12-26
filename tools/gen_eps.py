#!/usr/bin/env python3
"""Generate hardware/01_eps (3U CubeSat Electrical Power System) KiCad 10 package.

Addresses all 20 findings from Gate 2 Initial Audit (ca314a4b-e3e3-458d-8fcb-4f0bc0442a57):
- Official KiCad 10 `.kicad_sym` pinouts & true electrical pin types for every IC/FET.
- Strictly numeric-suffixed designators (zero '?' unannotated BOM refs).
- Full BOM metadata (`MPN`, `TempGrade`, `SoleSource`).
- 2 oz copper (0.070 mm), Isola 370HR, ENIG, widened power/HV tracks.
- CDS Rev. 14.1 4-switch series mechanical inhibit loop + dual-stage P-MOSFETs (`AO3401A`)
  biased directly from pre-switch `VBAT_BAT` + isolated Schottky active-low sense lines.
- `LT3652EMSE` (`MSOP-12-1EP`) w/ `VIN_REG` MPPT, `VFB` float, `BOOST`, `TIMER`, separate NTCs,
  and hardware cold-charge lockout (`< 0 C`).
- `LM393` cell-imbalance monitor + Schmitt-trigger heater thermostat (`< 2 C ON / > 6 C OFF`)
  driving dual series redundant MOSFETs + `4x 100R 2W 2512` heaters (`35.3% <= 50%` vacuum derating).
- `TPS62130` (`3V3_AO`) + `2x TPS54560BDDA` (`3V3_BUS`, `5V_BUS`) w/ ThermalVias & Type-II COMP.
- True latched eFuses: `5x TPS259620DDA` (`2.7-19V`) + `2x TPS26631PWPR` (`6A`, `MODE=GND` latch-off).
- Current-sense shunts on ALL 7 switched rails (`2x INA3221` + `1x INA226`).
- `STM32G0B1CBT6` exact pinout + `MB85RS2MTAPNF` SPI FRAM + `2x TPS3823-33` WDTs w/ open-drain
  `EPS_RST_OBC_N` + `SN65HVD230` CAN1 (`120R` termination) + `TCA9517D` I2C buffer + TVS protection.
- High-side P-MOS + low-side N-MOS dual-inhibit burn-wire drivers (`BURN_ANT`, `BURN_SOL`).
"""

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


def make_eps_spec() -> BoardSpec:
    ar = AutoRef()
    spec = BoardSpec(
        name="eps",
        title="3U Wildfire CubeSat - Electrical Power System (EPS)",
        rev="2.1",
        out_dir=REPO_ROOT / "hardware" / "01_eps",
        is_pc104=True,
        in1_net="GND",
        in2_net="VBAT_RAW",
        hv_nets={
            "VBAT_CELL_POS", "VBAT_BAT", "VBAT_INH_MID", "VBAT_RAW", "VBAT_SW_PAY",
            "PV_X", "PV_X_PROT", "PV_Y", "PV_Y_PROT", "PV_W", "PV_W_PROT",
            "MPPT_X_SW", "MPPT_Y_SW", "MPPT_W_SW", "MPPT_X_BAT", "MPPT_Y_BAT", "MPPT_W_BAT",
            "HTR_HI", "HTR_SW", "BURN_ANT_HI", "BURN_ANT_LO", "BURN_SOL_HI", "BURN_SOL_LO", "UMB_CHG_POS",
        },
        power_nets={
            "5V_BUS", "5V_SW_PAY", "5V_SW_COMMS", "5V_SW_ADCS",
            "3V3_BUS", "3V3_AO", "3V3_REF", "3V3_SW_OBC", "3V3_SW_ADCS", "3V3_SW_COMMS",
        },
        pcb_zones={
            "DMPPT_SOLAR": (2.5, 22.0, 44.5, 48.0),
            "BATTERY_SAFETY": (45.5, 22.0, 87.5, 48.0),
            "BUCK_CONVERTERS": (2.5, 48.5, 44.5, 65.5),
            "LCL_EFUSES": (45.5, 48.5, 87.5, 69.0),
            "SUPERVISOR_BUS": (2.5, 66.0, 56.5, 91.0),
            "BURN_WIRES": (57.5, 69.5, 87.5, 83.5),
            "TEST_POINTS": (57.5, 84.0, 87.5, 91.0),
        },
        silk_notes=[
            (45.085, 2.5, "EPS v2.1 | 3U WILDFIRE CUBESAT | 2OZ ENIG", 0.90),
            (45.085, 93.5, "DMPPT x3 | 2S2P 49Wh | LATCH-LCL x7 | CAN1-TERM", 0.85),
        ],
    )

    used_stack_nets = {
        "VBAT_RAW", "VBAT_SW_PAY", "5V_SW_PAY", "5V_SW_COMMS", "5V_SW_ADCS",
        "3V3_AO", "3V3_SW_OBC", "3V3_SW_ADCS", "3V3_SW_COMMS",
        "CAN1_H", "CAN1_L", "I2C_EPS_SDA", "I2C_EPS_SCL",
        "OBC_WDT_KICK", "EPS_RST_OBC_N", "RBF_SENSE_N",
        "DEPLOY_SW1_N", "DEPLOY_SW2_N", "DEPLOY_SW3_N",
        "BURN_ANT_EN", "BURN_SOL_EN", "PAY_EN_CMD",
        "SWD_EPS_SWDIO", "SWD_EPS_SWCLK",
        "UMB_CHG_POS", "UMB_CHG_NEG", "UMB_UART_TX", "UMB_UART_RX",
        "EPS_ALERT_N", "BAT_HEATER_EN", "THERM_SOL_X", "THERM_PAY_BAY", "GND",
    }
    spec.add_pc104_headers(used_nets=used_stack_nets)
    spec.add_mounting_holes()

    # Qualified AEC-Q200 / industrial ordering codes for passives (no generic Value-as-MPN rows)
    _passive_mpn = {
        "100R": "RC0603FR-07100RL", "499R_1pct": "RC0603FR-07499RL", "590R_1pct": "RC0603FR-07590RL",
        "681R_1pct": "RC0603FR-07681RL", "887R_1pct": "RC0603FR-07887RL", "1.10k_1pct": "RC0603FR-071K1L",
        "3.3k_1pct": "RC0603FR-073K3L", "10k_1pct": "RC0603FR-0710KL", "15k_1pct": "RC0603FR-0715KL",
        "26.7k_1pct": "RC0603FR-0726K7L", "27.4k_1pct": "RC0603FR-0727K4L", "31.6k_1pct": "RC0603FR-0731K6L",
        "38.3k_1pct": "RC0603FR-0738K3L", "42.2k_1pct": "RC0603FR-0742K2L", "47k": "RC0603FR-0747KL",
        "49.9k_1pct": "RC0603FR-0749K9L", "52.3k_1pct": "RC0603FR-0752K3L", "64.9k_1pct": "RC0603FR-0764K9L",
        "86.6k_1pct": "RC0603FR-0786K6L", "100k": "RC0603FR-07100KL", "100k_1pct": "RC0603FR-07100KL",
        "113k_1pct": "RC0603FR-07113KL", "162k_1pct": "RC0603FR-07162KL", "165k_1pct": "RC0603FR-07165KL",
        "255k_1pct": "RC0603FR-07255KL", "316k_1pct": "RC0603FR-07316KL", "330k_1pct": "RC0603FR-07330KL",
        "332k_1pct": "RC0603FR-07332KL", "402k_1pct": "RC0603FR-07402KL", "432k_1pct": "RC0603FR-07432KL",
        "5.11k_1pct": "RC0603FR-075K11L", "10k_NTC": "NCP18XH103F03RB",
        "0.01R_1206": "WSL1206R0100FEA", "0.02R_1206": "WSL1206R0200FEA", "0.05R_1206": "WSL1206R0500FEA",
        "120R_1pct": "RC0603FR-07120RL", "1M_0805": "CRCW08051M00FKEA", "100R_2W_2512": "CRCW2512100RJNEG",
        "47pF_50V_C0G": "GCM1885C1H470JA16D", "4.7nF_25V_X7R": "GCM188R71E472KA37D",
        "10nF_25V_X7R": "GCM188R71E103KA37D", "10nF_100V_X7R": "GCM21BR72A103KA37L",
        "100nF_25V_X7R": "GCM188R71E104KA57D", "1uF_25V_X7R": "GCM21BR71E105KA56L",
        "4.7uF_16V_X7R": "GCM21BR71C475KA73L", "10uF_16V_X7R": "GCM21BR71C106KE15L",
        "10uF_25V_X7R": "GCM31CR71E106KA56L", "10uF_50V_X7R": "GCM32ER71H106KA12L",
        "22uF_25V_X7R": "GRM31CR71E226KE15L",
    }

    # Helpers for passives
    def add_r(val: str, n1: str, n2: str, grp: str, fp: str = "Resistor_SMD:R_0603_1608Metric", desc: str = "", mpn: str = "", tg: str = "-55C to +125C") -> str:
        ref = ar.next("R")
        spec.add(Component(ref=ref, value=val, footprint=fp, group=grp, pins={"1": n1, "2": n2}, description=desc, mpn=mpn or _passive_mpn.get(val, val), temp_grade=tg))
        return ref

    def add_c(val: str, n1: str, n2: str, grp: str, fp: str = "Capacitor_SMD:C_0603_1608Metric", desc: str = "", mpn: str = "", tg: str = "-55C to +125C") -> str:
        ref = ar.next("C")
        spec.add(Component(ref=ref, value=val, footprint=fp, group=grp, pins={"1": n1, "2": n2}, description=desc, mpn=mpn or _passive_mpn.get(val, val), temp_grade=tg))
        return ref

    def add_d(val: str, k_net: str, a_net: str, grp: str, fp: str = "Diode_SMD:D_SOD-323", desc: str = "", mpn: str = "") -> str:
        ref = ar.next("D")
        spec.add(Component(ref=ref, value=val, footprint=fp, group=grp, pins={"1": k_net, "2": a_net}, pin_names={"1": "K", "2": "A"}, description=desc, mpn=mpn or val, temp_grade="-55C to +125C"))
        return ref

    def add_q(lib_sym: str, val: str, g: str, s: str, d: str, grp: str, desc: str = "", mpn: str = "") -> str:
        ref = ar.next("Q")
        spec.add(Component(ref=ref, value=val, lib_symbol=lib_sym, group=grp, pins={"1": g, "2": s, "3": d}, description=desc, mpn=mpn or val, temp_grade="-55C to +150C"))
        return ref

    # 1. THREE STANDALONE DMPPT SOLAR INPUT CHANNELS (LT3652EMSE, MSOP-12-1EP)
    for tag, pv_net in [("X", "PV_X"), ("Y", "PV_Y"), ("W", "PV_W")]:
        in_net = f"{pv_net}_PROT"
        vinreg_net = f"MPPT_{tag}_VREG"
        vfb_net = f"MPPT_{tag}_VFB"
        shdn_net = f"MPPT_{tag}_SHDN"
        chrg_net = f"MPPT_{tag}_CHG"
        flt_net = f"MPPT_{tag}_FLT"
        ntc_net = f"MPPT_{tag}_NTC"
        cs_net = f"MPPT_{tag}_CS"
        bst_net = f"MPPT_{tag}_BST"
        sw_net = f"MPPT_{tag}_SW"
        tmr_net = f"MPPT_{tag}_TMR"
        bat_net = f"MPPT_{tag}_BAT"

        spec.add(Component(
            ref=ar.next("J"), value=f"SOL_{tag}_IN",
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            group="DMPPT_SOLAR", pins={"1": pv_net, "2": "GND"}, pin_names={"1": "PV+", "2": "GND"},
            description=f"7S GaAs solar input ch.{tag} (Vmp=16.87V, Voc=18.9V)", mpn="61300211121",
        ))
        add_d("SMBJ24A", pv_net, "GND", "DMPPT_SOLAR", "Diode_SMD:D_SMB", f"TVS clamp ch.{tag} (24V standoff)", "SMBJ24A")
        add_d("SS34", in_net, pv_net, "DMPPT_SOLAR", "Diode_SMD:D_SMA", f"Reverse-blocking Schottky ch.{tag}", "SS34")
        add_c("10uF_50V_X7R", in_net, "GND", "DMPPT_SOLAR", "Capacitor_SMD:C_1206_3216Metric", "MPPT input cap (>2.5x derated)")

        # VIN_REG MPPT divider (~16.43V post-diode for 2.7V ref -> 330k/64.9k)
        add_r("330k_1pct", in_net, vinreg_net, "DMPPT_SOLAR", desc=f"MPPT VIN_REG top ch.{tag}")
        add_r("64.9k_1pct", vinreg_net, "GND", "DMPPT_SOLAR", desc=f"MPPT VIN_REG bot ch.{tag}")

        # ~SHDN pull-up to IN + open-drain cold-charge lockout transistor (Q_CHG_INH)
        add_r("100k", in_net, shdn_net, "DMPPT_SOLAR", desc=f"LT3652 SHDN_N pull-up ch.{tag}")
        add_q("Transistor_FET:AO3400A", "AO3400A", "CHG_LOCKOUT", "GND", shdn_net, "DMPPT_SOLAR",
              f"Hardware <0C charge lockout clamp ch.{tag}", "AO3400A")

        # VFB 2S Li-Ion 8.40V float divider (3.3V ref, ~100k Req: 255k/165k -> 8.40V)
        add_r("255k_1pct", bat_net, vfb_net, "DMPPT_SOLAR", desc=f"VFB float top 8.40V ch.{tag}")
        add_r("165k_1pct", vfb_net, "GND", "DMPPT_SOLAR", desc=f"VFB float bot ch.{tag}")

        # Dedicated TIMER cap per LT3652 channel (1uF => t_EOC = 4.4 h, t_PRE = 33 min for 6.8Ah pack)
        add_c("1uF_25V_X7R", tmr_net, "GND", "DMPPT_SOLAR", "Capacitor_SMD:C_0805_2012Metric", desc=f"LT3652 TIMER cap ch.{tag} (4.4h EOC)")

        # Independent NTC thermistor sense per LT3652 channel (never short 50uA NTC pins!)
        add_r("10k_NTC", ntc_net, "GND", "DMPPT_SOLAR", desc=f"Dedicated 10k NTC ch.{tag} (pack thermal)")
        add_r("10k_1pct", "3V3_AO", chrg_net, "DMPPT_SOLAR", desc=f"CHRG_N pull-up ch.{tag}")
        add_r("10k_1pct", "3V3_AO", flt_net, "DMPPT_SOLAR", desc=f"FAULT_N pull-up ch.{tag}")

        spec.add(Component(
            ref=ar.next("U"), value="LT3652EMSE", lib_symbol="Battery_Management:LT3652EMSE",
            group="DMPPT_SOLAR",
            pins={
                "1": in_net, "2": vinreg_net, "3": shdn_net, "4": chrg_net,
                "5": flt_net, "6": tmr_net, "7": vfb_net, "8": ntc_net,
                "9": bat_net, "10": cs_net, "11": bst_net, "12": sw_net, "13": "GND",
            },
            mpn="LT3652EMSE#PBF", temp_grade="-40C to +125C", sole_source="Yes (ADI)",
            description=f"Standalone DMPPT 2A buck charger ch.{tag} (MSOP-12-1EP)",
        ))
        add_d("BAT54W", bst_net, bat_net, "DMPPT_SOLAR", "Diode_SMD:D_SOD-323", f"BOOST diode ch.{tag}", "BAT54W")
        add_c("100nF_25V_X7R", bst_net, sw_net, "DMPPT_SOLAR", desc=f"BOOST flying cap ch.{tag}")
        spec.add(Component(
            ref=ar.next("L"), value="22uH_3.5A", footprint="Inductor_SMD:L_6.3x6.3_H3",
            group="DMPPT_SOLAR", pins={"1": sw_net, "2": cs_net}, description=f"Shielded MPPT inductor ch.{tag}",
            mpn="SRP6540-220M",
        ))
        add_d("SS34", sw_net, "GND", "DMPPT_SOLAR", "Diode_SMD:D_SMA", f"MPPT catch Schottky ch.{tag}", "SS34")
        add_r("0.05R_1206", cs_net, bat_net, "DMPPT_SOLAR", "Resistor_SMD:R_1206_3216Metric", "Current sense shunt (2.0A max)")
        add_r("0.01R_1206", bat_net, "VBAT_BAT", "DMPPT_SOLAR", "Resistor_SMD:R_1206_3216Metric", f"Kelvin current-sharing ballast ch.{tag}")
        add_c("22uF_25V_X7R", bat_net, "GND", "DMPPT_SOLAR", "Capacitor_SMD:C_1206_3216Metric", "MPPT output filter cap")

    # 2. BATTERY PACK (2S2P 18650), SERIES CDS REV 14.1 INHIBITS, LM393 MON/THERMOSTAT, HEATERS
    spec.add(Component(
        ref=ar.next("J"), value="2S2P_18650_BAT",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        group="BATTERY_SAFETY",
        pins={"1": "VBAT_CELL_POS", "2": "VBAT_MID", "3": "GND", "4": "NTC_BAT"},
        pin_names={"1": "B+", "2": "BMID", "3": "B-", "4": "NTC"},
        description="2S2P 18650 Li-Ion pack (7.2V nom, 6.8Ah, 48.96Wh)", mpn="61300411121",
    ))
    spec.add(Component(
        ref=ar.next("F"), value="7A_32V_1206", footprint="Fuse:Fuse_1206_3216Metric",
        group="BATTERY_SAFETY", pins={"1": "VBAT_CELL_POS", "2": "VBAT_BAT"},
        description="Primary battery pack overcurrent fuse (7A fast-acting)", mpn="0466007.NR",
    ))
    add_d("SMBJ12A", "VBAT_BAT", "GND", "BATTERY_SAFETY", "Diode_SMD:D_SMB", "Battery rail TVS clamp", "SMBJ12A")
    # Pre-inhibit micropower 3.3V reference (MCP1703A-3302, 2uA Iq, active stowed & flight)
    # Ensures ratiometric NTC cold-charge lockout & heater thermostat with zero VBAT drift!
    spec.add(Component(
        ref=ar.next("U"), value="MCP1703A-3302MB", lib_symbol="Regulator_Linear:MCP1703Ax-330xxMB",
        footprint="Package_TO_SOT_SMD:SOT-89-3", group="BATTERY_SAFETY",
        pins={"1": "GND", "2": "VBAT_BAT", "3": "3V3_REF"},
        mpn="MCP1703AT-3302E/MB", temp_grade="-40C to +125C",
        description="Pre-inhibit 3.3V 2uA ref LDO for ratiometric NTC comparators",
    ))
    add_c("1uF_25V_X7R", "VBAT_BAT", "GND", "BATTERY_SAFETY", "Capacitor_SMD:C_0805_2012Metric", "3V3_REF LDO input cap")
    add_c("1uF_25V_X7R", "3V3_REF", "GND", "BATTERY_SAFETY", "Capacitor_SMD:C_0805_2012Metric", "3V3_REF LDO output cap")
    # Ratiometric NTC divider (27.4k top / 10k B=3950 NTC): 0C=1.818V, +2C=1.732V, +6C=1.562V
    add_r("27.4k_1pct", "3V3_REF", "NTC_BAT", "BATTERY_SAFETY", desc="Ratiometric battery NTC divider top (3V3_REF)")
    add_c("100nF_25V_X7R", "NTC_BAT", "GND", "BATTERY_SAFETY", desc="NTC filter cap")
    add_r("10k_1pct", "NTC_BAT", "NTC_BAT_ADC", "BATTERY_SAFETY", desc="Series back-power isolation to EPS MCU ADC")

    # CDS Rev. 14.1 series mechanical inhibit loop: J5(RBF) -> J6(SW1) -> J6(SW2) -> J6(SW3) -> GND
    spec.add(Component(
        ref=ar.next("J"), value="RBF_INHIBIT",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
        group="BATTERY_SAFETY", pins={"1": "INH_TOP", "2": "INH_N1"},
        pin_names={"1": "RBF_IN", "2": "RBF_OUT"}, description="CDS Rev 14.1 Remove-Before-Flight mechanical switch",
    ))
    spec.add(Component(
        ref=ar.next("J"), value="DEPLOY_SW_3X",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical",
        group="BATTERY_SAFETY",
        pins={"1": "INH_N1", "2": "INH_N2", "3": "INH_N2", "4": "INH_N3", "5": "INH_N3", "6": "GND"},
        pin_names={"1": "SW1_A", "2": "SW1_B", "3": "SW2_A", "4": "SW2_B", "5": "SW3_A", "6": "SW3_B"},
        description="CDS Rev 14.1 triple series mechanical rail deployment switches",
    ))
    # TVS ESD protection on external RBF/deploy switch inputs (>=12V standoff prevents 8.4V leakage!)
    for net in ("INH_TOP", "INH_N1", "INH_N2", "INH_N3"):
        add_d("SMAJ12A", net, "GND", "BATTERY_SAFETY", "Diode_SMD:D_SMA", f"12V TVS on {net}", "SMAJ12A")

    # Dual independent high-side P-MOSFET inhibit stages (AO3401A x2 parallel per stage = 8A)
    # Biased DIRECTLY from pre-switch VBAT_BAT (zero bootstrap catch-22; source->drain blocks reverse body diode!)
    add_q("Transistor_FET:AO3401A", "AO3401A", "INH_GATE1", "VBAT_BAT", "VBAT_INH_MID", "BATTERY_SAFETY", "CDS Inhibit 1A high-side P-MOS", "AO3401A")
    add_q("Transistor_FET:AO3401A", "AO3401A", "INH_GATE1", "VBAT_BAT", "VBAT_INH_MID", "BATTERY_SAFETY", "CDS Inhibit 1B parallel P-MOS", "AO3401A")
    add_r("100k", "VBAT_BAT", "INH_GATE1", "BATTERY_SAFETY", desc="Inhibit 1 safe OFF gate pull-up")
    add_r("47k", "INH_GATE1", "INH_TOP", "BATTERY_SAFETY", desc="Inhibit 1 series loop pull-down")

    add_q("Transistor_FET:AO3401A", "AO3401A", "INH_GATE2", "VBAT_INH_MID", "VBAT_RAW", "BATTERY_SAFETY", "CDS Inhibit 2A high-side P-MOS", "AO3401A")
    add_q("Transistor_FET:AO3401A", "AO3401A", "INH_GATE2", "VBAT_INH_MID", "VBAT_RAW", "BATTERY_SAFETY", "CDS Inhibit 2B parallel P-MOS", "AO3401A")
    add_r("100k", "VBAT_INH_MID", "INH_GATE2", "BATTERY_SAFETY", desc="Inhibit 2 safe OFF gate pull-up")
    add_d("BAT54W", "INH_TOP", "INH_G2_D", "BATTERY_SAFETY", "Diode_SMD:D_SOD-323", "Isolate Inhibit 2 gate", "BAT54W")
    add_r("47k", "INH_GATE2", "INH_G2_D", "BATTERY_SAFETY", desc="Inhibit 2 series loop pull-down")

    # Isolated active-low sense outputs to MCU/stack (LOW = flight-ready/closed, HIGH = inhibited/open)
    for sense_net, sw_node in [
        ("RBF_SENSE_N", "INH_N1"),
        ("DEPLOY_SW1_N", "INH_N2"),
        ("DEPLOY_SW2_N", "INH_N3"),
        ("DEPLOY_SW3_N", "INH_TOP"),
    ]:
        add_r("47k", "3V3_AO", sense_net, "BATTERY_SAFETY", desc=f"Pull-up on {sense_net}")
        add_d("BAT54W", sw_node, sense_net, "BATTERY_SAFETY", "Diode_SMD:D_SOD-323", f"Blocking diode isolating {sense_net} from VBAT", "BAT54W")
        add_c("100nF_25V_X7R", sense_net, "GND", "BATTERY_SAFETY", desc=f"Debounce cap {sense_net}")

    # LM393 #1 (U5): Cell-imbalance monitor + <0C hardware charge lockout (ratiometric off 3V3_REF!)
    # CHG_TREF = 3.3 * 49.9 / (42.2 + 49.9) = 1.788V (~ +0.6C threshold; NTC_BAT rises > CHG_TREF when cold!)
    add_r("100k_1pct", "VBAT_BAT", "CELL_REF_HALF", "BATTERY_SAFETY", desc="2S midpoint ref top")
    add_r("100k_1pct", "CELL_REF_HALF", "GND", "BATTERY_SAFETY", desc="2S midpoint ref bot")
    add_r("42.2k_1pct", "3V3_REF", "CHG_TREF", "BATTERY_SAFETY", desc="<0C charge lockout ratiometric ref top")
    add_r("49.9k_1pct", "CHG_TREF", "GND", "BATTERY_SAFETY", desc="<0C charge lockout ratiometric ref bot")
    u_bal = ar.next("U")
    spec.add(Component(
        ref=u_bal, value="LM393", lib_symbol="Comparator:LM393",
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", group="BATTERY_SAFETY",
        pins={
            # U4B/U5B: IN+ (pin 5) = NTC_BAT, IN- (pin 6) = CHG_TREF -> cold (<0C) drives OUT2 HIGH -> disables LT3652!
            "1": "CELL_BAL_WARN_N", "2": "VBAT_MID", "3": "CELL_REF_HALF", "4": "GND",
            "5": "NTC_BAT", "6": "CHG_TREF", "7": "CHG_LOCKOUT", "8": "VBAT_BAT",
        },
        mpn="LM393DR", temp_grade="-40C to +125C",
        description="2S cell-imbalance monitor + hardware <0C charge lockout",
    ))
    add_c("100nF_25V_X7R", "VBAT_BAT", "GND", "BATTERY_SAFETY", desc="U4 local bypass")
    add_r("10k_1pct", "3V3_AO", "CELL_BAL_WARN_N", "BATTERY_SAFETY", desc="Cell imbalance warning pull-up")
    add_r("10k_1pct", "VBAT_BAT", "CHG_LOCKOUT", "BATTERY_SAFETY", desc="Charge lockout pull-up (active-high disables LT3652)")

    # Umbilical charge protection & single-point chassis star bond
    add_d("SS34", "VBAT_BAT", "UMB_CHG_POS", "BATTERY_SAFETY", "Diode_SMD:D_SMB", "Umbilical reverse-blocking Schottky", "SS34")
    add_d("SMBJ12A", "UMB_CHG_POS", "GND", "BATTERY_SAFETY", "Diode_SMD:D_SMB", "Umbilical TVS clamp", "SMBJ12A")
    add_r("0.02R_1206", "UMB_CHG_NEG", "GND", "BATTERY_SAFETY", "Resistor_SMD:R_1206_3216Metric", "Umbilical return shunt")
    add_r("1M_0805", "GND", "CHASSIS_GND", "BATTERY_SAFETY", "Resistor_SMD:R_0805_2012Metric", "LEO plasma ESD bleed 1M ohm")
    add_c("10nF_100V_X7R", "GND", "CHASSIS_GND", "BATTERY_SAFETY", "Capacitor_SMD:C_0805_2012Metric", "RF chassis shunt cap")

    # Battery heaters: 4x 100 ohm 2W (2512) parallel = 0.706W max each @ 8.4V = 35.3% (<= 50% vacuum limit!)
    # Dual series redundant MOSFETs: high-side P-MOS (thermostat >+6C cutoff) + low-side N-MOS (thermostat OR MCU)
    for _ in range(4):
        add_r("100R_2W_2512", "HTR_HI", "HTR_SW", "BATTERY_SAFETY", "Resistor_SMD:R_2512_6332Metric",
              "Battery heater element (0.71W max @8.4V = 35% derated)", "CRCW2512100RJNEG")
    add_q("Transistor_FET:AO3401A", "AO3401A", "HTR_HS_G", "VBAT_RAW", "HTR_HI", "BATTERY_SAFETY", "Heater high-side cutoff P-MOS", "AO3401A")
    add_r("100k", "VBAT_RAW", "HTR_HS_G", "BATTERY_SAFETY", desc="Heater high-side safe OFF pull-up")
    add_q("Transistor_FET:AO3400A", "AO3400A", "HTR_LS_G", "GND", "HTR_SW", "BATTERY_SAFETY", "Heater low-side control N-MOS", "AO3400A")
    add_r("100k", "HTR_LS_G", "GND", "BATTERY_SAFETY", desc="Heater low-side safe OFF pull-down")
    add_d("BAT54W", "HTR_LS_G", "BAT_HEATER_EN", "BATTERY_SAFETY", "Diode_SMD:D_SOD-323", "MCU heater OR diode", "BAT54W")
    add_d("BAT54W", "HTR_LS_G", "HTR_THERM_DRV", "BATTERY_SAFETY", "Diode_SMD:D_SOD-323", "Thermostat heater OR diode", "BAT54W")

    # 3. SYNCHRONOUS BUCK CONVERTERS (TPS62130 + 2x TPS54560BDDA w/ ThermalVias)
    # U5: 3V3_AO 3A (TPS62130, VQFN-16-1EP_ThermalVias)
    add_c("10uF_25V_X7R", "VBAT_RAW", "GND", "BUCK_CONVERTERS", "Capacitor_SMD:C_1206_3216Metric", "TPS62130 input cap")
    add_c("10nF_25V_X7R", "BUCK5_SS", "GND", "BUCK_CONVERTERS", desc="TPS62130 soft-start cap")
    add_r("316k_1pct", "3V3_AO", "BUCK5_FB", "BUCK_CONVERTERS", desc="3V3_AO FB top (3.33V)")
    add_r("100k_1pct", "BUCK5_FB", "GND", "BUCK_CONVERTERS", desc="3V3_AO FB bot")
    add_r("100k", "3V3_AO", "BUCK5_PG", "BUCK_CONVERTERS", desc="3V3_AO PG pull-up")
    spec.add(Component(
        ref=ar.next("U"), value="TPS62130", lib_symbol="Regulator_Switching:TPS62130",
        group="BUCK_CONVERTERS",
        pins={
            "1": "BUCK5_SW", "2": "BUCK5_SW", "3": "BUCK5_SW", "4": "BUCK5_PG",
            "5": "BUCK5_FB", "6": "GND", "7": "GND", "8": "GND",
            "9": "BUCK5_SS", "10": "VBAT_RAW", "11": "VBAT_RAW", "12": "VBAT_RAW",
            "13": "VBAT_RAW", "14": "3V3_AO", "15": "GND", "16": "GND", "17": "GND",
        },
        mpn="TPS62130RGTR", temp_grade="-40C to +125C",
        description="Always-on 3.3V 3A synchronous buck (VQFN-16-1EP)",
    ))
    spec.add(Component(
        ref=ar.next("L"), value="2.2uH_4A", footprint="Inductor_SMD:L_6.3x6.3_H3",
        group="BUCK_CONVERTERS", pins={"1": "BUCK5_SW", "2": "3V3_AO"}, mpn="SRP6540-2R2M",
    ))
    add_c("22uF_25V_X7R", "3V3_AO", "GND", "BUCK_CONVERTERS", "Capacitor_SMD:C_1206_3216Metric")
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "BUCK_CONVERTERS")

    # U6 (3V3_BUS 5A) & U7 (5V_BUS 5A): both TPS54560BDDA (PowerPAD-8 ThermalVias!)
    for bus_net, r_fb_top, l_val, tag in [
        ("3V3_BUS", "31.6k_1pct", "6.8uH_6A", "B3"),
        ("5V_BUS", "52.3k_1pct", "10uH_6A", "B5"),
    ]:
        add_c("10uF_25V_X7R", "VBAT_RAW", "GND", "BUCK_CONVERTERS", "Capacitor_SMD:C_1206_3216Metric", f"{bus_net} VIN cap 1")
        add_c("10uF_25V_X7R", "VBAT_RAW", "GND", "BUCK_CONVERTERS", "Capacitor_SMD:C_1206_3216Metric", f"{bus_net} VIN cap 2")
        add_c("100nF_25V_X7R", f"{tag}_BOOT", f"{tag}_SW", "BUCK_CONVERTERS", desc=f"{bus_net} BOOT cap")
        add_r("332k_1pct", "VBAT_RAW", f"{tag}_EN", "BUCK_CONVERTERS", desc=f"{bus_net} UVLO 5.80V top")
        add_r("86.6k_1pct", f"{tag}_EN", "GND", "BUCK_CONVERTERS", desc=f"{bus_net} UVLO 5.80V bot")
        add_r("162k_1pct", f"{tag}_RT", "GND", "BUCK_CONVERTERS", desc=f"{bus_net} 600 kHz RT")
        add_r("15k_1pct", f"{tag}_COMP", f"{tag}_COMP_R", "BUCK_CONVERTERS", desc=f"{bus_net} Type-II R_COMP")
        add_c("4.7nF_25V_X7R", f"{tag}_COMP_R", "GND", "BUCK_CONVERTERS", desc=f"{bus_net} Type-II C_COMP")
        add_c("47pF_50V_C0G", f"{tag}_COMP", "GND", "BUCK_CONVERTERS", desc=f"{bus_net} Type-II HF pole")
        add_r(r_fb_top, bus_net, f"{tag}_FB", "BUCK_CONVERTERS", desc=f"{bus_net} FB top")
        add_r("10k_1pct", f"{tag}_FB", "GND", "BUCK_CONVERTERS", desc=f"{bus_net} FB bot")
        spec.add(Component(
            ref=ar.next("U"), value="TPS54560BDDA", lib_symbol="Regulator_Switching:TPS54560BDDA",
            group="BUCK_CONVERTERS",
            pins={
                "1": f"{tag}_BOOT", "2": "VBAT_RAW", "3": f"{tag}_EN", "4": f"{tag}_RT",
                "5": f"{tag}_FB", "6": f"{tag}_COMP", "7": "GND", "8": f"{tag}_SW", "9": "GND",
            },
            mpn="TPS54560BDDAR", temp_grade="-40C to +125C",
            description=f"{bus_net} 5A high-efficiency buck (PowerPAD-8 ThermalVias)",
        ))
        add_d("SS54", f"{tag}_SW", "GND", "BUCK_CONVERTERS", "Diode_SMD:D_SMB", f"{bus_net} catch Schottky", "SS54")
        spec.add(Component(
            ref=ar.next("L"), value=l_val, footprint="Inductor_SMD:L_7.3x7.3_H3.5",
            group="BUCK_CONVERTERS", pins={"1": f"{tag}_SW", "2": bus_net}, mpn="SRP7050TA",
        ))
        add_c("22uF_25V_X7R", bus_net, "GND", "BUCK_CONVERTERS", "Capacitor_SMD:C_1206_3216Metric")
        add_c("22uF_25V_X7R", bus_net, "GND", "BUCK_CONVERTERS", "Capacitor_SMD:C_1206_3216Metric")

    # 4. 7x TRUE LATCHED LCLs / eFUSES + CURRENT-SENSE SHUNTS ON EVERY RAIL
    # U8..U12: TPS259620DDA (2.7-19V, latch-off, TI_SO-PowerPAD-8_ThermalVias)
    tps2596_rails = [
        ("3V3_BUS", "3V3_SW_OBC", "EN_LCL_OBC", "FLT_LCL_OBC", "887R_1pct", "1.0A", True),
        ("3V3_BUS", "3V3_SW_ADCS", "EN_LCL_ADCS3", "FLT_LCL_ADCS3", "1.10k_1pct", "0.8A", False),
        ("3V3_BUS", "3V3_SW_COMMS", "EN_LCL_COM3", "FLT_LCL_COM3", "681R_1pct", "1.3A", False),
        ("5V_BUS", "5V_SW_ADCS", "EN_LCL_ADCS5", "FLT_LCL_ADCS5", "590R_1pct", "1.5A", False),
        ("5V_BUS", "5V_SW_COMMS", "EN_LCL_COM5", "FLT_LCL_COM5", "499R_1pct", "1.8A", False),
    ]
    for i, (vin, vout, en_net, flt_net, r_ilim, ilabel, default_on) in enumerate(tps2596_rails, start=1):
        pre_sns = f"PRE_{vout}"
        # OVCSEL: GND = 3.8V clamp (for 3V3_BUS); 402k to GND = 5.7V clamp (for 5V_BUS) per TI TPS25962x!
        ovc_pin = "GND" if vin == "3V3_BUS" else f"LCL{i}_OVC"
        spec.add(Component(
            ref=ar.next("U"), value="TPS259620DDA", lib_symbol="Power_Management:TPS2596xx",
            group="LCL_EFUSES",
            pins={
                "1": "GND", "2": f"LCL{i}_DVDT", "3": en_net, "4": vin,
                "5": pre_sns, "6": flt_net, "7": f"LCL{i}_ILIM", "8": ovc_pin, "9": "GND",
            },
            mpn="TPS259620DDAR", temp_grade="-40C to +125C",
            description=f"Latch-off eFuse/LCL {vout} ({ilabel}, OVC={'3.8V' if vin=='3V3_BUS' else '5.7V'})",
        ))
        if vin == "5V_BUS":
            add_r("402k_1pct", ovc_pin, "GND", "LCL_EFUSES", desc=f"TPS2596 OVCSEL 5.7V clamp {vout}")
        add_r("0.02R_1206", pre_sns, vout, "LCL_EFUSES", "Resistor_SMD:R_1206_3216Metric", f"INA3221 shunt {vout}")
        add_r(r_ilim, f"LCL{i}_ILIM", "GND", "LCL_EFUSES", desc=f"ILIM {ilabel}")
        add_c("10nF_25V_X7R", f"LCL{i}_DVDT", "GND", "LCL_EFUSES", desc="Soft-start dV/dT (<5ms)")
        add_r("10k_1pct", "3V3_AO", flt_net, "LCL_EFUSES", desc=f"Open-drain FLT_N pull-up {vout}")
        if default_on:
            add_r("10k_1pct", "3V3_AO", en_net, "LCL_EFUSES", desc="OBC LCL default-ON pull-up")
        else:
            add_r("100k", en_net, "GND", "LCL_EFUSES", desc=f"Safe OFF pull-down on {en_net}")
        add_c("10uF_16V_X7R", vout, "GND", "LCL_EFUSES", "Capacitor_SMD:C_0805_2012Metric", f"Output cap {vout}")

    # TPS26631PWPR (4.5-60V, 6A, MODE=FLOAT latch-off, I_OL=18/5.11k=3.52A, HTSSOP-20-1EP_ThermalVias)
    for i, (vin, vout, flt_net, r_uvlo_bot) in enumerate([
        ("5V_BUS", "5V_SW_PAY", "FLT_LCL_PAY5", "38.3k_1pct"),     # UVLO = 4.33V
        ("VBAT_RAW", "VBAT_SW_PAY", "FLT_LCL_PAYV", "26.7k_1pct"), # UVLO = 5.69V
    ], start=6):
        pre_sns = f"PRE_{vout}"
        spec.add(Component(
            ref=ar.next("U"), value="TPS26631PWP", lib_symbol="Power_Management:TPS26631PWP",
            group="LCL_EFUSES",
            pins={
                "1": vin, "2": vin, "3": vin, "4": "", "5": "", "6": vin,
                "7": f"LCL{i}_UVLO", "8": "GND", "9": "GND", "10": f"LCL{i}_DVDT",
                "11": f"LCL{i}_ILIM", "12": "", "13": "PAY_EN_INT", "14": f"LCL{i}_IMON",
                "15": flt_net, "16": "GND", "17": "", "18": pre_sns, "19": pre_sns,
                "20": pre_sns, "21": "GND",
            },
            mpn="TPS26631PWPR", temp_grade="-40C to +125C",
            description=f"6A Latch-off eFuse/LCL {vout} (3.52A limit, MODE=FLOAT)",
        ))
        add_r("0.02R_1206" if vin == "5V_BUS" else "0.01R_1206", pre_sns, vout, "LCL_EFUSES",
              "Resistor_SMD:R_1206_3216Metric", f"Current-sense shunt {vout}")
        add_r("100k_1pct", vin, f"LCL{i}_UVLO", "LCL_EFUSES", desc="UVLO divider top")
        add_r(r_uvlo_bot, f"LCL{i}_UVLO", "GND", "LCL_EFUSES", desc="UVLO divider bot")
        add_r("5.11k_1pct", f"LCL{i}_ILIM", "GND", "LCL_EFUSES", desc="3.52A current limit (18/R_ILIM)")
        add_r("10k_1pct", f"LCL{i}_IMON", "GND", "LCL_EFUSES", desc="IMON sense resistor")
        add_c("10nF_25V_X7R", f"LCL{i}_DVDT", "GND", "LCL_EFUSES", desc="Soft-start dV/dT")
        add_r("10k_1pct", "3V3_AO", flt_net, "LCL_EFUSES", desc=f"FLT_N pull-up {vout}")
        add_c("10uF_25V_X7R", vout, "GND", "LCL_EFUSES", "Capacitor_SMD:C_1206_3216Metric", f"Output cap {vout}")
    # Zero-contention dual-key payload enable: OBC drives PAY_EN_CMD -> 10k -> PAY_EN_INT;
    # EPS drives PAY_EN_VETO (default-HIGH fail-safe veto clamp via AO3400A pulls PAY_EN_INT LOW).
    add_r("10k_1pct", "PAY_EN_CMD", "PAY_EN_INT", "LCL_EFUSES", desc="Isolate OBC PAY_EN_CMD from EPS veto clamp")
    add_r("100k", "PAY_EN_INT", "GND", "LCL_EFUSES", desc="Safe OFF pull-down on PAY_EN_INT")
    add_q("Transistor_FET:AO3400A", "AO3400A", "PAY_EN_VETO", "GND", "PAY_EN_INT", "LCL_EFUSES",
          "EPS hardware veto clamp on payload enable", "AO3400A")
    add_r("100k", "3V3_AO", "PAY_EN_VETO", "LCL_EFUSES", desc="Fail-safe veto ON pull-up until EPS enables")

    # 5. EPS SUPERVISOR MCU (STM32G0B1CBTx), FRAM, WDTs, OPEN-DRAIN RST, INA3221 x2, INA226, CAN1, TCA9517D
    # U15: STM32G0B1CBTx exact official pinout
    u_mcu = ar.next("U")
    spec.add(Component(
        ref=u_mcu, value="STM32G0B1CBT6", lib_symbol="MCU_ST_STM32G0:STM32G0B1CBTx",
        group="SUPERVISOR_BUS",
        pins={
            "1": "EN_LCL_ADCS3", "2": "EN_LCL_COM3", "3": "EN_LCL_ADCS5",
            "4": "3V3_AO", "5": "3V3_AO", "6": "3V3_AO", "7": "GND",
            "8": "EN_LCL_COM5", "9": "EN_LCL_OBC", "10": "EPS_MCU_RST_N",
            "11": "NTC_BAT_ADC", "12": "VBAT_ADC", "13": "UMB_UART_TX", "14": "UMB_UART_RX",
            "15": "EPS_FRAM_CS", "16": "EPS_SPI1_SCK", "17": "EPS_SPI1_MISO", "18": "EPS_SPI1_MOSI",
            "19": "THERM_SOL_X", "20": "THERM_PAY_BAY", "21": "BAT_HEATER_EN",
            "22": "I2C_LOC_SCL", "23": "I2C_LOC_SDA", "24": "FLT_LCL_OBC",
            "25": "FLT_LCL_ADCS3", "26": "FLT_LCL_COM3", "27": "FLT_LCL_ADCS5",
            "28": "FLT_LCL_COM5", "29": "FLT_LCL_PAY5", "30": "FLT_LCL_PAYV",
            "31": "EPS_ALERT_N", "32": "RBF_SENSE_N", "33": "DEPLOY_SW1_N", "34": "DEPLOY_SW2_N",
            "35": "SWD_EPS_SWDIO", "36": "SWD_EPS_SWCLK", "37": "DEPLOY_SW3_N",
            "38": "EPS_CAN_RX", "39": "EPS_CAN_TX", "40": "OBC_RST_DRV", "41": "I2C_BUF_EN",
            "42": "PAY_EN_VETO", "43": "BURN_ANT_ARM", "44": "BURN_SOL_ARM",
            "45": "I2C_MON_SCL", "46": "I2C_MON_SDA", "47": "EPS_WDT_KICK", "48": "OBC_WDT_KICK",
        },
        mpn="STM32G0B1CBT6", temp_grade="-40C to +85C",
        description="EPS Supervisor MCU (ARM Cortex-M0+, FDCAN, 128KB Flash, 144KB RAM)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U15 VDD bypass")
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U15 VREF+/VDDA bypass")
    add_c("4.7uF_16V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", "Capacitor_SMD:C_0805_2012Metric", "U15 bulk cap")
    add_r("100k", "SWD_EPS_SWCLK", "GND", "SUPERVISOR_BUS", desc="SWCLK noise pull-down")
    add_r("10k_1pct", "3V3_AO", "EPS_MCU_RST_N", "SUPERVISOR_BUS", desc="NRST pull-up")
    add_c("100nF_25V_X7R", "EPS_MCU_RST_N", "GND", "SUPERVISOR_BUS", desc="NRST glitch filter")
    # VBAT_RAW ADC voltage divider (100k/47k -> 2.69V @ 8.4V)
    add_r("100k_1pct", "VBAT_RAW", "VBAT_ADC", "SUPERVISOR_BUS", desc="VBAT_RAW ADC top")
    add_r("47k_1pct", "VBAT_ADC", "GND", "SUPERVISOR_BUS", desc="VBAT_RAW ADC bot")

    # Local EPS WDT (U16) & Independent OBC WDT (U17) driving strictly open-drain EPS_RST_OBC_N!
    spec.add(Component(
        ref=ar.next("U"), value="TPS3823-33DBVR", lib_symbol="Power_Supervisor:TPS3823-xxDBV",
        group="SUPERVISOR_BUS",
        pins={"1": "EPS_MCU_RST_N", "2": "GND", "3": "3V3_AO", "4": "EPS_WDT_KICK", "5": "3V3_AO"},
        mpn="TPS3823-33DBVR", temp_grade="-40C to +85C", description="Independent EPS MCU WDT (1.6s)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U16 bypass")

    spec.add(Component(
        ref=ar.next("U"), value="TPS3823-33DBVR", lib_symbol="Power_Supervisor:TPS3823-xxDBV",
        group="SUPERVISOR_BUS",
        pins={"1": "OBC_WDT_RST_N", "2": "GND", "3": "3V3_AO", "4": "OBC_WDT_KICK", "5": "3V3_AO"},
        mpn="TPS3823-33DBVR", temp_grade="-40C to +85C", description="Independent OBC WDT (1.6s)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U17 bypass")
    # Open-drain isolation for EPS_RST_OBC_N (prevents back-powering OBC when 3V3_SW_OBC is OFF!)
    add_q("Transistor_FET:AO3400A", "AO3400A", "OBC_WDT_RST_N", "GND", "OBC_RST_INV", "SUPERVISOR_BUS", "WDT RST inverter", "AO3400A")
    add_r("10k_1pct", "3V3_AO", "OBC_RST_INV", "SUPERVISOR_BUS", desc="WDT RST inverter pull-up")
    add_q("Transistor_FET:AO3400A", "AO3400A", "OBC_RST_INV", "GND", "EPS_RST_OBC_N", "SUPERVISOR_BUS", "Open-drain EPS_RST_OBC_N (WDT)", "AO3400A")
    add_q("Transistor_FET:AO3400A", "AO3400A", "OBC_RST_DRV", "GND", "EPS_RST_OBC_N", "SUPERVISOR_BUS", "Open-drain EPS_RST_OBC_N (MCU)", "AO3400A")
    add_r("100k", "OBC_RST_DRV", "GND", "SUPERVISOR_BUS", desc="MCU OBC_RST_DRV safe pull-down")

    # 2x INA3221 (VQFN-16-1EP) monitoring 6 switched rails + 1x INA226 (TSSOP-10) monitoring VBAT_SW_PAY
    spec.add(Component(
        ref=ar.next("U"), value="INA3221", lib_symbol="Power_Management:INA3221",
        group="SUPERVISOR_BUS",
        pins={
            "1": "3V3_SW_COMMS", "2": "PRE_3V3_SW_COMMS", "3": "GND", "4": "3V3_AO", "5": "GND",
            "6": "I2C_MON_SCL", "7": "I2C_MON_SDA", "8": "EPS_ALERT_N", "9": "EPS_ALERT_N",
            "10": "", "11": "3V3_SW_OBC", "12": "PRE_3V3_SW_OBC", "13": "",
            "14": "3V3_SW_ADCS", "15": "PRE_3V3_SW_ADCS", "16": "3V3_AO", "17": "GND",
        },
        mpn="INA3221AIRGVR", temp_grade="-40C to +125C", description="3-ch 3.3V rail monitor (addr 0x40)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U18 bypass")

    spec.add(Component(
        ref=ar.next("U"), value="INA3221", lib_symbol="Power_Management:INA3221",
        group="SUPERVISOR_BUS",
        pins={
            "1": "5V_SW_PAY", "2": "PRE_5V_SW_PAY", "3": "GND", "4": "3V3_AO", "5": "3V3_AO",
            "6": "I2C_MON_SCL", "7": "I2C_MON_SDA", "8": "EPS_ALERT_N", "9": "EPS_ALERT_N",
            "10": "", "11": "5V_SW_ADCS", "12": "PRE_5V_SW_ADCS", "13": "",
            "14": "5V_SW_COMMS", "15": "PRE_5V_SW_COMMS", "16": "3V3_AO", "17": "GND",
        },
        mpn="INA3221AIRGVR", temp_grade="-40C to +125C", description="3-ch 5V rail monitor (addr 0x41)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U19 bypass")

    # CAN1 transceiver (SN65HVD230) WITH 120R end-of-stack termination + TVS
    spec.add(Component(
        ref=ar.next("U"), value="SN65HVD230", lib_symbol="Interface_CAN_LIN:SN65HVD230",
        group="SUPERVISOR_BUS",
        pins={"1": "EPS_CAN_TX", "2": "GND", "3": "3V3_AO", "4": "EPS_CAN_RX", "5": "", "6": "CAN1_L", "7": "CAN1_H", "8": "CAN_RS"},
        mpn="SN65HVD230DR", temp_grade="-40C to +85C", description="3.3V CAN1 transceiver (end-of-stack)",
    ))
    add_r("10k_1pct", "CAN_RS", "GND", "SUPERVISOR_BUS", desc="CAN1 slope-control resistor")
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U20 bypass")
    add_r("120R_1pct", "CAN1_H", "CAN1_L", "SUPERVISOR_BUS", desc="CAN1 end-of-stack 120 ohm termination")
    spec.add(Component(
        ref=ar.next("D"), value="SM712", lib_symbol="Diode:SM712_SOT23",
        footprint="Package_TO_SOT_SMD:SOT-23", group="SUPERVISOR_BUS",
        pins={"1": "CAN1_H", "2": "CAN1_L", "3": "GND"},
        mpn="SM712-02HTG", temp_grade="-55C to +150C",
        description="Asymmetric -7/+12V bidirectional CAN1 ESD TVS (SOT-23)",
    ))

    # I2C_EPS hot-swap/stuck-bus buffer (TCA9517D: A-side backplane, B-side local w/ pull-ups)
    spec.add(Component(
        ref=ar.next("U"), value="TCA9517D", lib_symbol="Logic_LevelTranslator:TCA9517D",
        group="SUPERVISOR_BUS",
        pins={
            "1": "3V3_AO", "2": "I2C_EPS_SCL", "3": "I2C_EPS_SDA", "4": "GND",
            "5": "I2C_BUF_EN", "6": "I2C_LOC_SDA", "7": "I2C_LOC_SCL", "8": "3V3_AO",
        },
        mpn="TCA9517DR", temp_grade="-40C to +85C", description="I2C bus repeater (A=backplane, B=local)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U21 bypass")
    add_r("10k_1pct", "3V3_AO", "I2C_BUF_EN", "SUPERVISOR_BUS", desc="I2C buffer EN pull-up")
    add_r("3.3k_1pct", "3V3_AO", "I2C_EPS_SDA", "SUPERVISOR_BUS", desc="Backplane I2C_EPS A-side SDA pull-up (3V3_AO)")
    add_r("3.3k_1pct", "3V3_AO", "I2C_EPS_SCL", "SUPERVISOR_BUS", desc="Backplane I2C_EPS A-side SCL pull-up (3V3_AO)")
    add_r("3.3k_1pct", "3V3_AO", "I2C_LOC_SDA", "SUPERVISOR_BUS", desc="Local I2C2 SDA pull-up")
    add_r("3.3k_1pct", "3V3_AO", "I2C_LOC_SCL", "SUPERVISOR_BUS", desc="Local I2C2 SCL pull-up")
    add_r("3.3k_1pct", "3V3_AO", "I2C_MON_SDA", "SUPERVISOR_BUS", desc="Monitor I2C1 SDA pull-up")
    add_r("3.3k_1pct", "3V3_AO", "I2C_MON_SCL", "SUPERVISOR_BUS", desc="Monitor I2C1 SCL pull-up")
    add_r("10k_1pct", "3V3_AO", "EPS_ALERT_N", "SUPERVISOR_BUS", desc="INA3221 alert pull-up")

    # INA226 (TSSOP-10, addr 0x44) monitoring VBAT_SW_PAY
    spec.add(Component(
        ref=ar.next("U"), value="INA226", lib_symbol="Sensor_Energy:INA226",
        group="SUPERVISOR_BUS",
        pins={
            "1": "3V3_AO", "2": "GND", "3": "EPS_ALERT_N", "4": "I2C_MON_SDA", "5": "I2C_MON_SCL",
            "6": "3V3_AO", "7": "GND", "8": "VBAT_SW_PAY", "9": "VBAT_SW_PAY", "10": "PRE_VBAT_SW_PAY",
        },
        mpn="INA226AIDGSR", temp_grade="-40C to +125C", description="VBAT_SW_PAY high-side monitor (addr 0x44)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U22 bypass")

    # EPS local SPI FRAM (MB85RS2MTAPNF, 256KB, JEITA SOIC-8)
    spec.add(Component(
        ref=ar.next("U"), value="MB85RS2MTAPNF", lib_symbol="Memory_NVRAM:MB85RS2MTAPNF",
        footprint="Package_SO:JEITA_SOIC-8_3.9x4.9mm_P1.27mm", group="SUPERVISOR_BUS",
        pins={
            "1": "EPS_FRAM_CS", "2": "EPS_SPI1_MISO", "3": "EPS_FRAM_WP", "4": "GND",
            "5": "EPS_SPI1_MOSI", "6": "EPS_SPI1_SCK", "7": "EPS_FRAM_HOLD", "8": "3V3_AO",
        },
        mpn="MB85RS2MTAPNF-G-JNERE1", temp_grade="-40C to +85C", description="2Mbit radiation-tolerant SPI FRAM",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "SUPERVISOR_BUS", desc="U23 bypass")
    add_r("10k_1pct", "3V3_AO", "EPS_FRAM_CS", "SUPERVISOR_BUS", desc="FRAM CS pull-up")
    add_r("10k_1pct", "3V3_AO", "EPS_FRAM_WP", "SUPERVISOR_BUS", desc="FRAM WP pull-up")
    add_r("10k_1pct", "3V3_AO", "EPS_FRAM_HOLD", "SUPERVISOR_BUS", desc="FRAM HOLD pull-up")

    # LM393 #2: Hardware +1.8C ON / +6.0C OFF Schmitt-trigger thermostat + independent >+6.0C high-side cutoff
    # Powered ratiometrically from 3V3_REF (zero VBAT drift; no feedback coupling into U24B/HTR_CUT_REF!).
    add_r("100k_1pct", "3V3_REF", "HTR_TREF", "SUPERVISOR_BUS", desc="Heater thermostat ratiometric ref top (1.65V)")
    add_r("100k_1pct", "HTR_TREF", "GND", "SUPERVISOR_BUS", desc="Heater thermostat ratiometric ref bot")
    add_r("10k_1pct", "NTC_BAT", "HTR_INP", "SUPERVISOR_BUS", desc="Thermostat IN+ input resistor")
    add_r("432k_1pct", "HTR_THERM_DRV", "HTR_INP", "SUPERVISOR_BUS", desc="Positive Schmitt feedback (+1.8C ON / +6.0C OFF)")
    add_r("113k_1pct", "3V3_REF", "HTR_CUT_REF", "SUPERVISOR_BUS", desc="Independent >+6.0C cutoff ref top (1.55V)")
    add_r("100k_1pct", "HTR_CUT_REF", "GND", "SUPERVISOR_BUS", desc="Independent >+6.0C cutoff ref bot")
    spec.add(Component(
        ref=ar.next("U"), value="LM393", lib_symbol="Comparator:LM393",
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", group="SUPERVISOR_BUS",
        pins={
            # A: IN+ = HTR_INP (NTC + positive feedback), IN- = HTR_TREF -> HIGH when cold!
            # B: IN+ = HTR_CUT_REF, IN- = NTC_BAT -> LOW when <+6C (P-MOS ON), HIGH when >+6C (P-MOS OFF)!
            "1": "HTR_THERM_DRV", "2": "HTR_TREF", "3": "HTR_INP", "4": "GND",
            "5": "HTR_CUT_REF", "6": "NTC_BAT", "7": "HTR_HS_G", "8": "VBAT_RAW",
        },
        mpn="LM393DR", temp_grade="-40C to +125C", description="Hardware heater thermostat & >6C cutoff",
    ))
    add_c("100nF_25V_X7R", "VBAT_RAW", "GND", "SUPERVISOR_BUS", desc="LM393 #2 bypass")
    add_r("10k_1pct", "3V3_REF", "HTR_THERM_DRV", "SUPERVISOR_BUS", desc="Thermostat ratiometric pull-up (3V3_REF)")

    # 6. DUAL-INHIBIT BURN-WIRE DRIVERS (High-Side P-MOS + Low-Side N-MOS)
    for tag, arm_net, en_net in [
        ("ANT", "BURN_ANT_ARM", "BURN_ANT_EN"),
        ("SOL", "BURN_SOL_ARM", "BURN_SOL_EN"),
    ]:
        hi_net = f"BURN_{tag}_HI"
        lo_net = f"BURN_{tag}_LO"
        pg_net = f"BURN_{tag}_PG"
        ng_net = f"BURN_{tag}_NG"
        arm_g = f"BURN_{tag}_ARMG"
        add_q("Transistor_FET:AO3401A", "AO3401A", pg_net, "VBAT_RAW", hi_net, "BURN_WIRES", f"Burn-wire {tag} high-side P-MOS", "AO3401A")
        add_r("100k", "VBAT_RAW", pg_net, "BURN_WIRES", desc=f"{tag} P-MOS safe OFF pull-up")
        add_r("47k", pg_net, f"BURN_{tag}_AD", "BURN_WIRES", desc=f"{tag} P-MOS gate pull-down R")
        add_q("Transistor_FET:AO3400A", "AO3400A", arm_g, "GND", f"BURN_{tag}_AD", "BURN_WIRES", f"{tag} ARM pre-driver N-MOS", "AO3400A")
        add_r("100R", arm_net, arm_g, "BURN_WIRES", desc=f"{tag} ARM gate series R")
        add_r("100k", arm_g, "GND", "BURN_WIRES", desc=f"{tag} ARM safe OFF pull-down")
        spec.add(Component(
            ref=ar.next("J"), value=f"BURN_{tag}",
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            group="BURN_WIRES", pins={"1": hi_net, "2": lo_net}, pin_names={"1": "BW+", "2": "BW-"},
            description=f"Nichrome burn-wire {tag} connector",
        ))
        add_d("SS34", hi_net, lo_net, "BURN_WIRES", "Diode_SMD:D_SMA", f"{tag} flyback diode", "SS34")
        add_q("Transistor_FET:AO3400A", "AO3400A", ng_net, "GND", lo_net, "BURN_WIRES", f"Burn-wire {tag} low-side N-MOS", "AO3400A")
        add_r("100R", en_net, ng_net, "BURN_WIRES", desc=f"{tag} OBC EN gate series R")
        add_r("100k", ng_net, "GND", "BURN_WIRES", desc=f"{tag} OBC EN safe OFF pull-down")

    # 7. FLATSAT BRING-UP TEST POINTS (all power rails + key buses/signals + chassis strap)
    tp_nets = [
        "VBAT_BAT", "VBAT_RAW", "VBAT_SW_PAY", "5V_BUS", "5V_SW_PAY", "5V_SW_COMMS",
        "5V_SW_ADCS", "3V3_AO", "3V3_REF", "3V3_BUS", "3V3_SW_OBC", "3V3_SW_ADCS",
        "3V3_SW_COMMS", "GND", "CAN1_H", "CAN1_L", "OBC_WDT_KICK", "EPS_RST_OBC_N",
        "CHASSIS_GND", "NTC_BAT", "CHG_LOCKOUT", "HTR_THERM_DRV", "CELL_BAL_WARN_N",
    ]
    for net in tp_nets:
        spec.add(Component(
            ref=ar.next("TP"), value=net, footprint="TestPoint:TestPoint_Pad_D1.0mm",
            group="TEST_POINTS", pins={"1": net}, in_bom=False, on_board=True,
            description=f"Flatsat test point: {net}", mpn="TP_1MM",
        ))

    # Assign dual-sided placement: SMD parts of BUCK_CONVERTERS, LCL_EFUSES, BURN_WIRES, TEST_POINTS
    # plus BATTERY_SAFETY 0603/0805 passives on B.Cu for generous F.Cu/B.Cu routing channels.
    for c in spec.components:
        if c.group in ("BUCK_CONVERTERS", "LCL_EFUSES", "BURN_WIRES", "TEST_POINTS") and not c.ref.startswith("J"):
            c.pcb_layer = "B.Cu"
        elif c.group in ("BATTERY_SAFETY", "DMPPT_SOLAR") and c.ref.startswith(("R", "C")) and "2512" not in c.footprint and "1206" not in c.footprint:
            c.pcb_layer = "B.Cu"
    # Give both sides generous balanced zones across the usable PC/104 area
    spec.pcb_zones = {
        "DMPPT_SOLAR": (2.0, 20.8, 45.0, 55.5),
        "BATTERY_SAFETY": (45.5, 20.8, 88.2, 55.5),
        "SUPERVISOR_BUS": (2.0, 56.0, 88.2, 92.8),
        "LCL_EFUSES": (2.0, 20.8, 88.2, 51.0),
        "BUCK_CONVERTERS": (2.0, 51.5, 50.0, 92.8),
        "BURN_WIRES": (50.5, 51.5, 88.2, 76.0),
        "TEST_POINTS": (50.5, 76.5, 88.2, 92.8),
    }
    return spec


if __name__ == "__main__":
    stats = build_board(make_eps_spec())
    if int(stats["erc_errors"]) or int(stats["drc_errors"]) or int(stats["unconnected"]) or int(stats["parity_errors"]):
        raise SystemExit(1)
