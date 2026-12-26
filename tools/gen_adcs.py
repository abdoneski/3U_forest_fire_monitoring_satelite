#!/usr/bin/env python3
"""Generate hardware/03_adcs (3U CubeSat ADCS) KiCad 10 package (6-layer PC/104)."""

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


def make_adcs_spec() -> BoardSpec:
    ar = AutoRef()
    spec = BoardSpec(
        name="adcs",
        title="3U Wildfire CubeSat - Attitude Determination & Control (ADCS)",
        rev="1.1",
        out_dir=REPO_ROOT / "hardware" / "03_adcs",
        is_pc104=True,
        copper_layers=6,
        in1_net="GND",
        in2_net="3V3_SW_ADCS",
        power_nets={"3V3_SW_ADCS", "3V3_ADCS_CORE", "5V_SW_ADCS", "5V_RW_BUS", "5V_MTQ_BUS"},
        pcb_zones={
            "MCU_CTRL": (22.0, 26.0, 62.0, 60.0),
            "MAG_ISOLATED": (66.0, 74.0, 87.5, 91.5),
            "IMU_SUN": (2.5, 62.0, 62.0, 91.5),
            "ACTUATORS": (2.5, 22.0, 62.0, 62.0),
            "BUS_MON": (62.5, 22.0, 87.5, 72.0),
            "TEST_POINTS": (62.5, 72.5, 87.5, 91.5),
        },
        silk_notes=[
            (45.085, 2.5, "ADCS v1.1 | STM32G0B1CB | LIS3MDL | BMI088 | 3x MTQ", 0.85),
            (45.085, 93.5, "6L ISOLA 370HR ENIG | CAN1/CAN2 MID-STACK | RW eFUSE", 0.85),
        ],
    )

    used_stack_nets = {
        "3V3_SW_ADCS", "5V_SW_ADCS", "GND",
        "CAN1_H", "CAN1_L", "CAN2_H", "CAN2_L",
        "I2C_SENS_SDA", "I2C_SENS_SCL",
        "SPI_ADCS_SCK", "SPI_ADCS_MOSI", "SPI_ADCS_MISO", "SPI_ADCS_CS",
        "UART_ADCS_TX", "UART_ADCS_RX",
        "ADCS_RST_N", "ADCS_IRQ", "PPS_SYNC",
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

    # 1. ADCS MCU (STM32G0B1CBT6, LQFP-48, native dual FDCAN1+FDCAN2 per ST DS13560!)
    # High-rate EKF/PD attitude estimation executes on OBC Cortex-M4F; ADCS MCU handles sensors, 6x HW TIM PWM, dual FDCAN.
    spec.add(Component(
        ref=ar.next("U"), value="STM32G0B1CBT6", lib_symbol="MCU_ST_STM32G0:STM32G0B1CBTx",
        group="MCU_CTRL",
        pins={
            "1": "ADCS_WDT_KICK", "2": "MTQ_SLP_N", "3": "RW_EN",
            "4": "3V3_ADCS_CORE", "5": "3V3_ADCS_CORE", "6": "3V3_ADCS_CORE", "7": "GND",
            "8": "ADCS_HSE_IN", "9": "ADCS_HSE_OUT", "10": "ADCS_NRST",
            "11": "SUN_ADC0", "12": "SUN_ADC1", "13": "UART_ADCS_TX_I", "14": "UART_ADCS_RX_I",
            "15": "SUN_ADC2", "16": "SUN_ADC3", "17": "MTQ_X_IN1", "18": "MTQ_X_IN2",
            "19": "MTQ_Y_IN1", "20": "MTQ_Y_IN2", "21": "RW_FLT_N",
            "22": "I2C_ADCS_SCL", "23": "I2C_ADCS_SDA",
            "24": "SPI_ADCS_CS_I", "25": "SPI_ADCS_SCK_I", "26": "SPI_ADCS_MISO_I", "27": "SPI_ADCS_MOSI_I",
            "28": "", "29": "", "30": "", "31": "IMU_CS_ACC", "32": "",
            "33": "IMU_CS_GYR", "34": "ADCS_IRQ", "35": "ADCS_SWDIO", "36": "ADCS_SWCLK",
            "37": "MTQ_Z_IN1", "38": "ADCS_CAN1_RX", "39": "ADCS_CAN1_TX",
            "40": "MAG_DRDY", "41": "IMU_INT1", "42": "MTQ_Z_IN2", "43": "PPS_SYNC",
            "44": "ADCS_CAN2_RX", "45": "ADCS_CAN2_TX", "46": "",
            "47": "SENS_SCL", "48": "SENS_SDA",
        },
        mpn="STM32G0B1CBT6", temp_grade="-40C to +85C",
        description="ADCS IO/actuator MCU (ARM Cortex-M0+, native dual FDCAN1+FDCAN2, 6x HW TIM PWM)",
    ))
    for _ in range(3):
        add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "MCU_CTRL", desc="MCU VDD bypass")
    add_c("4.7uF_16V_X7R", "3V3_ADCS_CORE", "GND", "MCU_CTRL", "Capacitor_SMD:C_0805_2012Metric", "MCU bulk cap")
    add_r("100k", "ADCS_SWCLK", "GND", "MCU_CTRL", desc="SWCLK/BOOT0 pull-down")
    add_r("10k_1pct", "3V3_ADCS_CORE", "ADCS_NRST", "MCU_CTRL", desc="NRST pull-up")
    spec.add(Component(
        ref=ar.next("J"), value="ADCS_SWD", footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        group="MCU_CTRL", pins={"1": "3V3_ADCS_CORE", "2": "ADCS_SWDIO", "3": "ADCS_SWCLK", "4": "GND"},
        pin_names={"1": "VDD", "2": "SWDIO", "3": "SWCLK", "4": "GND"}, mpn="61300411121",
        description="Local ADCS SWD header",
    ))
    spec.add(Component(
        ref=ar.next("Y"), value="16MHz_HSE", footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        group="MCU_CTRL", pins={"1": "ADCS_HSE_IN", "2": "GND", "3": "ADCS_HSE_OUT", "4": "GND"},
        mpn="ABM8-16.000MHZ-D2Y-T", temp_grade="-40C to +85C",
    ))
    add_c("27pF_50V_C0G", "ADCS_HSE_IN", "GND", "MCU_CTRL")
    add_c("27pF_50V_C0G", "ADCS_HSE_OUT", "GND", "MCU_CTRL")

    spec.add(Component(
        ref=ar.next("U"), value="TPS3823-33DBVR", lib_symbol="Power_Supervisor:TPS3823-xxDBV",
        group="MCU_CTRL",
        pins={"1": "ADCS_NRST", "2": "GND", "3": "ADCS_RST_N", "4": "ADCS_WDT_KICK", "5": "3V3_ADCS_CORE"},
        mpn="TPS3823-33DBVR", temp_grade="-40C to +85C", description="ADCS hardware WDT (1.6s)",
    ))
    add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "MCU_CTRL")
    add_r("10k_1pct", "3V3_ADCS_CORE", "ADCS_RST_N", "MCU_CTRL")

    # 2. SENSORS: LIS3MDL (isolated corner away from MTQ!), BMI088 6-axis IMU, MCP6004 4-ch sun-sensor TIA
    spec.add(Component(
        ref=ar.next("U"), value="LIS3MDL", lib_symbol="Sensor_Magnetic:LIS3MDL",
        group="MAG_ISOLATED",
        pins={
            "1": "SENS_SCL", "2": "GND", "3": "GND", "4": "MAG_C1", "5": "3V3_ADCS_CORE",
            "6": "3V3_ADCS_CORE", "7": "", "8": "MAG_DRDY", "9": "MAG_SA1", "10": "3V3_ADCS_CORE",
            "11": "SENS_SDA", "12": "GND",
        },
        mpn="LIS3MDLTR", temp_grade="-40C to +85C", description="3-axis magnetometer (I2C addr 0x1C, isolated corner)",
    ))
    add_r("10k_1pct", "MAG_SA1", "GND", "MAG_ISOLATED", desc="LIS3MDL SA1=0 strap (addr 0x1C)")
    add_c("100nF_25V_X7R", "MAG_C1", "GND", "MAG_ISOLATED", desc="LIS3MDL C1 cap")
    add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "MAG_ISOLATED", desc="LIS3MDL VDD bypass")
    add_r("3.3k_1pct", "3V3_ADCS_CORE", "SENS_SCL", "MAG_ISOLATED")
    add_r("3.3k_1pct", "3V3_ADCS_CORE", "SENS_SDA", "MAG_ISOLATED")

    spec.add(Component(
        ref=ar.next("U"), value="BMI088", lib_symbol="Sensor_Motion:BMI088",
        group="IMU_SUN",
        pins={
            "1": "", "2": "GND", "3": "3V3_ADCS_CORE", "4": "GND", "5": "IMU_CS_GYR",
            "6": "GND", "7": "GND", "8": "SPI_ADCS_SCK_I", "9": "SPI_ADCS_MOSI_I", "10": "BMI_SDO2",
            "11": "3V3_ADCS_CORE", "12": "", "13": "", "14": "IMU_CS_ACC", "15": "BMI_SDO1", "16": "IMU_INT1",
        },
        mpn="BMI088", temp_grade="-40C to +85C", description="6-axis low-noise accel/gyro (SPI mode)",
    ))
    add_r("33R_1pct", "BMI_SDO1", "SPI_ADCS_MISO_I", "IMU_SUN", desc="BMI088 accel SDO1 contention damper")
    add_r("33R_1pct", "BMI_SDO2", "SPI_ADCS_MISO_I", "IMU_SUN", desc="BMI088 gyro SDO2 contention damper")
    add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "IMU_SUN")
    add_r("10k_1pct", "3V3_ADCS_CORE", "IMU_CS_ACC", "IMU_SUN")
    add_r("10k_1pct", "3V3_ADCS_CORE", "IMU_CS_GYR", "IMU_SUN")

    # MCP6004 4-channel photodiode TIA (100k || 47pF matching adcs_sunsensor_tia.cir!)
    spec.add(Component(
        ref=ar.next("U"), value="MCP6004", lib_symbol="Amplifier_Operational:MCP6004",
        footprint="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", group="IMU_SUN",
        pins={
            "1": "SUN_ADC0", "2": "SUN_INV0", "3": "GND", "4": "3V3_ADCS_CORE",
            "5": "GND", "6": "SUN_INV1", "7": "SUN_ADC1",
            "8": "SUN_ADC2", "9": "SUN_INV2", "10": "GND", "11": "GND",
            "12": "GND", "13": "SUN_INV3", "14": "SUN_ADC3",
        },
        mpn="MCP6004-I/ST", temp_grade="-40C to +85C", description="4-ch coarse sun-sensor photodiode TIA",
    ))
    add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "IMU_SUN")
    for ch in range(4):
        add_r("100k_1pct", f"SUN_INV{ch}", f"SUN_ADC{ch}", "IMU_SUN", desc=f"TIA feedback R ch.{ch} (100k)")
        add_c("47pF_50V_C0G", f"SUN_INV{ch}", f"SUN_ADC{ch}", "IMU_SUN", desc=f"TIA comp cap ch.{ch} (47pF)")
    spec.add(Component(
        ref=ar.next("J"), value="SUN_PD_4CH", footprint="Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical",
        group="IMU_SUN",
        pins={"1": "SUN_INV0", "2": "SUN_INV1", "3": "SUN_INV2", "4": "SUN_INV3", "5": "GND", "6": "GND"},
        pin_names={"1": "PD0", "2": "PD1", "3": "PD2", "4": "PD3", "5": "GND1", "6": "GND2"},
        mpn="61300621121", description="Coarse sun-sensor photodiode harness",
    ))

    # 3. ACTUATORS: 3x DRV8837 MTQ H-bridges (X,Y,Z) + TPS259620DDA-protected 3-axis RW header + GNSS PPS header
    for axis in ("X", "Y", "Z"):
        spec.add(Component(
            ref=ar.next("U"), value="DRV8837", lib_symbol="Driver_Motor:DRV8837",
            group="ACTUATORS",
            pins={
                "1": "5V_MTQ_BUS", "2": f"MTQ_{axis}_P", "3": f"MTQ_{axis}_N", "4": "GND",
                "5": f"MTQ_{axis}_IN2", "6": f"MTQ_{axis}_IN1", "7": "MTQ_SLP_N", "8": "3V3_ADCS_CORE", "9": "GND",
            },
            mpn="DRV8837DSGR", temp_grade="-40C to +85C", description=f"MTQ {axis}-axis H-bridge driver (1.8A)",
        ))
        add_c("100nF_25V_X7R", "5V_MTQ_BUS", "GND", "ACTUATORS")
        add_d("SMAJ12A", f"MTQ_{axis}_P", "GND", "ACTUATORS", "Diode_SMD:D_SMA", f"MTQ {axis}+ 12V TVS")
        add_d("SMAJ12A", f"MTQ_{axis}_N", "GND", "ACTUATORS", "Diode_SMD:D_SMA", f"MTQ {axis}- 12V TVS")
        spec.add(Component(
            ref=ar.next("J"), value=f"MTQ_{axis}_COIL",
            footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            group="ACTUATORS", pins={"1": f"MTQ_{axis}_P", "2": f"MTQ_{axis}_N"},
            pin_names={"1": "+", "2": "-"}, mpn="61300211121", description=f"Magnetorquer {axis} coil header",
        ))
    add_r("100k", "MTQ_SLP_N", "GND", "ACTUATORS", desc="Safe OFF sleep pull-down on MTQ drivers")

    # Reaction-wheel power eFuse (TPS259620DDA latch-off on 5V_SW_ADCS) + 3-axis RW header
    spec.add(Component(
        ref=ar.next("U"), value="TPS259620DDA", lib_symbol="Power_Management:TPS2596xx",
        group="ACTUATORS",
        pins={
            "1": "GND", "2": "RW_DVDT", "3": "RW_EN", "4": "5V_MTQ_BUS",
            "5": "5V_RW_BUS", "6": "RW_FLT_N", "7": "RW_ILIM", "8": "RW_OVC", "9": "GND",
        },
        mpn="TPS259620DDAR", temp_grade="-40C to +125C", description="Latched eFuse for 3-axis reaction wheels (1.2A, 5.7V OVC)",
    ))
    add_r("402k_1pct", "RW_OVC", "GND", "ACTUATORS", desc="TPS2596 OVCSEL 5.7V clamp for 5V_RW_BUS")
    add_r("732R_1pct", "RW_ILIM", "GND", "ACTUATORS", desc="RW ILIM 1.2A")
    add_c("10nF_25V_X7R", "RW_DVDT", "GND", "ACTUATORS")
    add_r("10k_1pct", "3V3_ADCS_CORE", "RW_FLT_N", "ACTUATORS")
    add_r("100k", "RW_EN", "GND", "ACTUATORS", desc="RW default-OFF pull-down")
    add_c("10uF_16V_X7R", "5V_RW_BUS", "GND", "ACTUATORS", "Capacitor_SMD:C_0805_2012Metric")
    spec.add(Component(
        ref=ar.next("J"), value="RW_3AXIS_HDR",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical",
        group="ACTUATORS",
        pins={"1": "5V_RW_BUS", "2": "5V_RW_BUS", "3": "I2C_ADCS_SCL", "4": "I2C_ADCS_SDA", "5": "GND", "6": "GND"},
        pin_names={"1": "5V1", "2": "5V2", "3": "SCL", "4": "SDA", "5": "GND1", "6": "GND2"},
        mpn="61300621121", description="3-axis reaction wheel harness",
    ))

    # 4. BUS INTERFACES (CAN1 & CAN2 MID-STACK UN-TERMINATED!), TCA9517D, 2x INA226, SERIES ISOLATION
    for idx, (tx, rx, ch, cl) in enumerate([
        ("ADCS_CAN1_TX", "ADCS_CAN1_RX", "CAN1_H", "CAN1_L"),
        ("ADCS_CAN2_TX", "ADCS_CAN2_RX", "CAN2_H", "CAN2_L"),
    ], start=1):
        spec.add(Component(
            ref=ar.next("U"), value="SN65HVD230", lib_symbol="Interface_CAN_LIN:SN65HVD230",
            group="BUS_MON",
            pins={"1": tx, "2": "GND", "3": "3V3_ADCS_CORE", "4": rx, "5": "", "6": cl, "7": ch, "8": f"CAN{idx}_RS"},
            mpn="SN65HVD230DR", temp_grade="-40C to +85C", description=f"CAN{idx} transceiver (mid-stack un-terminated)",
        ))
        add_r("10k_1pct", f"CAN{idx}_RS", "GND", "BUS_MON")
        add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "BUS_MON")
        spec.add(Component(
            ref=ar.next("D"), value="SM712", lib_symbol="Diode:SM712_SOT23",
            footprint="Package_TO_SOT_SMD:SOT-23", group="BUS_MON",
            pins={"1": ch, "2": cl, "3": "GND"},
            mpn="SM712-02HTG", temp_grade="-55C to +150C",
            description=f"Asymmetric -7/+12V bidirectional CAN{idx} ESD TVS",
        ))

    spec.add(Component(
        ref=ar.next("U"), value="TCA9517D", lib_symbol="Logic_LevelTranslator:TCA9517D",
        group="BUS_MON",
        pins={
            "1": "3V3_ADCS_CORE", "2": "I2C_SENS_SCL", "3": "I2C_SENS_SDA", "4": "GND",
            "5": "3V3_ADCS_CORE", "6": "I2C_ADCS_SDA", "7": "I2C_ADCS_SCL", "8": "3V3_ADCS_CORE",
        },
        mpn="TCA9517DR", temp_grade="-40C to +85C", description="I2C_SENS repeater",
    ))
    add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "BUS_MON")
    add_r("3.3k_1pct", "3V3_ADCS_CORE", "I2C_ADCS_SDA", "BUS_MON")
    add_r("3.3k_1pct", "3V3_ADCS_CORE", "I2C_ADCS_SCL", "BUS_MON")

    # 2x INA226 current monitors (3V3_SW_ADCS addr 0x42, 5V_SW_ADCS addr 0x43)
    for vin, vout, addr1, addr0 in [
        ("3V3_SW_ADCS", "3V3_ADCS_CORE", "GND", "3V3_ADCS_CORE"),
        ("5V_SW_ADCS", "5V_MTQ_BUS", "3V3_ADCS_CORE", "GND"),
    ]:
        add_r("0.02R_1206", vin, vout, "BUS_MON", "Resistor_SMD:R_1206_3216Metric", f"INA226 shunt {vin}")
        spec.add(Component(
            ref=ar.next("U"), value="INA226", lib_symbol="Sensor_Energy:INA226",
            group="BUS_MON",
            pins={
                "1": addr1, "2": addr0, "3": "", "4": "I2C_ADCS_SDA", "5": "I2C_ADCS_SCL",
                "6": "3V3_ADCS_CORE", "7": "GND", "8": vout, "9": vout, "10": vin,
            },
            mpn="INA226AIDGSR", temp_grade="-40C to +125C", description=f"Monitor {vin}",
        ))
        add_c("100nF_25V_X7R", "3V3_ADCS_CORE", "GND", "BUS_MON")

    # Series isolation on SPI_ADCS / UART_ADCS
    for a, b in [
        ("SPI_ADCS_SCK_I", "SPI_ADCS_SCK"), ("SPI_ADCS_MOSI_I", "SPI_ADCS_MOSI"),
        ("SPI_ADCS_MISO_I", "SPI_ADCS_MISO"), ("SPI_ADCS_CS_I", "SPI_ADCS_CS"),
    ]:
        add_r("33R_1pct", a, b, "BUS_MON")
    for a, b in [("UART_ADCS_TX_I", "UART_ADCS_TX"), ("UART_ADCS_RX_I", "UART_ADCS_RX")]:
        add_r("100R_1pct", a, b, "BUS_MON")

    for net in ("3V3_SW_ADCS", "5V_SW_ADCS", "5V_RW_BUS", "GND", "CAN1_H", "CAN1_L", "CAN2_H", "CAN2_L", "PPS_SYNC"):
        spec.add(Component(
            ref=ar.next("TP"), value=net, footprint="TestPoint:TestPoint_Pad_D1.0mm",
            group="TEST_POINTS", pins={"1": net}, in_bom=False, on_board=True,
            description=f"Test point: {net}", mpn="TP_1MM",
        ))

    for c in spec.components:
        if c.group in ("BUS_MON", "TEST_POINTS"):
            c.pcb_layer = "B.Cu"

    return spec


if __name__ == "__main__":
    stats = build_board(make_adcs_spec())
    if int(stats["erc_errors"]) or int(stats["drc_errors"]) or int(stats["unconnected"]) or int(stats["parity_errors"]):
        raise SystemExit(1)
