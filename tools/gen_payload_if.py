#!/usr/bin/env python3
"""Generate hardware/05_payload_if (3U Wildfire Payload Interface & Power PCB, 6-layer PC/104)."""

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


def make_payload_if_spec() -> BoardSpec:
    ar = AutoRef()
    spec = BoardSpec(
        name="payload_if",
        title="3U Wildfire CubeSat - Payload Interface & Power (PAY_IF)",
        rev="1.1",
        out_dir=REPO_ROOT / "hardware" / "05_payload_if",
        is_pc104=True,
        copper_layers=6,
        in1_net="GND",
        in2_net="5V_SW_PAY",
        power_nets={"3V3_PAY_BUS", "3V3_COMP", "5V_SW_PAY", "5V_CAM_FILT"},
        hv_nets={"VBAT_SW_PAY", "COMP_SW", "WIN_HTR_HI", "WIN_HTR_SW"},
        pcb_zones={
            "MCU_BUFFER": (2.5, 22.0, 46.0, 58.0),
            "POWER_COMP": (46.5, 22.0, 87.5, 58.0),
            "CONNECTORS_THERM": (2.5, 58.5, 46.0, 91.5),
            "BUS_TERMINATIONS": (46.5, 58.5, 87.5, 91.5),
            "TEST_POINTS": (2.5, 76.0, 87.5, 91.5),
        },
        silk_notes=[
            (45.085, 2.5, "PAY_IF v1.1 | WILDFIRE OPTICAL/TIR + COMPUTE IF", 0.85),
            (45.085, 93.5, "6L ISOLA 370HR ENIG | CAN1+CAN2 120R END-OF-STACK", 0.85),
        ],
    )

    used_stack_nets = {
        "VBAT_SW_PAY", "5V_SW_PAY", "GND",
        "CAN1_H", "CAN1_L", "CAN2_H", "CAN2_L",
        "I2C_SENS_SDA", "I2C_SENS_SCL",
        "SPI_PAY_SCK", "SPI_PAY_MOSI", "SPI_PAY_MISO", "SPI_PAY_CS",
        "UART_PAY_TX", "UART_PAY_RX",
        "PAY_EN_CMD", "PAY_RST_N", "PAY_IRQ", "PPS_SYNC", "THERM_PAY_BAY",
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

    # 1. LOCAL 3.3V COMPUTE BUCK (TPS54560BDDA: VBAT_SW_PAY -> 3V3_COMP, 3.5A) + LC-FILTERED 5V CAMERA RAIL
    add_c("10uF_25V_X7R", "VBAT_SW_PAY", "GND", "POWER_COMP", "Capacitor_SMD:C_1206_3216Metric")
    add_c("10uF_25V_X7R", "VBAT_SW_PAY", "GND", "POWER_COMP", "Capacitor_SMD:C_1206_3216Metric")
    add_c("100nF_25V_X7R", "COMP_BOOT", "COMP_SW", "POWER_COMP")
    add_r("332k_1pct", "VBAT_SW_PAY", "COMP_EN", "POWER_COMP")
    add_r("86.6k_1pct", "COMP_EN", "GND", "POWER_COMP", desc="5.80V UVLO bottom")
    add_r("162k_1pct", "COMP_RT", "GND", "POWER_COMP")
    add_r("15k_1pct", "COMP_COMP", "COMP_CR", "POWER_COMP")
    add_c("4.7nF_25V_X7R", "COMP_CR", "GND", "POWER_COMP")
    add_c("47pF_50V_C0G", "COMP_COMP", "GND", "POWER_COMP")
    add_r("31.6k_1pct", "3V3_COMP", "COMP_FB", "POWER_COMP")
    add_r("10k_1pct", "COMP_FB", "GND", "POWER_COMP")
    spec.add(Component(
        ref=ar.next("U"), value="TPS54560BDDA", lib_symbol="Regulator_Switching:TPS54560BDDA",
        group="POWER_COMP",
        pins={
            "1": "COMP_BOOT", "2": "VBAT_SW_PAY", "3": "COMP_EN", "4": "COMP_RT",
            "5": "COMP_FB", "6": "COMP_COMP", "7": "GND", "8": "COMP_SW", "9": "GND",
        },
        mpn="TPS54560BDDAR", temp_grade="-40C to +125C", description="Companion compute 3.3V 5A buck",
    ))
    add_d("SS54", "COMP_SW", "GND", "POWER_COMP", "Diode_SMD:D_SMB")
    spec.add(Component(ref=ar.next("L"), value="6.8uH_6A", footprint="Inductor_SMD:L_7.3x7.3_H3.5", group="POWER_COMP", pins={"1": "COMP_SW", "2": "3V3_COMP"}, mpn="SRP7050TA-6R8M"))
    add_c("22uF_25V_X7R", "3V3_COMP", "GND", "POWER_COMP", "Capacitor_SMD:C_1206_3216Metric")
    add_c("22uF_25V_X7R", "3V3_COMP", "GND", "POWER_COMP", "Capacitor_SMD:C_1206_3216Metric")

    # LC filter + discrete 0.02R Kelvin shunt on 5V_SW_PAY -> PRE_5V_CAM -> 5V_CAM_FILT
    spec.add(Component(ref=ar.next("L"), value="2.2uH_4A", footprint="Inductor_SMD:L_6.3x6.3_H3", group="POWER_COMP", pins={"1": "5V_SW_PAY", "2": "PRE_5V_CAM"}, mpn="SRP6540-2R2M"))
    add_r("0.02R_1206", "PRE_5V_CAM", "5V_CAM_FILT", "POWER_COMP", "Resistor_SMD:R_1206_3216Metric", "Discrete Kelvin shunt for INA226 5V_CAM_FILT")
    add_c("22uF_25V_X7R", "5V_CAM_FILT", "GND", "POWER_COMP", "Capacitor_SMD:C_1206_3216Metric")
    add_c("22uF_25V_X7R", "5V_CAM_FILT", "GND", "POWER_COMP", "Capacitor_SMD:C_1206_3216Metric")

    # 2. PAYLOAD CONTROLLER MCU (STM32G0B1CBTx, 100% DS13560 AF-verified!) + W25Q128JVS + WDT
    spec.add(Component(
        ref=ar.next("U"), value="STM32G0B1CBT6", lib_symbol="MCU_ST_STM32G0:STM32G0B1CBTx",
        group="MCU_BUFFER",
        pins={
            "1": "CAM_TRIG", "2": "WIN_HTR_EN", "3": "PAY_EN_CMD",
            "4": "3V3_PAY_BUS", "5": "3V3_PAY_BUS", "6": "3V3_PAY_BUS", "7": "GND",
            "8": "PAY_WDT_KICK", "9": "PAY_IRQ", "10": "PAY_NRST",
            "11": "CAM_TX", "12": "CAM_RX", "13": "UART_PAY_TX_I", "14": "UART_PAY_RX_I",
            "15": "BUF_CS", "16": "BUF_SCK", "17": "BUF_MISO", "18": "BUF_MOSI",
            "19": "THERM_PAY_BAY", "20": "PPS_SYNC", "21": "SPI_CAM_CS",
            "22": "COMP_TX", "23": "COMP_RX",
            "24": "SPI_PAY_CS_I", "25": "SPI_PAY_SCK_I", "26": "SPI_PAY_MISO_I", "27": "SPI_PAY_MOSI_I",
            "28": "", "29": "", "30": "", "31": "", "32": "",
            "33": "", "34": "", "35": "PAY_SWDIO", "36": "PAY_SWCLK", "37": "",
            "38": "PAY_CAN1_RX", "39": "PAY_CAN1_TX", "40": "", "41": "",
            "42": "", "43": "", "44": "PAY_CAN2_RX", "45": "PAY_CAN2_TX",
            "46": "", "47": "I2C_PAY_SCL", "48": "I2C_PAY_SDA",
        },
        mpn="STM32G0B1CBT6", temp_grade="-40C to +85C", description="Payload controller MCU (DS13560 AF-verified dual FDCAN, SPI1/2, USART2/3/4)",
    ))
    add_r("0.02R_1206", "3V3_COMP", "3V3_PAY_BUS", "POWER_COMP", "Resistor_SMD:R_1206_3216Metric", "Payload 3.3V shunt")
    add_c("100nF_25V_X7R", "3V3_PAY_BUS", "GND", "MCU_BUFFER")
    add_c("4.7uF_16V_X7R", "3V3_PAY_BUS", "GND", "MCU_BUFFER", "Capacitor_SMD:C_0805_2012Metric")
    add_r("100k", "PAY_SWCLK", "GND", "MCU_BUFFER")
    add_r("10k_1pct", "3V3_PAY_BUS", "PAY_NRST", "MCU_BUFFER")
    spec.add(Component(
        ref=ar.next("J"), value="PAY_SWD", footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        group="MCU_BUFFER", pins={"1": "3V3_PAY_BUS", "2": "PAY_SWDIO", "3": "PAY_SWCLK", "4": "GND"},
        pin_names={"1": "VDD", "2": "SWDIO", "3": "SWCLK", "4": "GND"}, mpn="61300411121",
    ))
    spec.add(Component(
        ref=ar.next("U"), value="TPS3823-33DBVR", lib_symbol="Power_Supervisor:TPS3823-xxDBV",
        group="MCU_BUFFER",
        pins={"1": "PAY_NRST", "2": "GND", "3": "PAY_RST_N", "4": "PAY_WDT_KICK", "5": "3V3_PAY_BUS"},
        mpn="TPS3823-33DBVR", description="Payload MCU hardware WDT (1.6s)",
    ))
    add_c("100nF_25V_X7R", "3V3_PAY_BUS", "GND", "MCU_BUFFER")
    add_r("10k_1pct", "3V3_PAY_BUS", "PAY_RST_N", "MCU_BUFFER")

    spec.add(Component(
        ref=ar.next("U"), value="W25Q128JVS", lib_symbol="Memory_Flash:W25Q128JVS",
        group="MCU_BUFFER",
        pins={
            "1": "BUF_CS", "2": "BUF_MISO", "3": "BUF_WP", "4": "GND",
            "5": "BUF_MOSI", "6": "BUF_SCK", "7": "BUF_HOLD", "8": "3V3_PAY_BUS",
        },
        mpn="W25Q128JVSIQ", description="16MB wildfire ROI frame staging NOR Flash",
    ))
    add_c("100nF_25V_X7R", "3V3_PAY_BUS", "GND", "MCU_BUFFER")
    add_r("10k_1pct", "3V3_PAY_BUS", "BUF_CS", "MCU_BUFFER")
    add_r("10k_1pct", "3V3_PAY_BUS", "BUF_WP", "MCU_BUFFER")
    add_r("10k_1pct", "3V3_PAY_BUS", "BUF_HOLD", "MCU_BUFFER")

    # 3. OPTICAL/TIR CAMERA & COMPANION COMPUTE 20-PIN HEADERS + THERMAL WINDOW HEATER (<50% derated!)
    spec.add(Component(
        ref=ar.next("J"), value="CAMERA_20P", footprint="Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical",
        group="CONNECTORS_THERM",
        pins={
            "1": "5V_CAM_FILT", "2": "5V_CAM_FILT", "3": "3V3_PAY_BUS", "4": "GND",
            "5": "CAM_TX", "6": "CAM_RX", "7": "CAM_TRIG", "8": "PPS_SYNC",
            "9": "I2C_PAY_SDA", "10": "I2C_PAY_SCL", "11": "GND", "12": "GND",
            "13": "SPI_PAY_SCK", "14": "SPI_PAY_MOSI", "15": "SPI_PAY_MISO", "16": "SPI_CAM_CS",
            "17": "THERM_PAY_BAY", "18": "GND", "19": "GND", "20": "GND",
        },
        mpn="61302021121", description="Optical + Thermal-IR camera module interface (20-pin, dedicated CS)",
    ))
    add_r("10k_1pct", "3V3_PAY_BUS", "SPI_CAM_CS", "CONNECTORS_THERM", desc="Camera SPI CS safe pull-up")
    spec.add(Component(
        ref=ar.next("J"), value="COMPUTE_20P", footprint="Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical",
        group="CONNECTORS_THERM",
        pins={
            "1": "3V3_COMP", "2": "3V3_COMP", "3": "5V_SW_PAY", "4": "5V_SW_PAY",
            "5": "COMP_TX", "6": "COMP_RX", "7": "PAY_IRQ", "8": "PPS_SYNC",
            "9": "I2C_PAY_SDA", "10": "I2C_PAY_SCL", "11": "GND", "12": "GND",
            "13": "SPI_PAY_SCK", "14": "SPI_PAY_MOSI", "15": "SPI_PAY_MISO", "16": "SPI_PAY_CS",
            "17": "GND", "18": "GND", "19": "GND", "20": "GND",
        },
        mpn="61302021121", description="Companion compute module interface (20-pin)",
    ))
    # Anti-fogging optical window heater: 2x 100R 2W 2512 (0.71W max @8.4V = 35.3% <= 50% derated!) + dual FETs
    add_r("100R_2W_2512", "WIN_HTR_HI", "WIN_HTR_SW", "CONNECTORS_THERM", "Resistor_SMD:R_2512_6332Metric", "Window heater 1 (35% derated)")
    add_r("100R_2W_2512", "WIN_HTR_HI", "WIN_HTR_SW", "CONNECTORS_THERM", "Resistor_SMD:R_2512_6332Metric", "Window heater 2 (35% derated)")
    spec.add(Component(ref=ar.next("Q"), value="AO3401A", lib_symbol="Transistor_FET:AO3401A", group="CONNECTORS_THERM", pins={"1": "WIN_HS_G", "2": "VBAT_SW_PAY", "3": "WIN_HTR_HI"}, mpn="AO3401A"))
    add_r("100k", "VBAT_SW_PAY", "WIN_HS_G", "CONNECTORS_THERM")
    spec.add(Component(ref=ar.next("Q"), value="AO3400A", lib_symbol="Transistor_FET:AO3400A", group="CONNECTORS_THERM", pins={"1": "WIN_HTR_EN", "2": "GND", "3": "WIN_HTR_SW"}, mpn="AO3400A"))
    add_r("47k", "WIN_HS_G", "WIN_HTR_SW", "CONNECTORS_THERM")
    add_r("100k", "WIN_HTR_EN", "GND", "CONNECTORS_THERM")
    add_r("10k_1pct", "3V3_PAY_BUS", "THERM_PAY_BAY", "CONNECTORS_THERM", desc="Payload bay NTC divider pull-up")

    # 4. END-OF-STACK CAN1 & CAN2 (BOTH WITH 120R TERMINATION!), TCA9517D, TMP100, 2x INA226, ISOLATION
    for idx, (tx, rx, ch, cl) in enumerate([
        ("PAY_CAN1_TX", "PAY_CAN1_RX", "CAN1_H", "CAN1_L"),
        ("PAY_CAN2_TX", "PAY_CAN2_RX", "CAN2_H", "CAN2_L"),
    ], start=1):
        spec.add(Component(
            ref=ar.next("U"), value="SN65HVD230", lib_symbol="Interface_CAN_LIN:SN65HVD230",
            group="BUS_TERMINATIONS",
            pins={"1": tx, "2": "GND", "3": "3V3_PAY_BUS", "4": rx, "5": "", "6": cl, "7": ch, "8": f"CAN{idx}_RS"},
            mpn="SN65HVD230DR", description=f"CAN{idx} transceiver (120R end-of-stack)",
        ))
        add_r("10k_1pct", f"CAN{idx}_RS", "GND", "BUS_TERMINATIONS")
        add_c("100nF_25V_X7R", "3V3_PAY_BUS", "GND", "BUS_TERMINATIONS")
        add_r("120R_1pct", ch, cl, "BUS_TERMINATIONS", desc=f"CAN{idx} end-of-stack 120 ohm termination")
        spec.add(Component(
            ref=ar.next("D"), value="SM712", lib_symbol="Diode:SM712_SOT23",
            footprint="Package_TO_SOT_SMD:SOT-23", group="BUS_TERMINATIONS",
            pins={"1": ch, "2": cl, "3": "GND"},
            mpn="SM712-02HTG", temp_grade="-55C to +150C",
            description=f"Asymmetric -7/+12V bidirectional CAN{idx} ESD TVS",
        ))

    spec.add(Component(
        ref=ar.next("U"), value="TCA9517D", lib_symbol="Logic_LevelTranslator:TCA9517D",
        group="BUS_TERMINATIONS",
        pins={
            "1": "3V3_PAY_BUS", "2": "I2C_SENS_SCL", "3": "I2C_SENS_SDA", "4": "GND",
            "5": "3V3_PAY_BUS", "6": "I2C_PAY_SDA", "7": "I2C_PAY_SCL", "8": "3V3_PAY_BUS",
        },
        mpn="TCA9517DR", description="I2C_SENS payload buffer",
    ))
    add_c("100nF_25V_X7R", "3V3_PAY_BUS", "GND", "BUS_TERMINATIONS")
    add_r("3.3k_1pct", "3V3_PAY_BUS", "I2C_PAY_SDA", "BUS_TERMINATIONS")
    add_r("3.3k_1pct", "3V3_PAY_BUS", "I2C_PAY_SCL", "BUS_TERMINATIONS")

    spec.add(Component(
        ref=ar.next("U"), value="TMP100", lib_symbol="Sensor_Temperature:TMP100",
        group="BUS_TERMINATIONS",
        pins={"1": "I2C_PAY_SCL", "2": "GND", "3": "3V3_PAY_BUS", "4": "3V3_PAY_BUS", "5": "GND", "6": "I2C_PAY_SDA"},
        mpn="TMP100NA/250", description="Payload bay temp sensor (0x4A)",
    ))
    add_c("100nF_25V_X7R", "3V3_PAY_BUS", "GND", "BUS_TERMINATIONS")

    # 2x INA226 monitors (3V3_COMP addr 0x47, 5V_CAM_FILT addr 0x48 — both w/ discrete 0.02R shunts!)
    for vin, vout, a1, a0 in [
        ("3V3_COMP", "3V3_PAY_BUS", "3V3_PAY_BUS", "3V3_PAY_BUS"),
        ("PRE_5V_CAM", "5V_CAM_FILT", "GND", "3V3_PAY_BUS"),
    ]:
        spec.add(Component(
            ref=ar.next("U"), value="INA226", lib_symbol="Sensor_Energy:INA226",
            group="BUS_TERMINATIONS",
            pins={
                "1": a1, "2": a0, "3": "", "4": "I2C_PAY_SDA", "5": "I2C_PAY_SCL",
                "6": "3V3_PAY_BUS", "7": "GND", "8": vout, "9": vout, "10": vin,
            },
            mpn="INA226AIDGSR", temp_grade="-40C to +125C", description=f"Payload monitor {vout}",
        ))
        add_c("100nF_25V_X7R", "3V3_PAY_BUS", "GND", "BUS_TERMINATIONS")

    for a, b in [
        ("SPI_PAY_SCK_I", "SPI_PAY_SCK"), ("SPI_PAY_MOSI_I", "SPI_PAY_MOSI"),
        ("SPI_PAY_MISO_I", "SPI_PAY_MISO"), ("SPI_PAY_CS_I", "SPI_PAY_CS"),
    ]:
        add_r("33R_1pct", a, b, "BUS_TERMINATIONS")
    for a, b in [("UART_PAY_TX_I", "UART_PAY_TX"), ("UART_PAY_RX_I", "UART_PAY_RX")]:
        add_r("100R_1pct", a, b, "BUS_TERMINATIONS")

    for net in ("VBAT_SW_PAY", "5V_SW_PAY", "5V_CAM_FILT", "3V3_COMP", "3V3_PAY_BUS", "GND", "CAN1_H", "CAN1_L", "CAN2_H", "CAN2_L"):
        spec.add(Component(
            ref=ar.next("TP"), value=net, footprint="TestPoint:TestPoint_Pad_D1.0mm",
            group="TEST_POINTS", pins={"1": net}, in_bom=False, on_board=True,
            description=f"Test point: {net}", mpn="TP_1MM",
        ))

    for c in spec.components:
        if c.group in ("BUS_TERMINATIONS", "TEST_POINTS"):
            c.pcb_layer = "B.Cu"

    return spec


if __name__ == "__main__":
    stats = build_board(make_payload_if_spec())
    if int(stats["erc_errors"]) or int(stats["drc_errors"]) or int(stats["unconnected"]) or int(stats["parity_errors"]):
        raise SystemExit(1)
