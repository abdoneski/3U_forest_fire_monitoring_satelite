#!/usr/bin/env python3
"""Generate hardware/04_comms (3U CubeSat UHF + S-Band COMMS) KiCad 10 package (6-layer PC/104).

7th-order 0.1 dB Chebyshev UHF (437 MHz) LPF component values match
`hardware/04_comms/sim/comms_uhf_lpf.cir` EXACTLY:
  C1=C4=7.5pF, L1=L3=22nH, C2=C3=13pF, L2=24nH (0.082 dB IL, 46.2 dB @ 874 MHz, 74.5 dB @ 1311 MHz).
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


def make_comms_spec() -> BoardSpec:
    ar = AutoRef()
    spec = BoardSpec(
        name="comms",
        title="3U Wildfire CubeSat - UHF/S-Band Communications (COMMS)",
        rev="1.1",
        out_dir=REPO_ROOT / "hardware" / "04_comms",
        is_pc104=True,
        copper_layers=6,
        in1_net="GND",
        in2_net="3V3_SW_COMMS",
        power_nets={"3V3_AO", "3V3_SW_COMMS", "3V3_RF_CORE", "5V_SW_COMMS", "5V_PA_BUS"},
        hv_nets={"VBAT_RAW", "BW_BAK_HI", "BW_BAK_LO"},
        pcb_zones={
            "MCU_CTRL": (2.5, 22.0, 42.0, 56.0),
            "UHF_RF": (42.5, 22.0, 87.5, 58.0),
            "SBAND_RF": (42.5, 58.5, 87.5, 91.5),
            "POWER_PA_SAFE": (2.5, 56.5, 42.0, 91.5),
            "TEST_POINTS": (2.5, 68.0, 42.0, 91.5),
        },
        silk_notes=[
            (45.085, 2.5, "COMMS v1.1 | AX5043 437MHz + 2.4GHz DEV + PA HDR", 0.85),
            (45.085, 93.5, "6L ISOLA 370HR ENIG | RBF TX-INH | 7-ORD LPF", 0.85),
        ],
    )

    used_stack_nets = {
        "VBAT_RAW", "3V3_AO", "3V3_SW_COMMS", "5V_SW_COMMS", "GND",
        "CAN1_H", "CAN1_L", "SPI_COMMS_SCK", "SPI_COMMS_MOSI", "SPI_COMMS_MISO", "SPI_COMMS_CS",
        "UART_COMMS_TX", "UART_COMMS_RX", "RBF_SENSE_N", "BURN_ANT_EN",
        "COMMS_RST_N", "COMMS_IRQ",
    }
    spec.add_pc104_headers(used_nets=used_stack_nets)
    spec.add_mounting_holes()

    def add_r(val: str, n1: str, n2: str, grp: str, fp: str = "Resistor_SMD:R_0603_1608Metric", desc: str = "") -> str:
        ref = ar.next("R")
        spec.add(Component(ref=ref, value=val, footprint=fp, group=grp, pins={"1": n1, "2": n2}, description=desc, mpn=val, temp_grade="-55C to +125C"))
        return ref

    def add_c(val: str, n1: str, n2: str, grp: str, fp: str = "Capacitor_SMD:C_0603_1608Metric", desc: str = "") -> str:
        ref = ar.next("C")
        spec.add(Component(ref=ref, value=val, footprint=fp, group=grp, pins={"1": n1, "2": n2}, description=desc, mpn=val, temp_grade="-55C to +125C"))
        return ref

    def add_d(val: str, k_net: str, a_net: str, grp: str, fp: str = "Diode_SMD:D_SOD-323", desc: str = "") -> str:
        ref = ar.next("D")
        spec.add(Component(ref=ref, value=val, footprint=fp, group=grp, pins={"1": k_net, "2": a_net}, pin_names={"1": "K", "2": "A"}, description=desc, mpn=val, temp_grade="-55C to +125C"))
        return ref

    # 1. COMMS MCU (STM32L431CBTx) + WDT + CAN1 (MID-STACK UN-TERMINATED)
    spec.add(Component(
        ref=ar.next("U"), value="STM32L431CBT6", lib_symbol="MCU_ST_STM32L4:STM32L431CBTx",
        group="MCU_CTRL",
        pins={
            "1": "3V3_RF_CORE", "2": "COMMS_WDT_KICK", "3": "TX_PA_CMD", "4": "SBAND_RST_N",
            "5": "COMMS_HSE_IN", "6": "COMMS_HSE_OUT", "7": "COMMS_NRST", "8": "GND", "9": "3V3_RF_CORE",
            "10": "UHF_IRQ", "11": "SBAND_IRQ", "12": "UART_COMMS_TX_I", "13": "UART_COMMS_RX_I",
            "14": "UHF_CS", "15": "RF_SPI_SCK", "16": "RF_SPI_MISO", "17": "RF_SPI_MOSI",
            "18": "SBAND_CS", "19": "SBAND_SLPTR", "20": "PA_FLT_N", "21": "I2C_MON_SCL", "22": "I2C_MON_SDA",
            "23": "GND", "24": "3V3_RF_CORE", "25": "SPI_COMMS_CS_I", "26": "SPI_COMMS_SCK_I",
            "27": "SPI_COMMS_MISO_I", "28": "SPI_COMMS_MOSI_I", "29": "COMMS_IRQ", "30": "RBF_SENSE_N",
            "31": "BURN_ANT_MON", "32": "COMMS_CAN1_RX", "33": "COMMS_CAN1_TX",
            "34": "COMMS_SWDIO", "35": "GND", "36": "3V3_RF_CORE", "37": "COMMS_SWCLK",
            "38": "BW_BAK_ARM", "39": "AX_PWRAMP_MON", "40": "", "41": "", "42": "", "43": "", "44": "COMMS_BOOT0",
            "45": "", "46": "", "47": "GND", "48": "3V3_RF_CORE",
        },
        mpn="STM32L431CBT6", temp_grade="-40C to +85C", description="COMMS controller MCU (ARM Cortex-M4F)",
    ))
    for _ in range(3):
        add_c("100nF_25V_X7R", "3V3_RF_CORE", "GND", "MCU_CTRL")
    add_c("4.7uF_16V_X7R", "3V3_RF_CORE", "GND", "MCU_CTRL", "Capacitor_SMD:C_0805_2012Metric")
    add_r("100k", "COMMS_BOOT0", "GND", "MCU_CTRL")
    add_r("100k", "COMMS_SWCLK", "GND", "MCU_CTRL")
    add_r("10k_1pct", "3V3_RF_CORE", "COMMS_NRST", "MCU_CTRL")
    spec.add(Component(
        ref=ar.next("J"), value="COMMS_SWD", footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        group="MCU_CTRL", pins={"1": "3V3_RF_CORE", "2": "COMMS_SWDIO", "3": "COMMS_SWCLK", "4": "GND"},
        pin_names={"1": "VDD", "2": "SWDIO", "3": "SWCLK", "4": "GND"}, mpn="61300411121", description="Local COMMS SWD",
    ))
    spec.add(Component(
        ref=ar.next("Y"), value="16MHz_HSE", footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        group="MCU_CTRL", pins={"1": "COMMS_HSE_IN", "2": "GND", "3": "COMMS_HSE_OUT", "4": "GND"},
        mpn="ABM8-16.000MHZ-D2Y-T", temp_grade="-40C to +85C",
    ))
    add_c("27pF_50V_C0G", "COMMS_HSE_IN", "GND", "MCU_CTRL")
    add_c("27pF_50V_C0G", "COMMS_HSE_OUT", "GND", "MCU_CTRL")
    spec.add(Component(
        ref=ar.next("U"), value="TPS3823-33DBVR", lib_symbol="Power_Supervisor:TPS3823-xxDBV",
        group="MCU_CTRL",
        pins={"1": "COMMS_NRST", "2": "GND", "3": "COMMS_RST_N", "4": "COMMS_WDT_KICK", "5": "3V3_RF_CORE"},
        mpn="TPS3823-33DBVR", description="COMMS hardware WDT (1.6s)",
    ))
    add_c("100nF_25V_X7R", "3V3_RF_CORE", "GND", "MCU_CTRL")
    add_r("10k_1pct", "3V3_RF_CORE", "COMMS_RST_N", "MCU_CTRL")

    spec.add(Component(
        ref=ar.next("U"), value="SN65HVD230", lib_symbol="Interface_CAN_LIN:SN65HVD230",
        group="MCU_CTRL",
        pins={"1": "COMMS_CAN1_TX", "2": "GND", "3": "3V3_RF_CORE", "4": "COMMS_CAN1_RX", "5": "", "6": "CAN1_L", "7": "CAN1_H", "8": "CAN1_RS"},
        mpn="SN65HVD230DR", description="CAN1 transceiver (mid-stack un-terminated)",
    ))
    add_r("10k_1pct", "CAN1_RS", "GND", "MCU_CTRL")
    add_c("100nF_25V_X7R", "3V3_RF_CORE", "GND", "MCU_CTRL")
    spec.add(Component(
        ref=ar.next("D"), value="SM712", lib_symbol="Diode:SM712_SOT23",
        footprint="Package_TO_SOT_SMD:SOT-23", group="MCU_CTRL",
        pins={"1": "CAN1_H", "2": "CAN1_L", "3": "GND"},
        mpn="SM712-02HTG", temp_grade="-55C to +150C",
        description="Asymmetric -7/+12V bidirectional CAN1 ESD TVS",
    ))

    # 2. UHF 437 MHz (AX5043 + separate VDD_ANA caps + passive -40/+85C 16MHz xtal + 7th-order Chebyshev LPF + SMA)
    spec.add(Component(
        ref=ar.next("U"), value="AX5043", lib_symbol="RF:AX5043",
        group="UHF_RF",
        pins={
            "1": "UHF_VDDA1", "2": "GND", "3": "UHF_LPF_IN", "4": "UHF_ANTN", "5": "", "6": "GND",
            "7": "UHF_VDDA2", "8": "UHF_FILT", "9": "UHF_L2", "10": "UHF_L1",
            "11": "", "12": "", "13": "", "14": "UHF_CS", "15": "RF_SPI_SCK",
            "16": "UHF_MISO", "17": "RF_SPI_MOSI", "18": "", "19": "UHF_IRQ",
            "20": "AX_PWRAMP", "21": "", "22": "", "23": "3V3_RF_CORE", "24": "",
            "25": "", "26": "", "27": "UHF_XTAL_N", "28": "UHF_XTAL_P", "29": "GND",
        },
        mpn="AX5043-1-TA05", temp_grade="-40C to +85C", description="UHF 437 MHz narrow-band transceiver (9.6 kbps)",
    ))
    add_r("33R_1pct", "UHF_MISO", "RF_SPI_MISO", "UHF_RF", desc="AX5043 MISO contention damper")
    add_r("10k_1pct", "AX_PWRAMP", "AX_PWRAMP_MON", "UHF_RF", desc="Route AX5043 PWRAMP cleanly to MCU monitor (zero TX_PA_EN contention)")
    add_c("100pF_50V_C0G", "UHF_ANTN", "GND", "UHF_RF", desc="Single-ended ANTN AC ground return")
    add_c("100nF_25V_X7R", "UHF_VDDA1", "GND", "UHF_RF", desc="Separate VDD_ANA1 cap (no power_out tie)")
    add_c("100nF_25V_X7R", "UHF_VDDA2", "GND", "UHF_RF", desc="Separate VDD_ANA2 cap (no power_out tie)")
    add_c("100nF_25V_X7R", "3V3_RF_CORE", "GND", "UHF_RF")
    add_c("100nF_25V_X7R", "UHF_FILT", "GND", "UHF_RF")
    spec.add(Component(
        ref=ar.next("L"), value="22nH_RF", footprint="Inductor_SMD:L_0603_1608Metric",
        group="UHF_RF", pins={"1": "UHF_L1", "2": "UHF_L2"}, mpn="LQG18HN22NJ00D",
    ))
    # True passive -40C to +85C 16 MHz crystal (AX5043 provides internal programmable XTALCAP — no external load caps!)
    spec.add(Component(
        ref=ar.next("Y"), value="16MHz_RF", footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        group="UHF_RF", pins={"1": "UHF_XTAL_P", "2": "GND", "3": "UHF_XTAL_N", "4": "GND"},
        mpn="ABM8-16.000MHZ-D2Y-T", temp_grade="-40C to +85C", description="Passive 16 MHz AX5043 reference crystal (internal XTALCAP)",
    ))
    add_r("10k_1pct", "3V3_RF_CORE", "UHF_CS", "UHF_RF")

    # 7th-order 0.1 dB Chebyshev 437 MHz harmonic LPF (exact match to comms_uhf_lpf.cir!)
    add_c("7.5pF_50V_C0G", "UHF_LPF_IN", "GND", "UHF_RF", desc="UHF LPF C1 (7.5pF)")
    spec.add(Component(ref=ar.next("L"), value="22nH_RF", footprint="Inductor_SMD:L_0603_1608Metric", group="UHF_RF", pins={"1": "UHF_LPF_IN", "2": "UHF_LPF_N2"}, mpn="LQG18HN22NJ00D", description="UHF LPF L1 (22nH)"))
    add_c("13pF_50V_C0G", "UHF_LPF_N2", "GND", "UHF_RF", desc="UHF LPF C2 (13pF)")
    spec.add(Component(ref=ar.next("L"), value="24nH_RF", footprint="Inductor_SMD:L_0603_1608Metric", group="UHF_RF", pins={"1": "UHF_LPF_N2", "2": "UHF_LPF_N3"}, mpn="LQG18HN24NJ00D", description="UHF LPF L2 (24nH)"))
    add_c("13pF_50V_C0G", "UHF_LPF_N3", "GND", "UHF_RF", desc="UHF LPF C3 (13pF)")
    spec.add(Component(ref=ar.next("L"), value="22nH_RF", footprint="Inductor_SMD:L_0603_1608Metric", group="UHF_RF", pins={"1": "UHF_LPF_N3", "2": "UHF_ANT"}, mpn="LQG18HN22NJ00D", description="UHF LPF L3 (22nH)"))
    add_c("7.5pF_50V_C0G", "UHF_ANT", "GND", "UHF_RF", desc="UHF LPF C4 (7.5pF)")
    spec.add(Component(
        ref=ar.next("J"), value="UHF_SMA", footprint="Connector_Coaxial:SMA_Amphenol_132134_Vertical",
        group="UHF_RF", pins={"1": "UHF_ANT", "2": "GND"}, pin_names={"1": "RF", "2": "GND"},
        mpn="132134", temp_grade="-65C to +165C", description="437 MHz UHF antenna SMA connector",
    ))

    # 3. 2.4 GHz FLATSAT/DEV TRANSCEIVER (AT86RF233-Z) + Lumped LC Lattice Balun (100R diff -> 50R SE) + SMA
    spec.add(Component(
        ref=ar.next("U"), value="AT86RF233-Z", lib_symbol="RF_ZigBee:AT86RF233-Z",
        group="SBAND_RF",
        pins={
            "1": "", "2": "", "3": "GND", "4": "SB_RFP_RAW", "5": "SB_RFN_RAW", "6": "GND",
            "7": "GND", "8": "SBAND_RST_N", "9": "", "10": "", "11": "SBAND_SLPTR",
            "12": "GND", "13": "3V3_RF_CORE", "14": "3V3_RF_CORE", "15": "3V3_RF_CORE",
            "16": "GND", "17": "", "18": "GND", "19": "RF_SPI_SCK", "20": "SBAND_MISO",
            "21": "GND", "22": "RF_SPI_MOSI", "23": "SBAND_CS", "24": "SBAND_IRQ",
            "25": "SB_XTAL2", "26": "SB_XTAL1", "27": "GND", "28": "3V3_RF_CORE",
            "29": "3V3_RF_CORE", "30": "GND", "31": "GND", "32": "GND", "33": "GND",
        },
        mpn="AT86RF233-ZU", temp_grade="-40C to +85C", description="2.4 GHz ISM Flatsat/dev high-rate transceiver",
    ))
    add_r("33R_1pct", "SBAND_MISO", "RF_SPI_MISO", "SBAND_RF", desc="AT86RF233 MISO contention damper")
    # Mandatory series AC-coupling DC-block caps (<30 pF per AT86RF233 datasheet!) + matched 100R->50R 2.45GHz lattice balun
    spec.add(Component(
        ref=ar.next("C"), value="18pF_50V_C0G", footprint="Capacitor_SMD:C_0603_1608Metric",
        group="SBAND_RF", pins={"1": "SB_RFP_RAW", "2": "SB_RFP"}, mpn="GCM1885C1H180JA16D",
        temp_grade="-55C to +125C", description="AT86RF233 RFP series AC-coupling DC block",
    ))
    spec.add(Component(
        ref=ar.next("C"), value="18pF_50V_C0G", footprint="Capacitor_SMD:C_0603_1608Metric",
        group="SBAND_RF", pins={"1": "SB_RFN_RAW", "2": "SB_RFN"}, mpn="GCM1885C1H180JA16D",
        temp_grade="-55C to +125C", description="AT86RF233 RFN series AC-coupling DC block",
    ))
    spec.add(Component(
        ref=ar.next("C"), value="0.9pF_50V_C0G", footprint="Capacitor_SMD:C_0603_1608Metric",
        group="SBAND_RF", pins={"1": "SB_RFP", "2": "SBAND_ANT"}, mpn="GCM1885C1HR90CA16D",
        temp_grade="-55C to +125C", description="100R->50R lattice balun C1 (~72 ohm @ 2.45GHz)",
    ))
    spec.add(Component(
        ref=ar.next("L"), value="4.7nH_RF", footprint="Inductor_SMD:L_0603_1608Metric",
        group="SBAND_RF", pins={"1": "SB_RFP", "2": "GND"}, mpn="LQG18HN4N7S00D",
        temp_grade="-55C to +125C", description="100R->50R lattice balun L1 (~72 ohm @ 2.45GHz)",
    ))
    spec.add(Component(
        ref=ar.next("L"), value="4.7nH_RF", footprint="Inductor_SMD:L_0603_1608Metric",
        group="SBAND_RF", pins={"1": "SB_RFN", "2": "SBAND_ANT"}, mpn="LQG18HN4N7S00D",
        temp_grade="-55C to +125C", description="100R->50R lattice balun L2 (~72 ohm @ 2.45GHz)",
    ))
    spec.add(Component(
        ref=ar.next("C"), value="0.9pF_50V_C0G", footprint="Capacitor_SMD:C_0603_1608Metric",
        group="SBAND_RF", pins={"1": "SB_RFN", "2": "GND"}, mpn="GCM1885C1HR90CA16D",
        temp_grade="-55C to +125C", description="100R->50R lattice balun C2 (~72 ohm @ 2.45GHz)",
    ))
    add_c("100nF_25V_X7R", "3V3_RF_CORE", "GND", "SBAND_RF")
    add_c("100nF_25V_X7R", "3V3_RF_CORE", "GND", "SBAND_RF")
    add_r("10k_1pct", "3V3_RF_CORE", "SBAND_CS", "SBAND_RF")
    spec.add(Component(
        ref=ar.next("Y"), value="16MHz_SB", footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        group="SBAND_RF", pins={"1": "SB_XTAL1", "2": "GND", "3": "SB_XTAL2", "4": "GND"},
        mpn="ABM8-16.000MHZ-D2Y-T", temp_grade="-40C to +85C",
    ))
    add_c("27pF_50V_C0G", "SB_XTAL1", "GND", "SBAND_RF")
    add_c("27pF_50V_C0G", "SB_XTAL2", "GND", "SBAND_RF")
    spec.add(Component(
        ref=ar.next("J"), value="SBAND_SMA", footprint="Connector_Coaxial:SMA_Amphenol_132134_Vertical",
        group="SBAND_RF", pins={"1": "SBAND_ANT", "2": "GND"}, pin_names={"1": "RF", "2": "GND"},
        mpn="132134", temp_grade="-65C to +165C", description="S-band 2.25 GHz downlink SMA connector",
    ))

    # 4. HARDWARE RBF TX-INHIBIT eFUSE (5V_SW_COMMS -> 5V_PA_BUS) + INA226 x2 + BACKUP BURN-WIRE + ISOLATION
    # When RBF_SENSE_N is HIGH (RBF installed), Q_RBF_CLAMP pulls TX_PA_EN LOW -> PA strictly unpowered!
    spec.add(Component(
        ref=ar.next("Q"), value="AO3400A", lib_symbol="Transistor_FET:AO3400A",
        group="POWER_PA_SAFE", pins={"1": "RBF_SENSE_N", "2": "GND", "3": "TX_PA_EN"},
        mpn="AO3400A", description="Hardware RBF TX-inhibit clamp (blocks PA when RBF installed)",
    ))
    add_r("10k_1pct", "3V3_AO", "RBF_SENSE_N", "POWER_PA_SAFE", desc="Safe HIGH pull-up when RBF open")
    spec.add(Component(
        ref=ar.next("R"), value="1k_1pct", footprint="Resistor_SMD:R_0603_1608Metric",
        group="POWER_PA_SAFE", pins={"1": "TX_PA_CMD", "2": "TX_PA_EN"},
        mpn="RC0603FR-071KL", temp_grade="-55C to +125C", description="TX command series resistor (3.27V clean HIGH)",
    ))
    add_r("100k", "TX_PA_EN", "GND", "POWER_PA_SAFE", desc="Safe OFF PA enable pull-down")

    spec.add(Component(
        ref=ar.next("U"), value="TPS259620DDA", lib_symbol="Power_Management:TPS2596xx",
        group="POWER_PA_SAFE",
        pins={
            "1": "GND", "2": "PA_DVDT", "3": "TX_PA_EN", "4": "5V_SW_COMMS",
            "5": "PRE_5V_PA_BUS", "6": "PA_FLT_N", "7": "PA_ILIM", "8": "PA_OVC", "9": "GND",
        },
        mpn="TPS259620DDAR", temp_grade="-40C to +125C",
        description="RBF-inhibited latched PA power switch (1.80A, 5.7V OVC)",
    ))
    add_r("402k_1pct", "PA_OVC", "GND", "POWER_PA_SAFE", desc="TPS2596 OVCSEL 5.7V clamp for 5V_PA_BUS")
    add_r("499R_1pct", "PA_ILIM", "GND", "POWER_PA_SAFE", desc="1.80A PA limit (matches 02_power_budget)")
    add_r("0.02R_1206", "PRE_5V_PA_BUS", "5V_PA_BUS", "POWER_PA_SAFE", "Resistor_SMD:R_1206_3216Metric", "Discrete Kelvin shunt for INA226 5V_PA_BUS")
    add_c("10nF_25V_X7R", "PA_DVDT", "GND", "POWER_PA_SAFE")
    add_r("10k_1pct", "3V3_RF_CORE", "PA_FLT_N", "POWER_PA_SAFE")
    add_c("10uF_16V_X7R", "5V_PA_BUS", "GND", "POWER_PA_SAFE", "Capacitor_SMD:C_0805_2012Metric")
    # External flight RF PA module interface powered by RBF-inhibited 5V_PA_BUS
    spec.add(Component(
        ref=ar.next("J"), value="RF_PA_EXT_4P",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        group="POWER_PA_SAFE", pins={"1": "5V_PA_BUS", "2": "5V_PA_BUS", "3": "TX_PA_EN", "4": "GND"},
        pin_names={"1": "5V_PA1", "2": "5V_PA2", "3": "TX_EN", "4": "GND"}, mpn="61300411121",
        description="External +30dBm UHF / +33dBm S-band flight PA power & enable header",
    ))

    # 2x INA226 power monitors (3V3_SW_COMMS 0x45, 5V_PA_BUS 0x46 — both with discrete 0.02R shunts!)
    add_r("3.3k_1pct", "3V3_RF_CORE", "I2C_MON_SCL", "POWER_PA_SAFE")
    add_r("3.3k_1pct", "3V3_RF_CORE", "I2C_MON_SDA", "POWER_PA_SAFE")
    for vin, vout, a1, a0 in [
        ("3V3_SW_COMMS", "3V3_RF_CORE", "GND", "3V3_RF_CORE"),
        ("PRE_5V_PA_BUS", "5V_PA_BUS", "3V3_RF_CORE", "GND"),
    ]:
        if vin == "3V3_SW_COMMS":
            add_r("0.02R_1206", vin, vout, "POWER_PA_SAFE", "Resistor_SMD:R_1206_3216Metric")
        spec.add(Component(
            ref=ar.next("U"), value="INA226", lib_symbol="Sensor_Energy:INA226",
            group="POWER_PA_SAFE",
            pins={
                "1": a1, "2": a0, "3": "", "4": "I2C_MON_SDA", "5": "I2C_MON_SCL",
                "6": "3V3_RF_CORE", "7": "GND", "8": vout, "9": vout, "10": vin,
            },
            mpn="INA226AIDGSR", temp_grade="-40C to +125C", description=f"COMMS rail monitor {vout}",
        ))
        add_c("100nF_25V_X7R", "3V3_RF_CORE", "GND", "POWER_PA_SAFE")

    # Backup dual-MOSFET antenna burn-wire driver + 10k monitor isolation to MCU
    add_r("10k_1pct", "BURN_ANT_EN", "BURN_ANT_MON", "POWER_PA_SAFE", desc="High-Z monitor isolation (no OBC contention)")
    spec.add(Component(ref=ar.next("Q"), value="AO3401A", lib_symbol="Transistor_FET:AO3401A", group="POWER_PA_SAFE", pins={"1": "BW_BAK_PG", "2": "VBAT_RAW", "3": "BW_BAK_HI"}, mpn="AO3401A"))
    add_r("100k", "VBAT_RAW", "BW_BAK_PG", "POWER_PA_SAFE")
    add_r("47k", "BW_BAK_PG", "BW_BAK_AD", "POWER_PA_SAFE")
    spec.add(Component(ref=ar.next("Q"), value="AO3400A", lib_symbol="Transistor_FET:AO3400A", group="POWER_PA_SAFE", pins={"1": "BW_BAK_ARM", "2": "GND", "3": "BW_BAK_AD"}, mpn="AO3400A"))
    add_r("100k", "BW_BAK_ARM", "GND", "POWER_PA_SAFE")
    spec.add(Component(ref=ar.next("Q"), value="AO3400A", lib_symbol="Transistor_FET:AO3400A", group="POWER_PA_SAFE", pins={"1": "BURN_ANT_EN", "2": "GND", "3": "BW_BAK_LO"}, mpn="AO3400A"))
    add_r("100k", "BURN_ANT_EN", "GND", "POWER_PA_SAFE")
    spec.add(Component(ref=ar.next("J"), value="BURN_ANT_BAK", footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", group="POWER_PA_SAFE", pins={"1": "BW_BAK_HI", "2": "BW_BAK_LO"}, pin_names={"1": "BW+", "2": "BW-"}, mpn="61300211121"))
    add_d("SS34", "BW_BAK_HI", "BW_BAK_LO", "POWER_PA_SAFE", "Diode_SMD:D_SMA")

    for a, b in [
        ("SPI_COMMS_SCK_I", "SPI_COMMS_SCK"), ("SPI_COMMS_MOSI_I", "SPI_COMMS_MOSI"),
        ("SPI_COMMS_MISO_I", "SPI_COMMS_MISO"), ("SPI_COMMS_CS_I", "SPI_COMMS_CS"),
    ]:
        add_r("33R_1pct", a, b, "POWER_PA_SAFE")
    for a, b in [("UART_COMMS_TX_I", "UART_COMMS_TX"), ("UART_COMMS_RX_I", "UART_COMMS_RX")]:
        add_r("100R_1pct", a, b, "POWER_PA_SAFE")

    for net in ("3V3_SW_COMMS", "5V_SW_COMMS", "5V_PA_BUS", "GND", "CAN1_H", "CAN1_L", "TX_PA_EN", "RBF_SENSE_N"):
        spec.add(Component(
            ref=ar.next("TP"), value=net, footprint="TestPoint:TestPoint_Pad_D1.0mm",
            group="TEST_POINTS", pins={"1": net}, in_bom=False, on_board=True,
            description=f"Test point: {net}", mpn="TP_1MM",
        ))

    for c in spec.components:
        if c.group in ("POWER_PA_SAFE", "TEST_POINTS") and not c.ref.startswith("J"):
            c.pcb_layer = "B.Cu"

    return spec


if __name__ == "__main__":
    stats = build_board(make_comms_spec())
    if int(stats["erc_errors"]) or int(stats["drc_errors"]) or int(stats["unconnected"]) or int(stats["parity_errors"]):
        raise SystemExit(1)
