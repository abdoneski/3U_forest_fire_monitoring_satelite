# `06_solar_panels` — 3U Body / Wing Solar Panel (v1.1, 4-Layer)

3U solar array PCB (`82.6 × 320.0 mm`) hosting a **7-series triple-junction GaAs cell string** with per-cell bypass diodes, blocking output diode, coarse sun-sensor photodiode, temperature sensor, and embedded magnetorquer coil pass-through. Used for body-mounted faces and the 2× deployable 3U wings (**Config B**).

- **CDR Gate:** **PASS** ([`gate_4_electrical_cdr_review.md`](../../docs/reviews/gate_4_electrical_cdr_review.md) — `0 [CRITICAL]`, `0 [MAJOR]`)
- **Generator:** [`tools/gen_solar_panels.py`](../../tools/gen_solar_panels.py)

| Isometric 3D View | Top View |
| :---: | :---: |
| ![06_solar_panels ISO 3D](outputs/solar_panels_iso_3d.png) | ![06_solar_panels Top 3D](outputs/solar_panels_top_3d.png) |

---

## Board Specifications

| Parameter | Value |
| :--- | :--- |
| Revision / Form Factor | **v1.1** · 3U Solar Panel `82.6 × 320.0 mm` |
| Stackup | `1.600 mm` mirror-symmetric 4-layer `Isola 370HR` ENIG (`2/2/2/2 oz`) |
| Components / Unique BOM Rows | `28` placed / `22` BOM rows (`0` `?`, `0` missing MPN, `0` wet elec) |
| Routing | `29` routed connections / `59` widened HV/PV segments / `0` misses |
| `kicad-cli` Checks | `ERC=0E/0W` · `DRC=0E/0W` · `unconn=0` · `parity=0E/0W` · `0` excluded |
| Fabrication Exports | `27` Gerbers + `1` `.drl` · [`solar_panels_schematic.pdf`](outputs/solar_panels_schematic.pdf) · [`solar_panels_bom.csv`](outputs/solar_panels_bom.csv) · [`solar_panels_pos.csv`](outputs/solar_panels_pos.csv) |

---

## Functional Overview

- **7-Series Triple-Junction GaAs String (`J1..J7`):** `TJ_3G30C_PAD` cell interconnect pads (`7 × 30.18 cm² = 211.26 cm²` active cell area per panel; `29.5%` BOL / `26.0%` EOL efficiency in [`power_budget.py`](../../tools/power_budget.py)).
- **Bypass & Blocking Protection:** Per-cell **`SS34`** Schottky bypass diodes preventing partial-shadow hotspot damage plus output blocking Schottky feeding `PV_OUT` on **`J9` (`SOL_HARNESS_6P`, `61300621121`)**.
- **Coarse Sun Sensor (`D11`):** **`OptoDevice:Osram_BPW34S-SMD`** silicon photodiode feeding the `03_adcs` `MCP6004` TIA channels.
- **Thermal & MTQ Interfaces:** Onboard `NCP18XH103F03RB` NTC thermistor (`THERM_SOL_X`) plus magnetorquer coil headers **`J8` (`MTQ_COIL_IF`)** and **`J10` (`MTQ_HARNESS_2P`)**.

---

## Re-Verify & Outputs

- Files: [`solar_panels.kicad_sch`](solar_panels.kicad_sch) · [`solar_panels.kicad_pcb`](solar_panels.kicad_pcb) · [`solar_panels_schematic.pdf`](outputs/solar_panels_schematic.pdf) · [`solar_panels_bom.csv`](outputs/solar_panels_bom.csv) · [`solar_panels_pos.csv`](outputs/solar_panels_pos.csv) · [`outputs/gerbers/`](outputs/gerbers/) · [`solar_panels_erc.json`](outputs/solar_panels_erc.json) · [`solar_panels_drc.json`](outputs/solar_panels_drc.json)
