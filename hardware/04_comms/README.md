# `04_comms` — UHF TT&C & S-Band Communications (v1.1, 6-Layer PC/104)

Dual-band communications board providing **437 MHz UHF TT&C** (`AX5043` + 7th-order harmonic LPF), a **2.4 GHz S-band transceiver** (`AT86RF233-ZU` + AC-coupled lattice balun), an RBF-inhibited **`5V_PA_BUS`** external flight RF PA interface (`J4`), and backup antenna burn-wire header (`J5`).

- **CDR Gate:** **PASS** ([`gate_4_electrical_cdr_review.md`](../../docs/reviews/gate_4_electrical_cdr_review.md) — `0 [CRITICAL]`, `0 [MAJOR]`)
- **Generator:** [`tools/gen_comms.py`](../../tools/gen_comms.py) · **Link Budget:** [`systems/03_link_and_data_budget.md`](../../systems/03_link_and_data_budget.md)

| Isometric 3D View | Top View |
| :---: | :---: |
| ![04_comms ISO 3D](outputs/comms_iso_3d.png) | ![04_comms Top 3D](outputs/comms_top_3d.png) |

---

## Board Specifications

| Parameter | Value |
| :--- | :--- |
| Revision / Form Factor | **v1.1** · PC/104 `90.17 × 95.89 mm` (`H1` + `H2` `ESQ-126-14-G-D`) |
| Stackup | `1.600 mm` mirror-symmetric 6-layer `Isola 370HR` ENIG (`2/2/1/1/2/2 oz`) |
| Components / Unique BOM Rows | `102` placed / `90` BOM rows (`0` `?`, `0` missing MPN, `0` wet elec) |
| Routing | `175` routed connections / `284` widened segments / `0` misses |
| `kicad-cli` Checks | `ERC=0E/0W` · `DRC=0E/0W` · `unconn=0` · `parity=0E/0W` · `0` excluded |
| Fabrication Exports | `29` Gerbers + `1` `.drl` · [`comms_schematic.pdf`](outputs/comms_schematic.pdf) · [`comms_bom.csv`](outputs/comms_bom.csv) · [`comms_pos.csv`](outputs/comms_pos.csv) |

---

## Functional Block Diagram

```mermaid
flowchart LR
    MCU["U1: STM32L431CBT6 (LQFP-48)<br/>Y1 ABM8-16MHz-D2Y-T + U2 WDT"] --> UHF["U4: AX5043 (437 MHz UHF)<br/>Y2 Internal XTALCAP"]
    UHF --> LPF["7th-Order LC Harmonic LPF<br/>0.082 dB IL / 46.2 dB @ 874 MHz"] --> J2["J2: UHF_SMA (132134)"]
    MCU --> SB["U5: AT86RF233-ZU (2.4 GHz)<br/>Y3 ABM8-16MHz-D2Y-T"]
    SB --> BAL["Series 18pF DC Blocks +<br/>0.9pF/4.7nH Lattice Balun"] --> J3["J3: SBAND_SMA (132134)"]
    PA_PWR["5V_SW_COMMS"] --> U6["U6: TPS259620 (1.80 A / 5.7 V)<br/>RBF Q1 Clamp + 0.02R Shunt"] --> J4["J4: RF_PA_EXT_4P<br/>(5V_PA_BUS to Ext Flight PA)"]
    MCU --> CAN["U3: SN65HVD230 (CAN1)<br/>U7/U8: 2x INA226 Shunts"]
```

---

## Circuit Subsystems & Key Components

- **COMMS Controller (`U1`, `U2`, `Y1`):** **`STM32L431CBT6`** (`LQFP-48`, low-power Cortex-M4F), **`ABM8-16.000MHZ-D2Y-T`** (`-40/+85 °C`), **`TPS3823-33DBVR`** (`U2`) WDT, **`J1`** (`COMMS_SWD`).
- **UHF TT&C Chain (`U4`, `Y2`, `J2`):** **`AX5043-1-TA05`** narrow-band transceiver (`Y2` `-40/+85 °C` crystal using internal `XTALCAP`, zero external load caps) feeding a **7th-order LC low-pass harmonic filter** to Amphenol **`132134`** SMA **`J2` (`UHF_SMA`)**. `AX_PWRAMP` (`U4.20`) routes via `10 kΩ` to `U1.39` (`AX_PWRAMP_MON`) to avoid contention with `TX_PA_EN`.
- **S-Band Chain (`U5`, `Y3`, `J3`):** **`AT86RF233-ZU`** `2.4 GHz` ISM transceiver with mandatory **series `18 pF` C0G DC-blocking capacitors** (`< 30 pF` datasheet limit) ahead of a matched `100 Ω → 50 Ω` **`0.9 pF / 4.7 nH` LC lattice balun** driving Amphenol **`132134`** SMA **`J3` (`SBAND_SMA`)**.
- **External Flight RF PA Interface (`U6`, `J4`):** **`TPS259620DDAR`** (`U6`, `R_ILIM = 499 Ω` = `1.80 A`, `5.7 V` OVCSEL clamp) + discrete `0.02 Ω` `INA226` shunt feeding **`5V_PA_BUS`** on **`J4` (`RF_PA_EXT_4P`)**. `TX_PA_EN` is driven exclusively by `U1.3` (`1 kΩ` series) and clamped LOW by `Q1` while `RBF_SENSE_N` is asserted.
  - *Hardware Partitioning Note:* As documented in [`03_link_and_data_budget.md`](../../systems/03_link_and_data_budget.md), the `+30 dBm` UHF / `+33 dBm` `2.25 GHz` flight RF PA sits externally off `J4`.
- **Bus, Monitoring & Backup Deploy (`U3`, `U7`, `U8`, `J5`):** `SN65HVD230DR` (`U3`, `CAN1` mid-stack), `2× INA226AIDGSR` (`U7`, `U8`), and backup antenna burn-wire header **`J5` (`BURN_ANT_BAK`)**.

---

## `ngspice-47` Simulation Verification

| Deck | Result | Verified Measurements |
| :--- | :---: | :--- |
| [`sim/comms_uhf_lpf.cir`](sim/comms_uhf_lpf.cir) | **PASS** | `0.082 dB` IL @ `437 MHz`, **`46.19 dB`** rejection @ `874 MHz` (2nd harmonic), **`74.52 dB`** rejection @ `1311 MHz` (3rd harmonic) |

---

## Re-Verify & Outputs

- Files: [`comms.kicad_sch`](comms.kicad_sch) · [`comms.kicad_pcb`](comms.kicad_pcb) · [`comms_schematic.pdf`](outputs/comms_schematic.pdf) · [`comms_bom.csv`](outputs/comms_bom.csv) · [`comms_pos.csv`](outputs/comms_pos.csv) · [`outputs/gerbers/`](outputs/gerbers/) · [`comms_erc.json`](outputs/comms_erc.json) · [`comms_drc.json`](outputs/comms_drc.json)
- Rev B `[MINOR]` note ([`gate_4_electrical_cdr_review.md`](../../docs/reviews/gate_4_electrical_cdr_review.md)): bump `R12` from `1k_1pct` to `4.7k_1pct` so backup-domain `PC14` stays `< 3 mA` if driven HIGH while RBF clamp `Q1` is active.
