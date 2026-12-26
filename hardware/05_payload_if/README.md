# `05_payload_if` — Wildfire Optical Payload Interface (v1.1, 6-Layer PC/104)

Nadir-end PC/104 interface board connecting the wildfire optical/thermal-IR camera module and companion compute module to the spacecraft power & dual-CAN backbone, providing **physical end-of-stack `120 Ω` terminations for both `CAN1` and `CAN2`**.

- **CDR Gate:** **PASS** ([`gate_4_electrical_cdr_review.md`](../../docs/reviews/gate_4_electrical_cdr_review.md) — `0 [CRITICAL]`, `0 [MAJOR]`)
- **Generator:** [`tools/gen_payload_if.py`](../../tools/gen_payload_if.py)

| Isometric 3D View | Top View |
| :---: | :---: |
| ![05_payload_if ISO 3D](outputs/payload_if_iso_3d.png) | ![05_payload_if Top 3D](outputs/payload_if_top_3d.png) |

---

## Board Specifications

| Parameter | Value |
| :--- | :--- |
| Revision / Form Factor | **v1.1** · PC/104 `90.17 × 95.89 mm` (`H1` + `H2` `ESQ-126-14-G-D`) |
| Stackup | `1.600 mm` mirror-symmetric 6-layer `Isola 370HR` ENIG (`2/2/1/1/2/2 oz`) |
| Components / Unique BOM Rows | `88` placed / `74` BOM rows (`0` `?`, `0` missing MPN, `0` wet elec) |
| Routing | `184` routed connections / `290` widened segments / `0` misses |
| `kicad-cli` Checks | `ERC=0E/0W` · `DRC=0E/0W` · `unconn=0` · `parity=0E/0W` · `0` excluded |
| `CAN` Terminations | **`payload_if:R23`** (`CAN1` `120 Ω`) & **`payload_if:R25`** (`CAN2` `120 Ω`) |
| Fabrication Exports | `29` Gerbers + `1` `.drl` · [`payload_if_schematic.pdf`](outputs/payload_if_schematic.pdf) · [`payload_if_bom.csv`](outputs/payload_if_bom.csv) · [`payload_if_pos.csv`](outputs/payload_if_pos.csv) |

---

## Functional Block Diagram

```mermaid
flowchart LR
    PWR["H1/H2: VBAT_SW_PAY & 5V_SW_PAY"] --> REG["U1: TPS54560BDDA + L1 SRP7050TA-6R8M<br/>+ 0.02R 5V_CAM_FILT Shunt"]
    REG --> J2["J2: CAMERA_20P (Optical/TIR)"]
    REG --> J3["J3: COMPUTE_20P (Onboard Fire AI)"]
    MCU["U2: STM32G0B1CBT6 (DS13560 AF Map)<br/>Split SPI_CAM_CS / SPI_PAY_CS + U3 WDT"] --> J2
    MCU --> J3
    MCU --> NVM["U4: W25Q128JVS NOR Flash"]
    MCU --> CAN["U5 SN65HVD230 (CAN1 R23 120R)<br/>U6 SN65HVD230 (CAN2 R25 120R)"]
    MCU --> MON["U7 TCA9517D + U8 TMP100<br/>U9/U10: 2x INA226 Shunts"]
```

---

## Circuit Subsystems & Key Components

- **Payload Power Conditioning (`U1`, `L1`, `U9`, `U10`):** **`TPS54560BDDAR`** (`U1`) synchronous buck with **`SRP7050TA-6R8M`** inductor (`L1`) and discrete **`0.02 Ω` `5V_CAM_FILT` shunt**, monitored by dual **`INA226AIDGSR`** (`U9`, `U10`).
- **Interface MCU & Local Buffer (`U2`, `U3`, `U4`):** **`STM32G0B1CBT6`** (`U2`, strictly mapped to ST `DS13560` alternate-function pins with split `SPI_CAM_CS` and `SPI_PAY_CS`), **`TPS3823-33DBVR`** (`U3`) WDT, **`W25Q128JVSIQ`** (`U4`) NOR Flash buffer, and SWD header **`J1`** (`PAY_SWD`).
- **Camera & Compute Headers (`J2`, `J3`):** Dual 2×10 (`61302021121`) headers: **`J2` (`CAMERA_20P`)** for the multispectral/thermal-IR wildfire camera and **`J3` (`COMPUTE_20P`)** for optional onboard hotspot-detection compute.
- **Dual-CAN End-of-Stack & Telemetry (`U5..U8`):** **`SN65HVD230DR`** `U5` (`CAN1`, **`R23` `120 Ω`**) and `U6` (`CAN2`, **`R25` `120 Ω`**), **`TCA9517DR`** (`U7`) I²C buffer, and **`TMP100NA/250`** (`U8`) thermal sensor.

---

## Re-Verify & Outputs

- Files: [`payload_if.kicad_sch`](payload_if.kicad_sch) · [`payload_if.kicad_pcb`](payload_if.kicad_pcb) · [`payload_if_schematic.pdf`](outputs/payload_if_schematic.pdf) · [`payload_if_bom.csv`](outputs/payload_if_bom.csv) · [`payload_if_pos.csv`](outputs/payload_if_pos.csv) · [`outputs/gerbers/`](outputs/gerbers/) · [`payload_if_erc.json`](outputs/payload_if_erc.json) · [`payload_if_drc.json`](outputs/payload_if_drc.json)
- Rev B `[MINOR]` note ([`gate_4_electrical_cdr_review.md`](../../docs/reviews/gate_4_electrical_cdr_review.md)): verify mechanical inter-board stack height clearance for `L1` (`SRP7050TA-6R8M`, `4.8–5.0 mm` height vs `H3.5` footprint label).
