# 3U Forest-Fire / Wildfire Monitoring CubeSat

Complete, fabrication-ready **KiCad 10** electrical design packages (`6` PCBs), **`ngspice-47`** circuit simulations (`5` decks), locked **systems engineering budgets & 104-pin PC/104 ICD**, and freestanding zero-malloc **C11 / ARM Cortex-M4F & Cortex-M0+ flight firmware** with a coupled **3-orbit fault-injected Software-in-the-Loop (SIL)** harness for a **3U LEO (400–600 km, nominal 500 km SSO)** wildfire-monitoring CubeSat.

Every engineering phase (**Gates 1–6**) passed independent read-only verification audits with **`0 [CRITICAL]` and `0 [MAJOR]` findings**, and the entire repository passes one-command end-to-end verification via [`python3 tools/verify_all.py`](tools/verify_all.py).

---

## 3D PCB Gallery (All 6 Flight-Architecture Boards)

| [01_eps — Electrical Power System (v2.1, 6L)](hardware/01_eps/README.md) | [02_obc — On-Board Computer (v1.2, 6L)](hardware/02_obc/README.md) | [03_adcs — ADCS Board (v1.1, 6L)](hardware/03_adcs/README.md) |
| :---: | :---: | :---: |
| [![01_eps 3D](hardware/01_eps/outputs/eps_iso_3d.png)](hardware/01_eps/README.md) | [![02_obc 3D](hardware/02_obc/outputs/obc_iso_3d.png)](hardware/02_obc/README.md) | [![03_adcs 3D](hardware/03_adcs/outputs/adcs_iso_3d.png)](hardware/03_adcs/README.md) |
| `329` parts · `ERC/DRC 0E/0W` · `2` SPICE decks | `133` parts · `ERC/DRC 0E/0W` · WDT SPICE | `100` parts · `ERC/DRC 0E/0W` · TIA SPICE |

| [04_comms — UHF/S-Band COMMS (v1.1, 6L)](hardware/04_comms/README.md) | [05_payload_if — Payload Interface (v1.1, 6L)](hardware/05_payload_if/README.md) | [06_solar_panels — 3U Solar Panel (v1.1, 4L)](hardware/06_solar_panels/README.md) |
| :---: | :---: | :---: |
| [![04_comms 3D](hardware/04_comms/outputs/comms_iso_3d.png)](hardware/04_comms/README.md) | [![05_payload_if 3D](hardware/05_payload_if/outputs/payload_if_iso_3d.png)](hardware/05_payload_if/README.md) | [![06_solar_panels 3D](hardware/06_solar_panels/outputs/solar_panels_iso_3d.png)](hardware/06_solar_panels/README.md) |
| `102` parts · `ERC/DRC 0E/0W` · LPF SPICE | `88` parts · `ERC/DRC 0E/0W` · Dual-CAN term | `28` parts · `ERC/DRC 0E/0W` · `82.6×320 mm` |

---

## System Architecture

```mermaid
flowchart TD
    SOL["06_solar_panels: 3U GaAs Arrays (4L)<br/>Body + 2x Deployable Wings + Sun PD + NTC"] -->|"SOL_X/Y/W_IN"| EPS["01_eps: EPS Board (6L)<br/>3x LT3652 MPPT, 2S2P Li-Ion, CDS Inhibits<br/>Heaters, 7x LCL/eFuses, STM32G0B1"]
    EPS -->|"104-Pin PC/104 Stack Bus (H1 + H2)<br/>7 LCL Rails + CAN1/CAN2 + I2C + SPI + UART"| BUS["PC/104 Backplane Bus<br/>16 GND · 1.0 A/pin Derated · 0 Conflicts"]

    BUS <--> OBC["02_obc: Flight Computer (6L)<br/>STM32L496RGT6 · 2x FRAM + 2x NOR Flash<br/>External WDT · TCA9535 · CAN2 120R"]
    BUS <--> ADCS["03_adcs: ADCS (6L)<br/>STM32G0B1 · LIS3MDL + BMI088<br/>4-Ch Sun TIA · 3x DRV8837 MTQ · RW IF"]
    BUS <--> COMMS["04_comms: COMMS (6L)<br/>STM32L431 · AX5043 UHF + 7th-Order LPF<br/>AT86RF233 2.4 GHz · J4 Ext PA 5V_PA_BUS"]
    BUS <--> PAY["05_payload_if: Wildfire Payload IF (6L)<br/>STM32G0B1 · TPS54560 + NOR Flash<br/>CAMERA_20P + COMPUTE_20P · CAN1/2 120R"]
```

---

## Repository Navigation Map (Every Section & Sub-Part)

| Section / Module | Documentation | Description |
| :--- | :--- | :--- |
| **Systems Engineering** | [systems/README.md](systems/README.md) | ConOps, power/link/data budgets, master 104-pin ICD, COTS rules, pinout CSVs |
| **Hardware (All PCBs)** | [hardware/README.md](hardware/README.md) | PC/104 stack order, `Isola 370HR` ENIG stackups, DFM rules ([FAB_NOTES.md](hardware/FAB_NOTES.md)) |
| ↳ `01_eps` (v2.1, `6L`) | [hardware/01_eps/README.md](hardware/01_eps/README.md) | MPPT chargers, `2S2P` battery, CDS inhibits, heaters, eFuse LCLs, supervisor MCU |
| ↳ `02_obc` (v1.2, `6L`) | [hardware/02_obc/README.md](hardware/02_obc/README.md) | `STM32L496RGT6`, dual FRAM/NOR, `INA226` core shunt, `TPS3823-33` WDT, `TCA9535` |
| ↳ `03_adcs` (v1.1, `6L`) | [hardware/03_adcs/README.md](hardware/03_adcs/README.md) | `STM32G0B1CBT6`, `LIS3MDL`, `BMI088`, `MCP6004` TIA, `3× DRV8837`, RW interface |
| ↳ `04_comms` (v1.1, `6L`) | [hardware/04_comms/README.md](hardware/04_comms/README.md) | `STM32L431CBT6`, `AX5043` UHF + LPF, `AT86RF233` S-band balun, `5V_PA_BUS` / `J4` |
| ↳ `05_payload_if` (v1.1, `6L`) | [hardware/05_payload_if/README.md](hardware/05_payload_if/README.md) | `STM32G0B1CBT6`, `TPS54560B`, camera & compute `20P` headers, dual CAN end-terms |
| ↳ `06_solar_panels` (v1.1, `4L`) | [hardware/06_solar_panels/README.md](hardware/06_solar_panels/README.md) | 7-cell GaAs series string, bypass/blocking diodes, `BPW34S` sun PD, NTC, MTQ pass-thru |
| **Flight Firmware** | [firmware/README.md](firmware/README.md) | Zero-malloc freestanding C11 firmware (`obc_flight.elf` & `eps_supervisor.elf`) |
| ↳ `include/` | [firmware/include/README.md](firmware/include/README.md) | Shared types, HAL contract, auto-generated `hw_pinmap_autogen.h` |
| ↳ `core/` | [firmware/core/README.md](firmware/core/README.md) | CRC32, cooperative WDT scheduler, CSP-lite/CFP, dual-copy FRAM store, mode/FDIR |
| ↳ `apps/` | [firmware/apps/README.md](firmware/apps/README.md) | B-dot/nadir ADCS control, RF-silence COMMS manager, TIR wildfire & glint filter |
| ↳ `eps_fw/` | [firmware/eps_fw/README.md](firmware/eps_fw/README.md) | Cortex-M0+ EPS supervisor (`eps_logic`, `eps_supervisor`, startup, linker) |
| ↳ `src/` | [firmware/src/README.md](firmware/src/README.md) | Cortex-M4F OBC `main_obc.c` & `startup_stm32l496.c` (`CPACR` FPU + 107-IRQ table) |
| ↳ `hal/` | [firmware/hal/README.md](firmware/hal/README.md) | Host fault-injection mock (`hal_mock.c`) & Flatsat bring-up backend (`hal_stm32.c`) |
| ↳ `linker/` | [firmware/linker/README.md](firmware/linker/README.md) | `stm32l496rg.ld` memory map, stack `ASSERT`, zero `.heap` |
| ↳ `cmake/` | [firmware/cmake/README.md](firmware/cmake/README.md) | `arm-none-eabi.cmake` cross-compilation toolchain file |
| ↳ `sim/` | [firmware/sim/README.md](firmware/sim/README.md) | Coupled 3-orbit (`17,040 s`) fault-injected SIL harness (`orbital_sil.c`) |
| ↳ `tests/` | [firmware/tests/README.md](firmware/tests/README.md) | 5 host unit test suites (`ctest`) |
| **Automation & Tools** | [tools/README.md](tools/README.md) | 13 Python scripts for budgets, ICD, KiCad synthesis/audit, SPICE, pinmap, `verify_all.py` |
| **Docs & Reviews** | [docs/README.md](docs/README.md) · [docs/reviews/README.md](docs/reviews/README.md) | Reference checklist & independent CDR audit reports (`Gates 2–6`) |

---

## Key System Budgets & Locked Specs

- **Reference Orbit (500 km circular LEO/SSO, worst-case β = 0°):** `94.47 min` period (`58.78 min` sunlit / `35.69 min` eclipse, `37.8%`). Envelope `400–600 km`: `92.41–96.54 min`.
- **Power & Energy (Config B — 3U body + 2× deployable 3U GaAs wings):**
  - Orbit-average load: `4.50 W` raw / **`5.40 W`** with `+20%` contingency (`8.50 Wh/orbit`; `8.86 Wh/orbit` req. incl. battery round-trip loss).
  - EOL solar generation: **`14.17 Wh/orbit`** (`9.00 W` orbit-avg) → **`+59.9%` EOL energy margin** (`>= 20%` requirement).
  - Battery pack: **`2S2P` 18650 Li-Ion** (`7.2 V` nom, `6.8 Ah` / `48.96 Wh`) → **`4.0%` idle / `6.2%` active eclipse DoD** (`<= 25%` limit).
  - Safe mode survival (even with wings stowed): `2.46 W` load vs `4.21 W` body-only EOL → **`+1.75 W` positive margin**.
- **RF Links (10° min elev, `1694.6 km` slant range):**
  - **UHF TT&C (`437 MHz`, `9.6 kbps` GMSK/FSK):** `1.0 W` TX, `FSPL 149.83 dB`, `Eb/N0 = 16.66 dB` (**`+5.16 dB` margin**).
  - **S-Band Downlink (`2250 MHz`, `1 / 2 Mbps` QPSK):** `2.0 W` TX, `FSPL 164.06 dB`, `Eb/N0 = 13.12 / 10.11 dB` (**`+4.62 / +1.61 dB` margin**).
  - **Daily Data:** `~84.4 MB/day` mission data fits in **2 passes/day** at `1 Mbps` (`~47 MB` net per 8-min pass).
- **PC/104 Mechanical & Electrical ICD:**
  - `90.17 × 95.89 mm` boards (`06_solar_panels`: `82.6 × 320.0 mm`), `1.600 mm` exact mirror-symmetric **`Isola 370HR` ENIG** (`2/2/1/1/2/2 oz` 6L; `2/2/2/2 oz` 4L).
  - `H1` + `H2` (`2×26` Samtec `ESQ-126-14-G-D`, `2.54 mm`, `1.0 A/pin` derated): **`104/104` pins**, `16` GND (`H1=8`, `H2=8`), `11/11` power rails passing ampacity check, `0` violations.
  - **`0.40/0.20 mm` vias** (`8.0:1` IPC Class 3 aspect ratio), **`4.0 mm` radial `MH1..MH4` keep-outs** across all copper layers, `< 0.01 mm` stack alignment.
  - **CAN Terminations (`120 Ω` physical ends only):** `CAN1` at `eps:R114` & `payload_if:R23`; `CAN2` at `obc:R28` & `payload_if:R25`.

---

## Verification Summary (All Automated Gates Green)

### KiCad 10 Hardware Matrix (`tools/verify_hardware.py`)

| Board | Rev | Layers | Comps / BOM | Routed / Widened | ERC | DRC | Unconn | Parity | Gerbers + Drill |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| [`01_eps`](hardware/01_eps/README.md) | v2.1 | 6L | `329` / `302` | `555` / `1,125` | `0E/0W` | `0E/0W` | `0` | `0E/0W` | `29` + `1` `.drl` |
| [`02_obc`](hardware/02_obc/README.md) | v1.2 | 6L | `133` / `117` | `263` / `404` | `0E/0W` | `0E/0W` | `0` | `0E/0W` | `29` + `1` `.drl` |
| [`03_adcs`](hardware/03_adcs/README.md) | v1.1 | 6L | `100` / `87` | `196` / `375` | `0E/0W` | `0E/0W` | `0` | `0E/0W` | `29` + `1` `.drl` |
| [`04_comms`](hardware/04_comms/README.md) | v1.1 | 6L | `102` / `90` | `175` / `284` | `0E/0W` | `0E/0W` | `0` | `0E/0W` | `29` + `1` `.drl` |
| [`05_payload_if`](hardware/05_payload_if/README.md) | v1.1 | 6L | `88` / `74` | `184` / `290` | `0E/0W` | `0E/0W` | `0` | `0E/0W` | `29` + `1` `.drl` |
| [`06_solar_panels`](hardware/06_solar_panels/README.md) | v1.1 | 4L | `28` / `22` | `29` / `59` | `0E/0W` | `0E/0W` | `0` | `0E/0W` | `27` + `1` `.drl` |

*All 6 BOMs: `0` `?` references, `0` missing MPNs, `0` wet electrolytic capacitors, min temp grade `-40 °C to +85 °C`, and single-vendor ICs tagged in `SoleSource`. `0` excluded DRC/ERC violations; `0` `*.lck` files.*

### `ngspice-47` Simulation Matrix (`tools/run_spice_sims.py`)

| Deck | Result | Key Measured Metrics |
| :--- | :---: | :--- |
| [`eps_buck_and_lcl.cir`](hardware/01_eps/sim/eps_buck_and_lcl.cir) | **PASS** | `vbat=7.063 V`, `v5=4.951 V`, `v3=3.292 V`, `i_sel_peak=5.529 A`, `t_trip=0.365 ms`, `v3_drop=-0.011 mV` |
| [`eps_inhibit_and_cold_lockout.cir`](hardware/01_eps/sim/eps_inhibit_and_cold_lockout.cir) | **PASS** | `vbus_stowed=0.17 nV`, `vbus_flight=8.348 V`, `en@6V=1.241 V`, `shdn@-4C=7.43 µV`, `p_htr_cold=2.766 W`, `0.706 W/R@8.4V` |
| [`obc_wdt_reset.cir`](hardware/02_obc/sim/obc_wdt_reset.cir) | **PASS** | `v_rst_healthy=3.3 V`, `t_timeout=1.623 s`, `pulse_ms=166 ms` (`0` warnings) |
| [`adcs_sunsensor_tia.cir`](hardware/03_adcs/sim/adcs_sunsensor_tia.cir) | **PASS** | `0.02 V` (`0 µA`) → `1.002 V` (`10 µA`) → `2.500 V` (`25 µA`) → `3.000 V` (`30 µA`), `0%` overshoot |
| [`comms_uhf_lpf.cir`](hardware/04_comms/sim/comms_uhf_lpf.cir) | **PASS** | `0.082 dB` IL @ `437 MHz`, `46.19 dB` rej @ `874 MHz`, `74.52 dB` rej @ `1311 MHz` |

### Flight Firmware & 3-Orbit SIL Summary (`firmware/`)

| Binary / Suite | Target | Footprint / Result | Verification |
| :--- | :--- | :--- | :--- |
| **`obc_flight.elf`** | Cortex-M4F (`STM32L496RGT6`) | `text=4052 B`, `data=4 B`, `bss=9460 B` | `-nostdlib -Wall -Wextra -Werror`, **`0` heap, `0` undefined** |
| **`eps_supervisor.elf`** | Cortex-M0+ (`STM32G0B1CBT6`) | `text=2992 B`, `data=4 B`, `bss=944 B` | `-nostdlib -Wall -Wextra -Werror`, **`0` heap, `0` undefined** |
| **Host `ctest` Suite** | Linux `gcc` (C11) | **`6/6 PASS`** (`0.05 s`) | FRAM CRC, CSP/CFP, I²C 9-clk recovery, FDIR, EPS logic, SIL |
| **3-Orbit SIL (`17,040 s`)** | Coupled OBC + EPS (`1,755` rows) | Byte-for-byte reproducible | `0` `<0 °C` charges, `0` `<2700 s` RF TX, glint rejected, `uhf_bcn=238`, `uhf_alt=1`, `sband_tiles=1`, brownout `SAFE` → `NOMINAL` |

---

## Prerequisites & Quickstart

### Toolchain
- **Python 3** (standard library for calculators/checkers)
- **KiCad 10** (`kicad-cli` + Python `pcbnew`)
- **`ngspice`** (`ngspice-47` tested)
- **CMake ≥ 3.16**, **`gcc`**, **`ctest`**, and **`arm-none-eabi-gcc` / `nm` / `size`**

### One-Command End-to-End Verification

```bash
python3 tools/verify_all.py
```

Runs all 10 verification stages + both `arm-none-eabi-nm` zero-heap audits:
1. `python3 tools/power_budget.py`
2. `python3 tools/check_icd.py`
3. `python3 tools/verify_hardware.py`
4. `python3 tools/run_spice_sims.py`
5. `python3 tools/gen_pinmap.py --check`
6. Host CMake configure + build + `ctest --output-on-failure` (generates `firmware/build_host/sil_telemetry.csv`)
7. ARM CMake configure + build (`obc_flight.elf`, `eps_supervisor.elf`) + zero-heap `nm` audits

---

## Independent Audit Chain (`docs/reviews/`)

| Gate | Scope | Final Verdict | Review Report |
| :--- | :--- | :---: | :--- |
| **Gate 1 (SRR)** | Baseline budgets & 104-pin PC/104 ICD | **PASS** | [`systems/`](systems/README.md) |
| **Gate 2 (EPS CDR)** | `01_eps` v2.1 + 2 SPICE decks | **PASS** | [`gate_2_eps_review.md`](docs/reviews/gate_2_eps_review.md) |
| **Gate 3 (OBC CDR)** | `02_obc` v1.2 + WDT SPICE | **PASS** | [`gate_3_obc_review.md`](docs/reviews/gate_3_obc_review.md) |
| **Gate 4 (Full Stack CDR)** | `03_adcs`–`06_solar_panels` v1.1 + stack alignment | **PASS** | [`gate_4_electrical_cdr_review.md`](docs/reviews/gate_4_electrical_cdr_review.md) |
| **Gate 5 (FSW & SIL)** | Zero-malloc OBC/EPS C11, apps, `ctest`, 3-orbit SIL | **PASS** | [`gate_5_fsw_foundation_review.md`](docs/reviews/gate_5_fsw_foundation_review.md) |
| **Gate 6 (Final System)** | End-to-end `verify_all.py`, BOM/FAB pkg, ELFs, SIL | **PASS** | [`gate_6_final_system_review.md`](docs/reviews/gate_6_final_system_review.md) |

---

## Scope Notes & Rev B Backlog

- **Flatsat HAL Backend:** [`firmware/hal/hal_stm32.c`](firmware/hal/hal_stm32.c) is a bounded-loop Flatsat bring-up HAL backend (no physical STM32 target hardware is attached in this repository).
- **COMMS External Flight RF PA:** [`hardware/04_comms`](hardware/04_comms/README.md) exports `J4` (`RF_PA_EXT_4P`) on protected `5V_PA_BUS` (`INA226` shunt + `TPS259620DDA` `1.80 A` / `5.7 V` OVCSEL clamp) to feed an external flight RF power-amplifier module (`+30 dBm` UHF / `+33 dBm` `2.25 GHz` S-band).
- **Non-Blocking Rev B `[MINOR]` Backlog:** Tracked in [`docs/reviews/README.md`](docs/reviews/README.md) and [`docs/reviews/gate_6_final_system_review.md`](docs/reviews/gate_6_final_system_review.md) (e.g., `01_eps:R110` ordering code, `04_comms:R12` `1k → 4.7k`, `05_payload_if:L1` height check, `uint8_t` fault counter saturation at `255U`).
