# `01_eps` — Electrical Power System (v2.1, 6-Layer PC/104)

Primary power generation, storage, safety-inhibit, thermal protection, bus regulation, Latching Current Limiter (LCL), telemetry, and watchdog supervisor board for the 3U Wildfire-Monitoring CubeSat.

- **CDR Gate:** **PASS** ([`gate_2_eps_review.md`](../../docs/reviews/gate_2_eps_review.md) — `0 [CRITICAL]`, `0 [MAJOR]`)
- **Generator:** [`tools/gen_eps.py`](../../tools/gen_eps.py) · **Shared Rules:** [`FAB_NOTES.md`](../FAB_NOTES.md)

| Isometric 3D View | Top View |
| :---: | :---: |
| ![01_eps ISO 3D](outputs/eps_iso_3d.png) | ![01_eps Top 3D](outputs/eps_top_3d.png) |

---

## Board Specifications

| Parameter | Value |
| :--- | :--- |
| Revision / Form Factor | **v2.1** · PC/104 `90.17 × 95.89 mm` (`H1` + `H2` `ESQ-126-14-G-D`) |
| Stackup | `1.600 mm` mirror-symmetric 6-layer `Isola 370HR` ENIG (`2/2/1/1/2/2 oz`) |
| Components / Unique BOM Rows | `329` placed / `302` BOM rows (`0` `?`, `0` missing MPN, `0` wet elec) |
| Routing | `555` routed connections / `1,125` widened power & HV segments / `0` misses |
| `kicad-cli` Checks | `ERC=0E/0W` · `DRC=0E/0W` · `unconn=0` · `parity=0E/0W` · `0` excluded |
| `CAN1` Termination | **`eps:R114`** (`120 Ω` physical stack end) |
| Fabrication Exports | `29` Gerbers + `1` `.drl` · [`eps_schematic.pdf`](outputs/eps_schematic.pdf) · [`eps_bom.csv`](outputs/eps_bom.csv) · [`eps_pos.csv`](outputs/eps_pos.csv) |

---

## Functional Block Diagram

```mermaid
flowchart LR
    SOL["J1..J3<br/>SOL_X / Y / W_IN"] --> MPPT["U1..U3: 3x LT3652EMSE<br/>DMPPT Chargers"]
    MPPT -->|"Cold Lockout U5 LM393"| BAT["J4: 2S2P 18650 Pack<br/>6.8 Ah / 48.96 Wh"]
    BAT --> INH["J5 RBF + J6 3x Deploy SW<br/>Dual AO3401A + SMAJ12A"]
    BAT --> REF["U4: MCP1703A-3302MB<br/>Pre-Inhibit 3V3_REF"]
    REF --> U25["U5/U25: LM393<br/>NTC Lockout & Heaters"]
    INH -->|"VBAT_RAW"| REG["U6: TPS62130 (3V3_AO)<br/>U7/U8: 2x TPS54560BDDA"]
    REG --> LCL["U9..U13: 5x TPS259620<br/>U14/U15: 2x TPS26631PWP"]
    LCL --> MON["U19/U20: 2x INA3221<br/>U23: INA226 (All 7 Rails)"]
    MON --> MCU["U16: STM32G0B1CBT6<br/>U24 FRAM + U17/18 WDT"]
    MCU --> BUS["U21 SN65HVD230 (CAN1 120R)<br/>U22 TCA9517D (I2C_EPS)"]
```

---

## Circuit Subsystems & Key Components

1. **Solar Array DMPPT Chargers (`U1..U3`, `J1..J3`):**
   - Three independent **`LT3652EMSE#PBF`** (`MSOP-12-1EP`) solar chargers (`SOL_X_IN`, `SOL_Y_IN`, `SOL_W_IN`) with `SMBJ24A` TVS, `SS34` reverse-blocking diodes, `VIN_REG` MPPT tracking, `C_TIMER = 1 µF` (`4.4 h` EOC timer), and separate cold-charge lockout control.
2. **Battery Pack, CDS Rev. 14.1 Inhibits & Reference (`J4..J6`, `U4`):**
   - **`J4` (`2S2P_18650_BAT`)** feeds a **4-switch series mechanical inhibit loop** (`J5` `RBF_INHIBIT` + `J6` `DEPLOY_SW_3X`) driving dual-stage **`AO3401A`** P-MOSFET high-side switches biased from pre-switch `VBAT_BAT`, protected by **`SMAJ12A`** (`12 V` standoff > `8.4 V` pack max) TVS and isolated Schottky sense lines.
   - Pre-inhibit **`MCP1703AT-3302E/MB`** (`U4`, `3V3_REF`, `2 µA` Iq) powers the ratiometric NTC divider and comparator references even while stowed.
3. **Hardware Cold-Charge Lockout & Battery Heaters (`U5`, `U25`):**
   - **`LM393DR` #1 (`U5`):** Hardware `< 0 °C` cold-charge lockout pulling charger `SHDN` low regardless of MCU state (`10 kΩ` `NTC_BAT_ADC` isolation).
   - **`LM393DR` #2 (`U25`):** Positive `432 kΩ` Schmitt-trigger thermostat + independent `> +6 °C` high-side cutoff driving dual series redundant MOSFETs into `4× 100 Ω 2 W 2512` heater resistors (`0.706 W/resistor` @ `8.4 V` = **`35.3%`** vacuum derating `<= 50%`).
4. **Bus Regulators (`U6..U8`):**
   - **`TPS62130RGTR` (`U6`):** High-efficiency synchronous buck for always-on `3V3_AO`.
   - **`2× TPS54560BDDAR` (`U7`, `U8`):** `3V3_BUS` and `5V_BUS` bucks (`EN` divider `332 kΩ / 86.6 kΩ` → `5.80 V` typ startup).
5. **Latched eFuses / LCLs (`U9..U15`):**
   - **`5× TPS259620DDAR` (`U9..U13`):** Subsystem eFuses (`402 kΩ` `OVCSEL` = `5.7 V` clamp on `5V_SW_ADCS` / `5V_SW_COMMS`).
   - **`2× TPS26631PWPR` (`U14`, `U15`):** High-current payload LCLs (`MODE=FLOAT` true latch-off, `R_ILIM = 5.11 kΩ` = `3.52 A`, UVLO `4.33 V` / `5.69 V`, zero-contention dual-key `PAY_EN_CMD` + default-HIGH `AO3400A` `PAY_EN_VETO`).
6. **Current Telemetry, Supervisor MCU & Dual-Inhibit Burn Wires (`U16..U24`, `J7..J8`):**
   - **`2× INA3221AIRGVR` (`U19`, `U20`) + `INA226AIDGSR` (`U23`)** shunts covering **all 7 switched rails**.
   - **`STM32G0B1CBT6` (`U16`)** supervisor MCU + **`MB85RS2MTAPNF-G-JNERE1`** SPI FRAM (`U24`) + **`2× TPS3823-33DBVR`** (`U17`, `U18`) watchdogs driving open-drain `EPS_RST_OBC_N`.
   - **`SN65HVD230DR` (`U21`)** `CAN1` transceiver (`R114` `120 Ω` end-term + `SM712` bidirectional TVS); **`TCA9517DR` (`U22`)** `I2C_EPS` buffer (single backplane `3.3 kΩ` A-side pull-ups powered from `3V3_AO`).
   - Dual-inhibit high-side P-MOS + low-side N-MOS burn-wire drivers on `J7` (`BURN_ANT`) & `J8` (`BURN_SOL`).

---

## `ngspice-47` Simulation Verification

| Deck | Result | Verified Measurements |
| :--- | :---: | :--- |
| [`sim/eps_buck_and_lcl.cir`](sim/eps_buck_and_lcl.cir) | **PASS** | `vbat_nom=7.063 V`, `vbat_min=6.833 V`, `vout_5v=4.951 V`, `vout_3v3=3.292 V`, `i_sel_peak=5.529 A`, `t_trip=0.365 ms`, `v_drop_3v3=-0.011 mV` |
| [`sim/eps_inhibit_and_cold_lockout.cir`](sim/eps_inhibit_and_cold_lockout.cir) | **PASS** | `vbus_stowed=0.17 nV`, `vbus_2sw=0.17 nV`, `vbus_flight=8.348 V`, `en@6V=1.241 V`, `shdn@-4C=7.43 µV`, `shdn@+8C=3.30 V`, `p_htr_cold=2.766 W`, `0.706 W/R@8.4V` |

---

## Re-Verify & Outputs

- Files: [`eps.kicad_sch`](eps.kicad_sch) · [`eps.kicad_pcb`](eps.kicad_pcb) · [`eps_schematic.pdf`](outputs/eps_schematic.pdf) · [`eps_bom.csv`](outputs/eps_bom.csv) · [`eps_pos.csv`](outputs/eps_pos.csv) · [`outputs/gerbers/`](outputs/gerbers/) · [`eps_erc.json`](outputs/eps_erc.json) · [`eps_drc.json`](outputs/eps_drc.json)
- Verify: `python3 tools/verify_hardware.py` and `ngspice -b hardware/01_eps/sim/eps_buck_and_lcl.cir`
- Rev B `[MINOR]` notes tracked in [`gate_2_eps_review.md`](../../docs/reviews/gate_2_eps_review.md): `R110` ordering code (`RC0603FR-0747KL`), `J5..J8` MPNs, external `J4.4` `B25/85=3950 K` NTC spec, and thermostat comment updates.
