# Systems Engineering Baseline (`systems/`)

Locked **Gate 1 Systems Requirements Review (SRR)** documents and machine-readable Interface Control Document (ICD) CSVs. Every hardware schematic (`hardware/`) and firmware pin mapping (`firmware/include/hw_pinmap_autogen.h`) derives from this folder.

---

## Contents

| File | Role | Automated Check |
| :--- | :--- | :--- |
| [`01_conops_and_modes.md`](01_conops_and_modes.md) | Orbit envelope (`400–600 km`, nominal `500 km` SSO), operating modes, CDS Rev. 14.1 inhibits, `SAFE` triggers | — |
| [`02_power_budget.md`](02_power_budget.md) | Mode power table (`+20%` contingency), Config A vs Config B solar arrays, `2S2P` Li-Ion DoD | `python3 tools/power_budget.py` |
| [`03_link_and_data_budget.md`](03_link_and_data_budget.md) | UHF TT&C (`437 MHz`) & S-band (`2250 MHz`) link budgets, daily wildfire data volume, `04_comms` PA partitioning | — |
| [`04_electrical_icd.md`](04_electrical_icd.md) | PC/104 stack order, power rail rules, CAN/I²C/SPI/UART rules, hybrid CFRP/Al single-point grounding | `python3 tools/check_icd.py` |
| [`05_careful_cots_guidelines.md`](05_careful_cots_guidelines.md) | Radiation/SEL mitigation, external WDT mandate, voltage/current/thermal derating, vacuum bakeout | — |
| [`stack_pinout.csv`](stack_pinout.csv) | Master `104`-pin PC/104 connector allocation (`H1`: 52 pins + `H2`: 52 pins) | `python3 tools/check_icd.py` |
| [`obc_pinout.csv`](obc_pinout.csv) | `64`-pin `STM32L496RGT6` (`02_obc:U1`) pin map auto-exported by `tools/gen_obc.py` | `python3 tools/gen_pinmap.py --check` |

---

## Operating Modes & ConOps (`01_conops_and_modes.md`)

```mermaid
stateDiagram-v2
    [*] --> STOWED_OFF
    STOWED_OFF --> POST_DEPLOY_WAIT : RBF removed + 3x Deploy Switches
    POST_DEPLOY_WAIT --> DETUMBLE : 30-min deploy + 45-min RF silence
    DETUMBLE --> NOMINAL_IDLE : Rate < 1 deg/s & Vbat >= 7.2 V
    NOMINAL_IDLE --> WILDFIRE_IMAGING : Target AOI pass
    WILDFIRE_IMAGING --> NOMINAL_IDLE : Capture & alert queued
    NOMINAL_IDLE --> S_BAND_DOWNLINK : Ground pass > 10 deg elev
    S_BAND_DOWNLINK --> NOMINAL_IDLE : Pass complete
    NOMINAL_IDLE --> SAFE : Fault trigger
    DETUMBLE --> SAFE : Low Vbat / thermal / fault
    WILDFIRE_IMAGING --> SAFE : Fault / cutoff
    S_BAND_DOWNLINK --> SAFE : Fault / cutoff
    SAFE --> DETUMBLE : Recovery cmd + healthy Vbat/T
    SAFE --> NOMINAL_IDLE : Ground recovery cmd
```

- **CDS Rev. 14.1 Launch Safety:** `RBF_SENSE_N` + 3× series rail deployment switches (`DEPLOY_SW1_N..3_N`). Burn-wire deployment at `t >= 1800 s` (`30 min`); RF transmissions locked out until `t >= 2700 s` (`45 min`), persisted in FRAM across resets.
- **Autonomous `SAFE` Triggers:** `Vbat < 6.8 V` for `> 10 s`, `T_bat < -10 °C` or `> +45 °C` (charging locked out `< 0 °C`), `>= 3` consecutive OBC WDT resets, `>= 2` consecutive LCL faults on any rail, or ground `ENTER_SAFE` command.

---

## Power & Solar Array Summary (`02_power_budget.md`)

| Mode | Duty | Raw Power | `+20%` Contingency |
| :--- | :---: | :---: | :---: |
| `NOMINAL_IDLE` | `70%` | `2.35 W` | `2.82 W` |
| `WILDFIRE_IMAGING` | `12%` | `11.45 W` | `13.74 W` |
| `S_BAND_DOWNLINK` | `10%` | `10.30 W` | `12.36 W` |
| `UHF_BEACON_TX` | `8%` | `5.65 W` | `6.78 W` |
| **Orbit Average** | **`100%`** | **`4.50 W`** | **`5.40 W` (`8.50 Wh/orbit`)** |

- **Required Solar Gen / Orbit:** `8.86 Wh/orbit` (includes battery round-trip loss).
- **Config A (3U body only):** `6.62 Wh/orbit` EOL → `-25.2%` margin (insufficient for full wildfire duty).
- **Config B (Locked — 3U body + 2× deployable 3U GaAs wings):** `14.17 Wh/orbit` EOL → **`+59.9%` margin [PASS]**.
- **Battery (`2S2P` 18650, `7.2 V` nom, `6.8 Ah` / `48.96 Wh`):** `4.0%` idle / **`6.2%` active** eclipse DoD (`<= 25%` limit).
- **Safe Mode (wings stowed):** `2.46 W` load vs `4.21 W` body-only EOL → **`+1.75 W` [PASS]**.

---

## RF Link & Data Summary (`03_link_and_data_budget.md`)

| Link (500 km, 10° elev, `1694.6 km` slant) | TX Power | FSPL | Achieved `Eb/N0` | Req. `Eb/N0` | Margin |
| :--- | :---: | :---: | :---: | :---: | :---: |
| UHF TT&C (`437 MHz`, `9.6 kbps` GMSK/FSK) | `1.0 W` | `149.83 dB` | `16.66 dB` | `11.50 dB` | **`+5.16 dB`** |
| S-Band (`2250 MHz`, `1 Mbps` QPSK) | `2.0 W` | `164.06 dB` | `13.12 dB` | `8.50 dB` | **`+4.62 dB`** |
| S-Band (`2250 MHz`, `2 Mbps` QPSK) | `2.0 W` | `164.06 dB` | `10.11 dB` | `8.50 dB` | **`+1.61 dB`** |

- Daily mission data volume: `~84.4 MB/day` (`0.37 MB` HK + `0.01 MB` wildfire alerts on UHF; `60 MB` AOI tiles + `24 MB` confirmation crops on S-band — fits in **2 passes/day** at `1 Mbps`).

---

## Master PC/104 Pin Allocation (`stack_pinout.csv` & `04_electrical_icd.md`)

- **Totals:** `104/104` pins (`PWR`: `28`, `BUS`: `28`, `GND`: `16` [`H1=8, H2=8`], `CTRL`: `14`, `DBG`: `6`, `SAFE`: `4`, `SPARE`: `4`, `ANA`: `2`, `RESERVED`: `2`).
- **Power Rail Ampacity (`1.0 A/pin` derated):** `VBAT_RAW` (`4` pins / `4.0 A`), `VBAT_SW_PAY` (`4` / `3.5 A`), `5V_SW_PAY` (`4` / `3.5 A`), `5V_SW_COMMS` (`2` / `1.8 A`), `5V_SW_ADCS` (`2` / `1.5 A`), `3V3_SW_COMMS` (`2` / `1.2 A`), `3V3_SW_OBC` (`2` / `0.8 A`), `3V3_SW_ADCS` (`2` / `0.6 A`), `3V3_AO` (`2` / `0.5 A`), `UMB_CHG_POS/NEG` (`2` each / `2.0 A`).
- **Bus Rules:** `CAN1` terminated at EPS (`R114`) & Payload IF (`R23`); `CAN2` terminated at OBC (`R28`) & Payload IF (`R25`); `I2C_EPS` single A-side pull-up on EPS `3V3_AO` and `I2C_SENS` on post-shunt OBC `3V3_OBC_CORE` (buffered via `TCA9517D`).
- **Grounding:** Single-point chassis star bond on EPS via parallel `1 MΩ` bleed resistor + `10 nF` RF bypass cap to prevent loops across CFRP/Al standoffs.

---

## Verification Commands

```bash
python3 tools/power_budget.py
python3 tools/check_icd.py
python3 tools/gen_pinmap.py --check
```
