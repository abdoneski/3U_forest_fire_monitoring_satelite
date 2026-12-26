#!/usr/bin/env python3
"""Generate hardware/02_obc (3U CubeSat On-Board Computer) KiCad 10 package.

100% `systems/stack_pinout.csv` ICD coverage for OBC:
- STM32L496RGT6 (LQFP-64) official pinout + 16 MHz HSE & 32.768 kHz LSE crystals
- Shared local SPI1 for 2x MB85RS2MTAPNF FRAM (512KB) + 2x W25Q128JVS NOR Flash (32MB)
- SPI2 -> SPI_PAY (33R series isolation); SPI3 -> SPI_COMMS + SPI_ADCS (independent 33R branches)
- TCA9535DBR (0x20 on I2C_SENS_LOC) for DEPLOY_SW1..3_N, COMMS_RST_N, ADCS_RST_N, PAY_RST_N
- Native ADC/EXTI pins for THERM_PAY_BAY (PC2), EPS_ALERT_N (PC3), PPS_SYNC (PB1), EXT_IO_INT_N (PD2)
- Dual CAN (CAN1 mid-stack un-terminated; CAN2 end-of-stack WITH 120R termination)
- Dual TCA9517D I2C buffers (single backplane 3.3k pull-ups per ICD)
- TPS3823-33DBVR local WDT, INA226 core monitor, TMP100 board temp sensor
- Auto-exports `systems/obc_pinout.csv` directly from OBC_PIN_TABLE.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_builder import BoardSpec, Component, build_board

REPO_ROOT = Path(__file__).resolve().parent.parent
OBC_PINOUT_CSV = REPO_ROOT / "systems" / "obc_pinout.csv"


class AutoRef:
    def __init__(self) -> None:
        self._cnt: Dict[str, int] = {}

    def next(self, prefix: str) -> str:
        n = self._cnt.get(prefix, 0) + 1
        self._cnt[prefix] = n
        return f"{prefix}{n}"


# (mcu_pin, port_pin, function, net_name, stack_connector_pin, direction)
OBC_PIN_TABLE: List[Tuple[str, str, str, str, str, str]] = [
    ("1", "VBAT", "PWR_VBAT", "3V3_OBC_CORE", "H1-19/20(SHUNT)", "IN"),
    ("2", "PC13", "GPIO_OUT_EPS_WDT", "OBC_WDT_KICK", "H1-37", "OUT"),
    ("3", "PC14", "OSC32_IN", "OBC_LSE_IN", "LOCAL", "IN"),
    ("4", "PC15", "OSC32_OUT", "OBC_LSE_OUT", "LOCAL", "OUT"),
    ("5", "PH0", "OSC_IN_16M", "OBC_HSE_IN", "LOCAL", "IN"),
    ("6", "PH1", "OSC_OUT_16M", "OBC_HSE_OUT", "LOCAL", "OUT"),
    ("7", "NRST", "SYS_NRST", "OBC_NRST", "LOCAL", "IN"),
    ("8", "PC0", "GPIO_OUT_LOC_WDT", "LOCAL_WDT_KICK", "LOCAL", "OUT"),
    ("9", "PC1", "GPIO_IN_RBF", "RBF_SENSE_OBC", "H1-39(10k)", "IN"),
    ("10", "PC2", "ADC123_IN3_THERM", "THERM_PAY_BAY", "H2-44", "IN"),
    ("11", "PC3", "GPIO_EXTI3_EPS_ALT", "EPS_ALERT_N", "H2-41", "IN"),
    ("12", "VSSA", "PWR_VSSA", "GND", "H1-25/26", "GND"),
    ("13", "VDDA", "PWR_VDDA", "OBC_VDDA", "LOCAL", "IN"),
    ("14", "PA0", "UART4_TX_PAY", "UART_PAY_TX_I", "H2-17(100R)", "OUT"),
    ("15", "PA1", "UART4_RX_PAY", "UART_PAY_RX_I", "H2-18(100R)", "IN"),
    ("16", "PA2", "USART2_TX_COMMS", "UART_COMMS_TX_I", "H2-11(100R)", "OUT"),
    ("17", "PA3", "USART2_RX_COMMS", "UART_COMMS_RX_I", "H2-12(100R)", "IN"),
    ("18", "VSS", "PWR_VSS", "GND", "H1-25/26", "GND"),
    ("19", "VDD", "PWR_VDD", "3V3_OBC_CORE", "H1-19/20(SHUNT)", "IN"),
    ("20", "PA4", "SPI1_CS_FRAM1", "FRAM1_CS", "LOCAL", "OUT"),
    ("21", "PA5", "SPI1_SCK_NVM", "INT_SPI1_SCK", "LOCAL", "OUT"),
    ("22", "PA6", "SPI1_MISO_NVM", "INT_SPI1_MISO", "LOCAL", "IN"),
    ("23", "PA7", "SPI1_MOSI_NVM", "INT_SPI1_MOSI", "LOCAL", "OUT"),
    ("24", "PC4", "USART3_TX_ADCS", "UART_ADCS_TX_I", "H2-13(100R)", "OUT"),
    ("25", "PC5", "USART3_RX_ADCS", "UART_ADCS_RX_I", "H2-14(100R)", "IN"),
    ("26", "PB0", "SPI1_CS_FRAM2", "FRAM2_CS", "LOCAL", "OUT"),
    ("27", "PB1", "TIM3_CH4_PPS", "PPS_SYNC", "H2-22", "IN"),
    ("28", "PB2", "GPIO_OUT_BURN_ANT", "BURN_ANT_EN", "H1-43", "OUT"),
    ("29", "PB10", "I2C2_SCL_SENS", "I2C_SENS_LOC_SCL", "H1-34(TCA9517D)", "OD"),
    ("30", "PB11", "I2C2_SDA_SENS", "I2C_SENS_LOC_SDA", "H1-33(TCA9517D)", "OD"),
    ("31", "VSS", "PWR_VSS", "GND", "H1-35/36", "GND"),
    ("32", "VDD", "PWR_VDD", "3V3_OBC_CORE", "H1-19/20(SHUNT)", "IN"),
    ("33", "PB12", "SPI1_CS_FLASH1", "FLASH1_CS", "LOCAL", "OUT"),
    ("34", "PB13", "SPI2_SCK_PAY", "SPI_PAY_SCK_I", "H2-7(33R)", "OUT"),
    ("35", "PB14", "SPI2_MISO_PAY", "SPI_PAY_MISO_I", "H2-9(33R)", "IN"),
    ("36", "PB15", "SPI2_MOSI_PAY", "SPI_PAY_MOSI_I", "H2-8(33R)", "OUT"),
    ("37", "PC6", "SPI1_CS_FLASH2", "FLASH2_CS", "LOCAL", "OUT"),
    ("38", "PC7", "GPIO_OUT_BURN_SOL", "BURN_SOL_EN", "H1-44", "OUT"),
    ("39", "PC8", "GPIO_OUT_PAY_EN", "PAY_EN_CMD", "H1-47", "OUT"),
    ("40", "PC9", "SPI3_CS_ADCS", "SPI_ADCS_CS_I", "H2-28(33R)", "OUT"),
    ("41", "PA8", "SPI2_CS_PAY", "SPI_PAY_CS_I", "H2-10(33R)", "OUT"),
    ("42", "PA9", "USART1_TX_DBG", "UART_DBG_TX_I", "H2-19(100R)", "OUT"),
    ("43", "PA10", "USART1_RX_DBG", "UART_DBG_RX_I", "H2-20(100R)", "IN"),
    ("44", "PA11", "CAN1_RX", "OBC_CAN1_RX", "H1-27/28(SN65HVD230)", "IN"),
    ("45", "PA12", "CAN1_TX", "OBC_CAN1_TX", "H1-27/28(SN65HVD230)", "OUT"),
    ("46", "PA13", "SYS_SWDIO", "SWD_OBC_SWDIO", "H2-31", "BIDIR"),
    ("47", "VSS", "PWR_VSS", "GND", "H1-45/46", "GND"),
    ("48", "VDDUSB", "PWR_VDDUSB", "3V3_OBC_CORE", "H1-19/20(SHUNT)", "IN"),
    ("49", "PA14", "SYS_SWCLK", "SWD_OBC_SWCLK", "H2-32", "IN"),
    ("50", "PA15", "SPI3_CS_COMMS", "SPI_COMMS_CS_I", "H2-6(33R)", "OUT"),
    ("51", "PC10", "SPI3_SCK_BUS", "SPI3_SCK_I", "H2-3/25(33R)", "OUT"),
    ("52", "PC11", "SPI3_MISO_BUS", "SPI3_MISO_I", "H2-5/27(33R)", "IN"),
    ("53", "PC12", "SPI3_MOSI_BUS", "SPI3_MOSI_I", "H2-4/26(33R)", "OUT"),
    ("54", "PD2", "GPIO_EXTI2_IOEXP", "EXT_IO_INT_N", "LOCAL(TCA9535)", "IN"),
    ("55", "PB3", "GPIO_IN_PAY_IRQ", "PAY_IRQ", "H2-21", "IN"),
    ("56", "PB4", "GPIO_IN_ADCS_IRQ", "ADCS_IRQ", "H2-23", "IN"),
    ("57", "PB5", "CAN2_RX", "OBC_CAN2_RX", "H1-29/30(SN65HVD230)", "IN"),
    ("58", "PB6", "CAN2_TX", "OBC_CAN2_TX", "H1-29/30(SN65HVD230)", "OUT"),
    ("59", "PB7", "GPIO_IN_COMMS_IRQ", "COMMS_IRQ", "H2-24", "IN"),
    ("60", "PH3", "BOOT0", "OBC_BOOT0", "LOCAL", "IN"),
    ("61", "PB8", "I2C1_SCL_EPS", "I2C_EPS_LOC_SCL", "H1-32(TCA9517D)", "OD"),
    ("62", "PB9", "I2C1_SDA_EPS", "I2C_EPS_LOC_SDA", "H1-31(TCA9517D)", "OD"),
    ("63", "VSS", "PWR_VSS", "GND", "H1-51/52", "GND"),
    ("64", "VDD", "PWR_VDD", "3V3_OBC_CORE", "H1-19/20(SHUNT)", "IN"),
]


def export_obc_pinout_csv() -> None:
    OBC_PINOUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OBC_PINOUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["mcu_pin", "port_pin", "function", "net_name", "stack_connector_pin", "direction"])
        w.writerows(OBC_PIN_TABLE)


def make_obc_spec() -> BoardSpec:
    export_obc_pinout_csv()
    ar = AutoRef()
    spec = BoardSpec(
        name="obc",
        title="3U Wildfire CubeSat - On-Board Computer (OBC)",
        rev="1.2",
        out_dir=REPO_ROOT / "hardware" / "02_obc",
        is_pc104=True,
        copper_layers=6,
        in1_net="GND",
        in2_net="3V3_OBC_CORE",
        power_nets={"3V3_AO", "3V3_SW_OBC", "3V3_OBC_CORE", "OBC_VDDA"},
        pcb_zones={
            "MCU_CORE": (24.0, 26.0, 66.0, 66.0),
            "MEMORY_NVRAM": (2.5, 22.0, 23.5, 65.0),
            "BUS_INTERFACES": (2.5, 66.5, 87.5, 91.5),
            "SUPERVISOR_MON": (66.5, 22.0, 87.5, 65.0),
            "ISOLATION_SERIES": (2.5, 22.0, 87.5, 65.0),
            "TEST_POINTS": (2.5, 66.0, 87.5, 91.5),
        },
        silk_notes=[
            (45.085, 2.5, "OBC v1.2 | STM32L496RG | 512KB FRAM | 32MB NOR", 0.85),
            (45.085, 93.5, "6L ISOLA 370HR ENIG | CAN2-TERM | TCA9535 + I2C BUF", 0.85),
        ],
    )

    used_stack_nets = {
        "3V3_AO", "3V3_SW_OBC", "GND",
        "CAN1_H", "CAN1_L", "CAN2_H", "CAN2_L",
        "I2C_EPS_SDA", "I2C_EPS_SCL", "I2C_SENS_SDA", "I2C_SENS_SCL",
        "OBC_WDT_KICK", "EPS_RST_OBC_N", "RBF_SENSE_N",
        "DEPLOY_SW1_N", "DEPLOY_SW2_N", "DEPLOY_SW3_N",
        "BURN_ANT_EN", "BURN_SOL_EN", "PAY_EN_CMD",
        "COMMS_RST_N", "ADCS_RST_N", "PAY_RST_N",
        "SPI_COMMS_SCK", "SPI_COMMS_MOSI", "SPI_COMMS_MISO", "SPI_COMMS_CS",
        "SPI_PAY_SCK", "SPI_PAY_MOSI", "SPI_PAY_MISO", "SPI_PAY_CS",
        "SPI_ADCS_SCK", "SPI_ADCS_MOSI", "SPI_ADCS_MISO", "SPI_ADCS_CS",
        "UART_COMMS_TX", "UART_COMMS_RX", "UART_ADCS_TX", "UART_ADCS_RX",
        "UART_PAY_TX", "UART_PAY_RX", "UART_DBG_TX", "UART_DBG_RX",
        "PAY_IRQ", "PPS_SYNC", "ADCS_IRQ", "COMMS_IRQ",
        "EPS_ALERT_N", "THERM_PAY_BAY",
        "SWD_OBC_SWDIO", "SWD_OBC_SWCLK",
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

    # 1. PRIMARY OBC MCU (STM32L496RGTx, LQFP-64) + CRYSTALS
    spec.add(Component(
        ref=ar.next("U"), value="STM32L496RGT6", lib_symbol="MCU_ST_STM32L4:STM32L496RGTx",
        group="MCU_CORE", pins={row[0]: row[3] for row in OBC_PIN_TABLE},
        mpn="STM32L496RGT6", temp_grade="-40C to +85C",
        description="Primary OBC MCU (ARM Cortex-M4F, 1MB Flash, 320KB RAM, dual CAN)",
    ))
    for _ in range(4):
        add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "MCU_CORE", desc="MCU VDD bypass")
    add_c("4.7uF_16V_X7R", "3V3_OBC_CORE", "GND", "MCU_CORE", "Capacitor_SMD:C_0805_2012Metric", "MCU bulk cap")
    spec.add(Component(
        ref=ar.next("L"), value="FB_600R_100MHz", footprint="Inductor_SMD:L_0603_1608Metric",
        group="MCU_CORE", pins={"1": "3V3_OBC_CORE", "2": "OBC_VDDA"}, mpn="BLM18AG601SN1D",
        description="VDDA analog noise filter ferrite bead",
    ))
    add_c("100nF_25V_X7R", "OBC_VDDA", "GND", "MCU_CORE", desc="VDDA HF bypass")
    add_c("1uF_16V_X7R", "OBC_VDDA", "GND", "MCU_CORE", desc="VDDA bulk bypass")
    add_r("100k", "OBC_BOOT0", "GND", "MCU_CORE", desc="BOOT0 safe Flash-boot pull-down")
    add_r("100k", "SWD_OBC_SWCLK", "GND", "MCU_CORE", desc="SWCLK noise pull-down")
    add_r("10k_1pct", "3V3_OBC_CORE", "OBC_NRST", "MCU_CORE", desc="NRST pull-up")
    add_c("100nF_25V_X7R", "OBC_NRST", "GND", "MCU_CORE", desc="NRST glitch filter")
    add_c("100nF_25V_X7R", "THERM_PAY_BAY", "GND", "MCU_CORE", desc="Payload thermistor ADC filter")
    add_r("10k_1pct", "3V3_OBC_CORE", "EPS_ALERT_N", "MCU_CORE", desc="EPS_ALERT_N pull-up")
    add_r("100k", "PPS_SYNC", "GND", "MCU_CORE", desc="PPS_SYNC pull-down")

    # Crystal load caps matched to datasheet CL: ABM8 (CL=18pF -> 27pF), ABS07 (CL=12.5pF -> 18pF)
    spec.add(Component(
        ref=ar.next("Y"), value="16MHz_HSE", footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        group="MCU_CORE", pins={"1": "OBC_HSE_IN", "2": "GND", "3": "OBC_HSE_OUT", "4": "GND"},
        mpn="ABM8-16.000MHZ-B2-T", temp_grade="-40C to +85C", description="16 MHz HSE crystal (CL=18pF)",
    ))
    add_c("27pF_50V_C0G", "OBC_HSE_IN", "GND", "MCU_CORE", desc="HSE load cap 1 (CL=18pF matched)")
    add_c("27pF_50V_C0G", "OBC_HSE_OUT", "GND", "MCU_CORE", desc="HSE load cap 2 (CL=18pF matched)")
    spec.add(Component(
        ref=ar.next("Y"), value="32.768kHz_LSE", footprint="Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm",
        group="MCU_CORE", pins={"1": "OBC_LSE_IN", "2": "OBC_LSE_OUT"},
        mpn="ABS07-32.768KHZ-T", temp_grade="-40C to +85C", description="32.768 kHz RTC crystal (CL=12.5pF)",
    ))
    add_c("18pF_50V_C0G", "OBC_LSE_IN", "GND", "MCU_CORE", desc="LSE load cap 1 (CL=12.5pF matched)")
    add_c("18pF_50V_C0G", "OBC_LSE_OUT", "GND", "MCU_CORE", desc="LSE load cap 2 (CL=12.5pF matched)")

    # 2. REDUNDANT SPI1 MEMORY: 2x MB85RS2MTAPNF FRAM (512KB) + 2x W25Q128JVS NOR FLASH (32MB)
    # Series 33R on each FRAM SO pin isolates KiCad's `output`-typed SO pins cleanly & protects against bus contention.
    for i, cs_net in enumerate(["FRAM1_CS", "FRAM2_CS"], start=1):
        so_net = f"FRAM{i}_SO"
        spec.add(Component(
            ref=ar.next("U"), value="MB85RS2MTAPNF", lib_symbol="Memory_NVRAM:MB85RS2MTAPNF",
            footprint="Package_SO:JEITA_SOIC-8_3.9x4.9mm_P1.27mm", group="MEMORY_NVRAM",
            pins={
                "1": cs_net, "2": so_net, "3": f"FRAM{i}_WP", "4": "GND",
                "5": "INT_SPI1_MOSI", "6": "INT_SPI1_SCK", "7": f"FRAM{i}_HOLD", "8": "3V3_OBC_CORE",
            },
            mpn="MB85RS2MTAPNF-G-JNERE1", temp_grade="-40C to +85C",
            description=f"SPI FRAM #{i} (256KB rad-tolerant state store)",
        ))
        add_r("33R_1pct", so_net, "INT_SPI1_MISO", "MEMORY_NVRAM", desc=f"FRAM{i} SO contention damper")
        add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "MEMORY_NVRAM", desc=f"FRAM{i} bypass")
        add_r("10k_1pct", "3V3_OBC_CORE", cs_net, "MEMORY_NVRAM", desc=f"FRAM{i} CS pull-up")
        add_r("10k_1pct", "3V3_OBC_CORE", f"FRAM{i}_WP", "MEMORY_NVRAM", desc=f"FRAM{i} WP pull-up")
        add_r("10k_1pct", "3V3_OBC_CORE", f"FRAM{i}_HOLD", "MEMORY_NVRAM", desc=f"FRAM{i} HOLD pull-up")

    for i, cs_net in enumerate(["FLASH1_CS", "FLASH2_CS"], start=1):
        spec.add(Component(
            ref=ar.next("U"), value="W25Q128JVS", lib_symbol="Memory_Flash:W25Q128JVS",
            group="MEMORY_NVRAM",
            pins={
                "1": cs_net, "2": "INT_SPI1_MISO", "3": f"FL{i}_WP", "4": "GND",
                "5": "INT_SPI1_MOSI", "6": "INT_SPI1_SCK", "7": f"FL{i}_HOLD", "8": "3V3_OBC_CORE",
            },
            mpn="W25Q128JVSIQ", temp_grade="-40C to +85C",
            description=f"Redundant 16MB NOR Flash #{i} (telemetry/firmware image)",
        ))
        add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "MEMORY_NVRAM", desc=f"Flash{i} bypass")
        add_r("10k_1pct", "3V3_OBC_CORE", cs_net, "MEMORY_NVRAM", desc=f"Flash{i} CS pull-up")
        add_r("10k_1pct", "3V3_OBC_CORE", f"FL{i}_WP", "MEMORY_NVRAM", desc=f"Flash{i} WP pull-up")
        add_r("10k_1pct", "3V3_OBC_CORE", f"FL{i}_HOLD", "MEMORY_NVRAM", desc=f"Flash{i} HOLD pull-up")

    # 3. LOCAL SUPERVISOR WDT, INA226 (100% current flows through R_shunt!), TMP100, TCA9535DBR (0x20)
    spec.add(Component(
        ref=ar.next("U"), value="TPS3823-33DBVR", lib_symbol="Power_Supervisor:TPS3823-xxDBV",
        group="SUPERVISOR_MON",
        pins={"1": "OBC_NRST", "2": "GND", "3": "EPS_RST_OBC_N", "4": "LOCAL_WDT_KICK", "5": "3V3_OBC_CORE"},
        mpn="TPS3823-33DBVR", temp_grade="-40C to +85C", description="Local OBC hardware WDT (1.6s)",
    ))
    add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "SUPERVISOR_MON", desc="WDT bypass")
    add_r("10k_1pct", "3V3_OBC_CORE", "EPS_RST_OBC_N", "SUPERVISOR_MON", desc="Open-drain EPS_RST_OBC_N pull-up")

    add_c("10uF_16V_X7R", "3V3_SW_OBC", "GND", "SUPERVISOR_MON", "Capacitor_SMD:C_0805_2012Metric", "3V3_SW_OBC input cap")
    add_r("0.02R_1206", "3V3_SW_OBC", "3V3_OBC_CORE", "SUPERVISOR_MON", "Resistor_SMD:R_1206_3216Metric", "OBC INA226 shunt (all loads on 3V3_OBC_CORE)")
    spec.add(Component(
        ref=ar.next("U"), value="INA226", lib_symbol="Sensor_Energy:INA226",
        group="SUPERVISOR_MON",
        pins={
            "1": "GND", "2": "GND", "3": "OBC_INA_ALT", "4": "I2C_SENS_LOC_SDA", "5": "I2C_SENS_LOC_SCL",
            "6": "3V3_OBC_CORE", "7": "GND", "8": "3V3_OBC_CORE", "9": "3V3_OBC_CORE", "10": "3V3_SW_OBC",
        },
        mpn="INA226AIDGSR", temp_grade="-40C to +125C", description="OBC core rail power monitor (0x40)",
    ))
    add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "SUPERVISOR_MON", desc="INA226 bypass")
    add_r("10k_1pct", "3V3_OBC_CORE", "OBC_INA_ALT", "SUPERVISOR_MON", desc="INA226 alert pull-up")

    spec.add(Component(
        ref=ar.next("U"), value="TMP100", lib_symbol="Sensor_Temperature:TMP100",
        group="SUPERVISOR_MON",
        pins={"1": "I2C_SENS_LOC_SCL", "2": "GND", "3": "GND", "4": "3V3_OBC_CORE", "5": "GND", "6": "I2C_SENS_LOC_SDA"},
        mpn="TMP100NA/250", temp_grade="-55C to +125C", description="OBC board temperature sensor (0x48)",
    ))
    add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "SUPERVISOR_MON", desc="TMP100 bypass")

    spec.add(Component(
        ref=ar.next("U"), value="TCA9535DBR", lib_symbol="Interface_Expansion:TCA9535DBR",
        group="SUPERVISOR_MON",
        pins={
            "1": "EXT_IO_INT_N", "2": "GND", "3": "GND",
            "4": "DEPLOY_SW1_OBC", "5": "DEPLOY_SW2_OBC", "6": "DEPLOY_SW3_OBC",
            "7": "COMMS_RST_N", "8": "ADCS_RST_N", "9": "PAY_RST_N",
            "10": "EXP_UNUSED_A", "11": "EXP_UNUSED_A", "12": "GND",
            "13": "EXP_UNUSED_B", "14": "EXP_UNUSED_B", "15": "EXP_UNUSED_B", "16": "EXP_UNUSED_B",
            "17": "EXP_UNUSED_B", "18": "EXP_UNUSED_B", "19": "EXP_UNUSED_B", "20": "EXP_UNUSED_B",
            "21": "GND", "22": "I2C_SENS_LOC_SCL", "23": "I2C_SENS_LOC_SDA", "24": "3V3_OBC_CORE",
        },
        mpn="TCA9535DBR", temp_grade="-40C to +85C",
        description="16-bit I2C GPIO expander (0x20): deploy sense + subsystem resets",
    ))
    add_r("100k", "EXP_UNUSED_A", "GND", "SUPERVISOR_MON", desc="Pull-down unused P06/P07")
    add_r("100k", "EXP_UNUSED_B", "GND", "SUPERVISOR_MON", desc="Pull-down unused P10..P17")
    add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "SUPERVISOR_MON", desc="TCA9535 bypass")
    add_r("10k_1pct", "3V3_OBC_CORE", "EXT_IO_INT_N", "SUPERVISOR_MON", desc="TCA9535 INT_N pull-up")

    # 4. DUAL CAN (CAN1 MID-STACK NO TERM; CAN2 120R END-OF-STACK) + DUAL TCA9517D
    for idx, (tx, rx, ch, cl, term) in enumerate([
        ("OBC_CAN1_TX", "OBC_CAN1_RX", "CAN1_H", "CAN1_L", False),
        ("OBC_CAN2_TX", "OBC_CAN2_RX", "CAN2_H", "CAN2_L", True),
    ], start=1):
        spec.add(Component(
            ref=ar.next("U"), value="SN65HVD230", lib_symbol="Interface_CAN_LIN:SN65HVD230",
            group="BUS_INTERFACES",
            pins={"1": tx, "2": "GND", "3": "3V3_OBC_CORE", "4": rx, "5": "", "6": cl, "7": ch, "8": f"CAN{idx}_RS"},
            mpn="SN65HVD230DR", temp_grade="-40C to +85C",
            description=f"CAN{idx} transceiver ({'120R terminated end-of-stack' if term else 'mid-stack un-terminated'})",
        ))
        add_r("10k_1pct", f"CAN{idx}_RS", "GND", "BUS_INTERFACES", desc=f"CAN{idx} slope control")
        add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "BUS_INTERFACES", desc=f"CAN{idx} bypass")
        spec.add(Component(
            ref=ar.next("D"), value="SM712", lib_symbol="Diode:SM712_SOT23",
            footprint="Package_TO_SOT_SMD:SOT-23", group="BUS_INTERFACES",
            pins={"1": ch, "2": cl, "3": "GND"},
            mpn="SM712-02HTG", temp_grade="-55C to +150C",
            description=f"Asymmetric -7/+12V bidirectional CAN{idx} ESD TVS",
        ))
        if term:
            add_r("120R_1pct", ch, cl, "BUS_INTERFACES", desc=f"CAN{idx} end-of-stack 120 ohm termination")

    # I2C_EPS A-side pull-ups live solely on EPS (always-on 3V3_AO); no duplicate pull-ups here!
    spec.add(Component(
        ref=ar.next("U"), value="TCA9517D", lib_symbol="Logic_LevelTranslator:TCA9517D",
        group="BUS_INTERFACES",
        pins={
            "1": "3V3_AO", "2": "I2C_EPS_SCL", "3": "I2C_EPS_SDA", "4": "GND",
            "5": "3V3_OBC_CORE", "6": "I2C_EPS_LOC_SDA", "7": "I2C_EPS_LOC_SCL", "8": "3V3_OBC_CORE",
        },
        mpn="TCA9517DR", temp_grade="-40C to +85C", description="I2C_EPS buffer (no back-powering)",
    ))
    add_c("100nF_25V_X7R", "3V3_AO", "GND", "BUS_INTERFACES", desc="I2C_EPS buf VCCA bypass")
    add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "BUS_INTERFACES", desc="I2C_EPS buf VCCB bypass")
    add_r("3.3k_1pct", "3V3_OBC_CORE", "I2C_EPS_LOC_SDA", "BUS_INTERFACES", desc="Local I2C1 SDA pull-up")
    add_r("3.3k_1pct", "3V3_OBC_CORE", "I2C_EPS_LOC_SCL", "BUS_INTERFACES", desc="Local I2C1 SCL pull-up")

    spec.add(Component(
        ref=ar.next("U"), value="TCA9517D", lib_symbol="Logic_LevelTranslator:TCA9517D",
        group="BUS_INTERFACES",
        pins={
            "1": "3V3_OBC_CORE", "2": "I2C_SENS_SCL", "3": "I2C_SENS_SDA", "4": "GND",
            "5": "3V3_OBC_CORE", "6": "I2C_SENS_LOC_SDA", "7": "I2C_SENS_LOC_SCL", "8": "3V3_OBC_CORE",
        },
        mpn="TCA9517DR", temp_grade="-40C to +85C", description="I2C_SENS buffer",
    ))
    add_c("100nF_25V_X7R", "3V3_OBC_CORE", "GND", "BUS_INTERFACES", desc="I2C_SENS buf bypass")
    add_r("3.3k_1pct", "3V3_OBC_CORE", "I2C_SENS_SDA", "BUS_INTERFACES", desc="Single backplane I2C_SENS SDA pull-up")
    add_r("3.3k_1pct", "3V3_OBC_CORE", "I2C_SENS_SCL", "BUS_INTERFACES", desc="Single backplane I2C_SENS SCL pull-up")
    add_r("3.3k_1pct", "3V3_OBC_CORE", "I2C_SENS_LOC_SDA", "BUS_INTERFACES", desc="Local I2C2 SDA pull-up")
    add_r("3.3k_1pct", "3V3_OBC_CORE", "I2C_SENS_LOC_SCL", "BUS_INTERFACES", desc="Local I2C2 SCL pull-up")

    # 5. SERIES BACK-POWER ISOLATION (33R SPI / 100R UART / 10k 3V3_AO sense) + SAFE PULLS
    for n_ext, n_loc in [
        ("RBF_SENSE_N", "RBF_SENSE_OBC"),
        ("DEPLOY_SW1_N", "DEPLOY_SW1_OBC"),
        ("DEPLOY_SW2_N", "DEPLOY_SW2_OBC"),
        ("DEPLOY_SW3_N", "DEPLOY_SW3_OBC"),
    ]:
        add_r("10k_1pct", n_ext, n_loc, "ISOLATION_SERIES", desc=f"Cross-rail isolation from 3V3_AO {n_ext}")
    for n_mcu, n_stk in [
        ("SPI3_SCK_I", "SPI_COMMS_SCK"), ("SPI3_MOSI_I", "SPI_COMMS_MOSI"),
        ("SPI3_MISO_I", "SPI_COMMS_MISO"), ("SPI_COMMS_CS_I", "SPI_COMMS_CS"),
        ("SPI3_SCK_I", "SPI_ADCS_SCK"), ("SPI3_MOSI_I", "SPI_ADCS_MOSI"),
        ("SPI3_MISO_I", "SPI_ADCS_MISO"), ("SPI_ADCS_CS_I", "SPI_ADCS_CS"),
        ("SPI_PAY_SCK_I", "SPI_PAY_SCK"), ("SPI_PAY_MOSI_I", "SPI_PAY_MOSI"),
        ("SPI_PAY_MISO_I", "SPI_PAY_MISO"), ("SPI_PAY_CS_I", "SPI_PAY_CS"),
    ]:
        add_r("33R_1pct", n_mcu, n_stk, "ISOLATION_SERIES", desc=f"SPI source damper/isolation {n_stk}")
    for n_mcu, n_stk in [
        ("UART_COMMS_TX_I", "UART_COMMS_TX"), ("UART_COMMS_RX_I", "UART_COMMS_RX"),
        ("UART_ADCS_TX_I", "UART_ADCS_TX"), ("UART_ADCS_RX_I", "UART_ADCS_RX"),
        ("UART_PAY_TX_I", "UART_PAY_TX"), ("UART_PAY_RX_I", "UART_PAY_RX"),
        ("UART_DBG_TX_I", "UART_DBG_TX"), ("UART_DBG_RX_I", "UART_DBG_RX"),
    ]:
        add_r("100R_1pct", n_mcu, n_stk, "ISOLATION_SERIES", desc=f"UART isolation {n_stk}")
    for net in ("SPI_COMMS_CS", "SPI_ADCS_CS", "SPI_PAY_CS", "COMMS_RST_N", "ADCS_RST_N", "PAY_RST_N"):
        add_r("10k_1pct", "3V3_OBC_CORE", net, "ISOLATION_SERIES", desc=f"Safe pull-up on {net}")
    for net in ("PAY_IRQ", "ADCS_IRQ", "COMMS_IRQ", "BURN_ANT_EN", "BURN_SOL_EN", "PAY_EN_CMD"):
        add_r("100k", net, "GND", "ISOLATION_SERIES", desc=f"Safe pull-down on {net}")

    # 6. FLATSAT TEST POINTS
    for net in (
        "3V3_AO", "3V3_SW_OBC", "3V3_OBC_CORE", "OBC_VDDA", "GND",
        "CAN1_H", "CAN1_L", "CAN2_H", "CAN2_L", "OBC_WDT_KICK", "EPS_RST_OBC_N", "OBC_NRST",
    ):
        spec.add(Component(
            ref=ar.next("TP"), value=net, footprint="TestPoint:TestPoint_Pad_D1.0mm",
            group="TEST_POINTS", pins={"1": net}, in_bom=False, on_board=True,
            description=f"Flatsat test point: {net}", mpn="TP_1MM",
        ))

    for c in spec.components:
        if c.group in ("ISOLATION_SERIES", "TEST_POINTS"):
            c.pcb_layer = "B.Cu"

    return spec


if __name__ == "__main__":
    stats = build_board(make_obc_spec())
    if int(stats["erc_errors"]) or int(stats["drc_errors"]) or int(stats["unconnected"]) or int(stats["parity_errors"]):
        raise SystemExit(1)
