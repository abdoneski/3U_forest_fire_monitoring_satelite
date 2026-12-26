# `02_obc` — On-Board Computer (v1.2, 6-Layer PC/104)

Fault-tolerant primary flight computer (Command & Data Handling, C&DH) built around **`STM32L496RGT6`** (`LQFP-64`, Cortex-M4F) with dual-redundant FRAM + NOR Flash, external hardware watchdog, isolated dual-CAN/dual-I²C backplane interfaces, and full-current upstream `INA226` monitoring.

- **CDR Gate:** **PASS** ([`gate_3_obc_review.md`](../../docs/reviews/gate_3_obc_review.md) — `0 [CRITICAL]`, `0 [MAJOR]`)
- **Generator:** [`tools/gen_obc.py`](../../tools/gen_obc.py) (also auto-exports [`systems/obc_pinout.csv`](../../systems/obc_pinout.csv))

| Isometric 3D View | Top View |
| :---: | :---: |
| ![02_obc ISO 3D](outputs/obc_iso_3d.png) | ![02_obc Top 3D](outputs/obc_top_3d.png) |

---

## Board Specifications

| Parameter | Value |
| :--- | :--- |
| Revision / Form Factor | **v1.2** · PC/104 `90.17 × 95.89 mm` (`H1` + `H2` `ESQ-126-14-G-D`) |
| Stackup | `1.600 mm` mirror-symmetric 6-layer `Isola 370HR` ENIG (`2/2/1/1/2/2 oz`) |
| Components / Unique BOM Rows | `133` placed / `117` BOM rows (`0` `?`, `0` missing MPN, `0` wet elec) |
| Routing | `263` routed connections / `404` widened segments / `0` misses |
| `kicad-cli` Checks | `ERC=0E/0W` · `DRC=0E/0W` · `unconn=0` · `parity=0E/0W` · `0` excluded |
| `CAN` Termination | `CAN1` un-terminated (mid-stack); **`CAN2` `obc:R28`** (`120 Ω` end-term) |
| Fabrication Exports | `29` Gerbers + `1` `.drl` · [`obc_schematic.pdf`](outputs/obc_schematic.pdf) · [`obc_bom.csv`](outputs/obc_bom.csv) · [`obc_pos.csv`](outputs/obc_pos.csv) |

---

## Functional Block Diagram

```mermaid
flowchart LR
    PWR["H1-19/20: 3V3_SW_OBC"] --> SHUNT["R21 (0.02R) + U7 INA226<br/>100% Core Current Shunt"]
    SHUNT -->|"3V3_OBC_CORE"| MCU["U1: STM32L496RGT6 (LQFP-64)<br/>Y1 16MHz (27pF) / Y2 32.768kHz (18pF)"]
    MCU -->|"SPI1"| NVM["U2/U3: 2x MB85RS2MTAPNF FRAM<br/>U4/U5: 2x W25Q128JVS NOR Flash"]
    MCU -->|"SPI2 / SPI3 (33R)"| SPI["SPI_PAY / SPI_COMMS / SPI_ADCS"]
    MCU --> WDT["U6: TPS3823-33DBVR<br/>External Hardware WDT"]
    MCU --> CAN["U10 SN65HVD230 (CAN1)<br/>U11 SN65HVD230 (CAN2 120R)"]
    MCU --> I2C["U12 TCA9517D (I2C_EPS)<br/>U13 TCA9517D (I2C_SENS)"]
    I2C --> EXP["U9 TCA9535DBR (0x20)<br/>U8 TMP100 Temp Sensor"]
```

---

## Circuit Subsystems & Key Components

1. **Main MCU Core & Clocks (`U1`, `Y1`, `Y2`):**
   - **`STM32L496RGT6`** (`LQFP-64`, `1024 KB` Flash, `320 KB` SRAM, hardware FPU) with matched-CL crystals: **`Y1`** `16 MHz` (`ABM8-16.000MHZ-B2-T`, `27 pF` load caps) and **`Y2`** `32.768 kHz` (`ABS07-32.768KHZ-T`, `18 pF` load caps).
   - `10 kΩ` cross-rail isolation on `RBF_SENSE_OBC` (`PC1`) and `DEPLOY_SW1..3_N` sense inputs to prevent back-powering.
2. **Post-Shunt Power Domain (`R21`, `U7`):**
   - Incoming `3V3_SW_OBC` passes exclusively through input cap `C19`, **`R21` (`0.02 Ω` `1206` shunt)**, `U7` (`INA226AIDGSR`) `IN+`, and `TP2`. Every downstream 3.3 V load (`U1..U13`, `OBC_VDDA`, pull-ups, `In4.Cu` pour) sits on **`3V3_OBC_CORE`** so `INA226` captures 100% of OBC current.
3. **Radiation-Resilient NVM & Bus Partitioning (`U2..U5`):**
   - Local `SPI1`: dual **`MB85RS2MTAPNF-G-JNERE1`** FRAM (`U2`, `U3`, `512 KB` total for dual-copy CRC32 state/timers) + dual **`W25Q128JVSIQ`** NOR Flash (`U4`, `U5`, `32 MB` total for HK & crops).
   - `SPI2` → `SPI_PAY` (`33 Ω` dampers); `SPI3` → independent `33 Ω` branches for `SPI_COMMS` & `SPI_ADCS`.
4. **External Watchdog, I/O Expander & Telemetry (`U6`, `U8`, `U9`):**
   - **`TPS3823-33DBVR` (`U6`)** external WDT (cannot be disabled in software); **`TMP100NA/250` (`U8`)** board temperature sensor; **`TCA9535DBR` (`U9`, `0x20`)** handling `DEPLOY_SW1..3_N` and subsystem reset lines (unused pins pulled down).
5. **Protected Backplane Buses (`U10..U13`):**
   - Dual **`SN65HVD230DR`** transceivers (`U10` `CAN1` mid-stack, `U11` `CAN2` w/ `R28` `120 Ω` end-term) with `SM712` bidirectional TVS.
   - Dual **`TCA9517DR`** I²C buffers (`U12` `I2C_EPS` without duplicate A-side pull-ups; `U13` `I2C_SENS` with single backplane pull-ups on `3V3_OBC_CORE`).

---

## `ngspice-47` Simulation Verification

| Deck | Result | Verified Measurements |
| :--- | :---: | :--- |
| [`sim/obc_wdt_reset.cir`](sim/obc_wdt_reset.cir) | **PASS** | `v_rst_healthy=3.3 V`, `v_rst_low=0 V`, `t_timeout=1.623 s`, `pulse_ms=166 ms` (inside `120–280 ms` `TPS3823-33` spec; `0` warnings) |

---

## Re-Verify & Outputs

- Files: [`obc.kicad_sch`](obc.kicad_sch) · [`obc.kicad_pcb`](obc.kicad_pcb) · [`obc_schematic.pdf`](outputs/obc_schematic.pdf) · [`obc_bom.csv`](outputs/obc_bom.csv) · [`obc_pos.csv`](outputs/obc_pos.csv) · [`outputs/gerbers/`](outputs/gerbers/) · [`obc_erc.json`](outputs/obc_erc.json) · [`obc_drc.json`](outputs/obc_drc.json)
- Pinmap: [`systems/obc_pinout.csv`](../../systems/obc_pinout.csv) ↔ [`firmware/include/hw_pinmap_autogen.h`](../../firmware/include/hw_pinmap_autogen.h) (`64/64` pins synced)
- Rev B `[MINOR]` notes ([`gate_3_obc_review.md`](../../docs/reviews/gate_3_obc_review.md)): tighten `obc_wdt_reset.cir` upper bound (`<= 280 ms`), optional cleanup of 7 detached `In4.Cu` slivers.
