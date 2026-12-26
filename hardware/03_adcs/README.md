# `03_adcs` — Attitude Determination & Control (v1.1, 6-Layer PC/104)

3-axis ADCS sensor & actuator board integrating a magnetometer, 6-DOF IMU, 4-channel photodiode sun-sensor TIA, 3× hardware-PWM magnetorquer H-bridges, and an eFuse-protected reaction wheel interface.

- **CDR Gate:** **PASS** ([`gate_4_electrical_cdr_review.md`](../../docs/reviews/gate_4_electrical_cdr_review.md) — `0 [CRITICAL]`, `0 [MAJOR]`)
- **Generator:** [`tools/gen_adcs.py`](../../tools/gen_adcs.py)

| Isometric 3D View | Top View |
| :---: | :---: |
| ![03_adcs ISO 3D](outputs/adcs_iso_3d.png) | ![03_adcs Top 3D](outputs/adcs_top_3d.png) |

---

## Board Specifications

| Parameter | Value |
| :--- | :--- |
| Revision / Form Factor | **v1.1** · PC/104 `90.17 × 95.89 mm` (`H1` + `H2` `ESQ-126-14-G-D`) |
| Stackup | `1.600 mm` mirror-symmetric 6-layer `Isola 370HR` ENIG (`2/2/1/1/2/2 oz`) |
| Components / Unique BOM Rows | `100` placed / `87` BOM rows (`0` `?`, `0` missing MPN, `0` wet elec) |
| Routing | `196` routed connections / `375` widened segments / `0` misses |
| `kicad-cli` Checks | `ERC=0E/0W` · `DRC=0E/0W` · `unconn=0` · `parity=0E/0W` · `0` excluded |
| Fabrication Exports | `29` Gerbers + `1` `.drl` · [`adcs_schematic.pdf`](outputs/adcs_schematic.pdf) · [`adcs_bom.csv`](outputs/adcs_bom.csv) · [`adcs_pos.csv`](outputs/adcs_pos.csv) |

---

## Functional Block Diagram

```mermaid
flowchart LR
    BUS["H1/H2 Stack Bus<br/>3V3/5V_SW_ADCS + CAN1/2 + I2C"] --> MCU["U1: STM32G0B1CBT6 (LQFP-48)<br/>Y1 ABM8-16MHz-D2Y-T + U2 WDT"]
    SUN["J2: SUN_PD_4CH"] --> TIA["U5: MCP6004 4-Ch TIA<br/>0.02-3.00 V (0-30 uA)"] --> MCU
    SENS["U3: LIS3MDL (3-Axis Mag)<br/>U4: BMI088 (6-DOF IMU)"] --> MCU
    MCU -->|"6x Hardware TIM PWM"| MTQ["U6..U8: 3x DRV8837 H-Bridge<br/>J3/J4/J5 MTQ X/Y/Z Coils"]
    MCU -->|"PB2 RW_FLT_N"| RW["U9: TPS259620 eFuse<br/>J6: RW_3AXIS_HDR"]
    MCU --> MON["U13/U14: 2x INA226 Shunts<br/>U10/U11 CAN + U12 TCA9517D"]
```

---

## Circuit Subsystems & Key Components

- **MCU & Clocks (`U1`, `Y1`, `U2`):** **`STM32G0B1CBT6`** (`LQFP-48`, native dual `FDCAN1` on `PD0/PD1` + `FDCAN2` on `PB5/PB6`), industrial `-40/+85 °C` crystal **`ABM8-16.000MHZ-D2Y-T`** (`Y1`), **`TPS3823-33DBVR`** (`U2`) external WDT, SWD header **`J1`** (`ADCS_SWD`).
- **Attitude Sensors (`U3`, `U4`, `U5`, `J2`):**
  - **`LIS3MDLTR` (`U3`):** 3-axis magnetometer placed isolated from high-current MTQ return paths.
  - **`BMI088` (`U4`):** 6-DOF industrial accelerometer + gyroscope.
  - **`MCP6004-I/ST` (`U5`):** Quad rail-to-rail op-amp transimpedance amplifier conditioning 4 coarse sun-sensor photodiode channels on **`J2` (`SUN_PD_4CH`)**.
- **Actuators (`U6..U9`, `J3..J6`):**
  - **`3× DRV8837DSGR` (`U6..U8`):** H-bridge drivers for X/Y/Z magnetorquer coils (`J3..J5`), wired to **6 native hardware TIM PWM pins** (`TIM3_CH1..4`, `TIM2_CH1..2`) for B-dot detumbling and momentum dumping.
  - **`TPS259620DDAR` (`U9`):** eFuse protecting 3-axis reaction wheel header **`J6` (`RW_3AXIS_HDR`)** with fault feedback `RW_FLT_N` on `PB2`.
- **Backplane & Power Monitoring (`U10..U14`):** Dual **`SN65HVD230DR`** (`U10`, `U11`, un-terminated mid-stack), **`TCA9517DR`** (`U12`) I²C buffer, and **`2× INA226AIDGSR`** (`U13`, `U14`) current monitors.

---

## `ngspice-47` Simulation Verification

| Deck | Result | Verified Measurements |
| :--- | :---: | :--- |
| [`sim/adcs_sunsensor_tia.cir`](sim/adcs_sunsensor_tia.cir) | **PASS** | `1.00 MHz` GBW model: `0.02 V` (`0 µA`), `1.002 V` (`10 µA`), `2.500 V` (`25 µA`), `3.000 V` (`30 µA`), **`0%` overshoot** |

---

## Re-Verify & Outputs

- Files: [`adcs.kicad_sch`](adcs.kicad_sch) · [`adcs.kicad_pcb`](adcs.kicad_pcb) · [`adcs_schematic.pdf`](outputs/adcs_schematic.pdf) · [`adcs_bom.csv`](outputs/adcs_bom.csv) · [`adcs_pos.csv`](outputs/adcs_pos.csv) · [`outputs/gerbers/`](outputs/gerbers/) · [`adcs_erc.json`](outputs/adcs_erc.json) · [`adcs_drc.json`](outputs/adcs_drc.json)
