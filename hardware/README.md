# Hardware Packages — KiCad 10 PCBs (`hardware/`)

Fabrication-ready **KiCad 10** schematics, multi-layer PCBs, `ngspice-47` simulation decks, Gerbers + Excellon drills, BOMs, pick-and-place POS files, and 3D renders for all **6 boards** of the 3U Wildfire-Monitoring CubeSat.

Complete fabrication, laminate, surface-finish, via, keep-out, conformal-coat, and vacuum-bakeout specifications live in **[`FAB_NOTES.md`](FAB_NOTES.md)**.

---

## 3U Vertical Stack Order (PC/104)

From zenith (`-Z` / deployer foot) to nadir (`+Z` / optical aperture):

1. **[`01_eps/`](01_eps/README.md) (v2.1, 6L)** — Battery pack (`2S2P` 18650) + EPS (center-of-mass stability, shortest solar/RBF/umbilical harnesses)
2. **[`02_obc/`](02_obc/README.md) (v1.2, 6L)** — On-Board Computer (adjacent to EPS for shortest watchdog & `I2C_EPS` lines)
3. **[`03_adcs/`](03_adcs/README.md) (v1.1, 6L)** — Attitude Determination & Control (magnetometer separated from high-current EPS/MTQ loops)
4. **[`04_comms/`](04_comms/README.md) (v1.1, 6L)** — UHF/S-Band Communications (short coax runs to SMA/antennas)
5. **[`05_payload_if/`](05_payload_if/README.md) (v1.1, 6L)** — Wildfire Optical Payload Interface → optical/IR camera & baffle (nadir face)
6. **External:** **[`06_solar_panels/`](06_solar_panels/README.md) (v1.1, 4L)** — 3U body-mounted faces & 2× deployable wings (`82.6 × 320.0 mm`)

---

## Board Matrix

| Board | ISO 3D | Rev | Size & Stackup | Comps / BOM | ERC / DRC / Unconn / Parity | `CAN` Term | SPICE Decks |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| [`01_eps`](01_eps/README.md) | <img src="01_eps/outputs/eps_iso_3d.png" width="140"/> | v2.1 | `90.17×95.89 mm`, 6L | `329` / `302` | `0E/0W` / `0E/0W` / `0` / `0E/0W` | `CAN1` (`R114`) | `2` PASS |
| [`02_obc`](02_obc/README.md) | <img src="02_obc/outputs/obc_iso_3d.png" width="140"/> | v1.2 | `90.17×95.89 mm`, 6L | `133` / `117` | `0E/0W` / `0E/0W` / `0` / `0E/0W` | `CAN2` (`R28`) | `1` PASS |
| [`03_adcs`](03_adcs/README.md) | <img src="03_adcs/outputs/adcs_iso_3d.png" width="140"/> | v1.1 | `90.17×95.89 mm`, 6L | `100` / `87` | `0E/0W` / `0E/0W` / `0` / `0E/0W` | — | `1` PASS |
| [`04_comms`](04_comms/README.md) | <img src="04_comms/outputs/comms_iso_3d.png" width="140"/> | v1.1 | `90.17×95.89 mm`, 6L | `102` / `90` | `0E/0W` / `0E/0W` / `0` / `0E/0W` | — | `1` PASS |
| [`05_payload_if`](05_payload_if/README.md) | <img src="05_payload_if/outputs/payload_if_iso_3d.png" width="140"/> | v1.1 | `90.17×95.89 mm`, 6L | `88` / `74` | `0E/0W` / `0E/0W` / `0` / `0E/0W` | `CAN1` (`R23`) & `CAN2` (`R25`) | — |
| [`06_solar_panels`](06_solar_panels/README.md) | <img src="06_solar_panels/outputs/solar_panels_iso_3d.png" width="140"/> | v1.1 | `82.6×320.0 mm`, 4L | `28` / `22` | `0E/0W` / `0E/0W` / `0` / `0E/0W` | — | — |

---

## Common PCB Stackup & DFM Rules ([`FAB_NOTES.md`](FAB_NOTES.md))

- **Laminate:** **`Isola 370HR`** (high-Tg ≥ 170 °C, low-outgassing per ASTM E595 guidance).
- **Finish:** **ENIG** (no HASL / pure tin to prevent LEO tin whiskers).
- **Exact `1.600 mm` Mirror-Symmetric Stackups:**
  - **6-Layer PC/104 (`01_eps`–`05_payload_if`):** `2 / 2 / 1 / 1 / 2 / 2 oz` — `F.Cu` (`0.070 mm`), `In1.Cu` (solid `GND`, `0.070 mm`), `In2.Cu` (sig H, `0.035 mm`), `In3.Cu` (sig V, `0.035 mm`), `In4.Cu` (power pour, `0.070 mm`), `B.Cu` (`0.070 mm`).
  - **4-Layer Solar Panels (`06_solar_panels`):** `2 / 2 / 2 / 2 oz` — `F.Cu`, `In1.Cu` (`GND`), `In2.Cu` (`PV_OUT`), `B.Cu` (all `0.070 mm`).
- **Traces & Vias:** `0.10 / 0.10 mm` min signal trace/space; widened `0.50 mm` (`POWER`) and `0.80 mm` (`HV_VBAT`) trunks; **`0.40 mm` pad / `0.20 mm` drill** vias (`8.0:1` IPC Class 3 aspect ratio).
- **Mounting Holes:** `MH1..MH4` NPTH `3.2 mm` (M3 standoffs), **`4.0 mm` radial copper keep-out enforced across all copper layers**.
- **Conformal Coat & Bakeout:** Space-grade acrylic/silicone coat (`Arathane 5750` / `Humiseal 1B73`) post-test (mask connectors/optics/TPs) + 24 h `+85 °C` vacuum bakeout prior to flight integration.

---

## Deliverables Inside Each Board Directory

Each `hardware/<board>/` folder contains:
- `<board>.kicad_pro`, `<board>.kicad_sch`, `<board>.kicad_pcb`, `<board>_local.kicad_sym`, `sym-lib-table`
- `outputs/gerbers/` — RS-274X Gerber layers + Excellon `.drl` drill file (`29+1` on 6L, `27+1` on 4L)
- `outputs/<board>_schematic.pdf`, `<board>_bom.csv`, `<board>_pos.csv`, `<board>_erc.json`, `<board>_drc.json`
- `outputs/<board>_iso_3d.png`, `<board>_top_3d.png`
- `sim/*.cir` (where present) — `ngspice-47` verification decks

---

## Verification Commands

```bash
python3 tools/verify_hardware.py
python3 tools/run_spice_sims.py
```
