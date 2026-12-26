# 02 — Orbital Power & Battery Budget

All numbers below are computed and verified by [`tools/power_budget.py`](../tools/power_budget.py).

## 1. Key Parameters & Assumptions
- **Solar Cells:** Triple-junction GaAs (`3G30A`-class, `30.18 cm²/cell`, **7 cells / 3U face = `211.26 cm²`**)
- **Cell Efficiency:** **29.5% BOL** / **26.0% EOL** (2–3 yr LEO degradation)
- **Deratings & Efficiencies:**
  - Temperature factor at sunlit panel (~60 °C): `0.92`
  - Standalone DMPPT converter efficiency (ref: [Pajusalu2014](../docs/03_papers_circuits/Pajusalu2014_ESTCube1_EPS_Design_Testing.pdf)): `0.90`
  - Harness, blocking diodes & sensing path factor: `0.95`
  - Battery charge/discharge round-trip efficiency: `0.90`
- **System Contingency:** **+20%** on all raw mode loads.
- **Recommended EPS Topology** (per [Edpuganti2022](../docs/03_papers_circuits/Edpuganti2022_CubeSat_EPS_Architectures_Review.pdf) & [Pajusalu2014](../docs/03_papers_circuits/Pajusalu2014_ESTCube1_EPS_Design_Testing.pdf)): **Distributed Standalone MPPT (DMPPT)** — independent hardware MPPT converters per solar axis/wing feeding a regulated `2S2P` Li-Ion bus, eliminating single-point MCU failure during tumbling or partial shading.

---

## 2. Verified `power_budget.py` Output (Nominal 500 km LEO)

| Altitude | Period | Sunlit | Worst-Case Eclipse ($\beta = 0^\circ$) | Eclipse Fraction |
| :---: | :---: | :---: | :---: | :---: |
| 400 km | 92.41 min | 56.37 min | 36.05 min | 39.0% |
| **500 km (nom.)** | **94.47 min** | **58.78 min** | **35.69 min** | **37.8%** |
| 600 km | 96.54 min | 61.11 min | 35.43 min | 36.7% |

### Mode Power Profile (500 km Nominal Orbit)

| Mode | Duty | Raw Power | +20% Contingency | Dominant Loads |
| :--- | :---: | :---: | :---: | :--- |
| `NOMINAL_IDLE` | 70% | 2.35 W | 2.82 W | ADCS (0.90 W), OBC (0.55 W), Heaters (0.40 W) |
| `WILDFIRE_IMAGING` | 12% | 11.45 W | 13.74 W | Payload + Compute (7.50 W), ADCS (2.40 W), OBC (0.85 W) |
| `S_BAND_DOWNLINK` | 10% | 10.30 W | 12.36 W | S-Band TX (6.50 W), ADCS (2.20 W), OBC (0.75 W) |
| `UHF_BEACON_TX` | 8% | 5.65 W | 6.78 W | UHF TX (3.50 W), ADCS (0.90 W), OBC (0.60 W) |

- **Orbit-Average Load (Raw / +20% Contingency):** `4.50 W` / **`5.40 W`** (`8.50 Wh/orbit`)
- **Peak Mode Load (Raw / +20% Contingency):** `11.45 W` / **`13.74 W`**
- **Required Solar Energy / Orbit** *(incl. battery round-trip loss)*: **`8.86 Wh/orbit`**

### Solar Array Comparison (EOL @ 500 km)

| Configuration | Eq. Sunlit Faces | Sunlit Bus Power (BOL / EOL) | Orbit Energy Gen (BOL / EOL) | Orbit-Avg EOL | EOL Margin | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Config A:** 3U Body-Mounted Only (4 sides) | 1.15 | 7.67 W / 6.76 W | 7.52 Wh / 6.62 Wh | 4.21 W | **-25.2%** | DEFICIT |
| **Config B (Baseline):** 3U Body + 2× Deployable 3U Wings | 2.46 | 16.41 W / 14.47 W | 16.08 Wh / 14.17 Wh | 9.00 W | **+59.9%** | **PASS** |

> **Architectural Decision:** Config A (body-mounted only) cannot sustain continuous active 3U wildfire imaging + S-band downlink (`-25.2%` deficit). **Config B (body + 2× single-sided deployable 3U wings)** achieves **`+59.9%` EOL margin** while **Safe Mode (`2.46 W` incl. 20% contingency) remains `+1.75 W` power-positive even if the wings fail to deploy**.

### Battery Pack Sizing (`2S2P` 18650 Li-Ion)
- **Configuration:** 4× 18650 cells (Samsung 35E / LG MJ1 class, `3.4 Ah` @ `3.6 V` nom.) → **`7.2 V` nom (`6.0–8.4 V`), `6.8 Ah`, `48.96 Wh`**
- **Worst-Case Eclipse DoD:**
  - Idle + heaters (`1.96 Wh`): **`4.0%`**
  - Active eclipse w/ 6 min imaging (`3.06 Wh`): **`6.2%`** (target `<= 25%` → **PASS**)
- Keeping DoD well below 20% maximizes cycle life over 10,000+ LEO cycles (2–3 yr mission).

---

## 3. Per-Rail EPS Sizing Table (Feeds Phase 2 KiCad Design)

| Rail Name | Nominal Voltage | Connected Subsystems | Max Steady Load | LCL Trip Threshold | Stack Pins (`1.0 A` derated/pin) | Notes |
| :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| `VBAT_RAW` | `6.0–8.4 V` | Distribution / backup | `4.0 A` (bus) | Fuse / OCP | 4× (`H1-1..4`) | Post-RBF & post-deploy switches |
| `VBAT_SW_PAY` | `6.0–8.4 V` | Wildfire payload / compute | `2.0 A` (`3.5 A` pk) | `3.5 A` | 4× (`H1-5..8`) | Isolated LCL, OBC-commanded |
| `5V_SW_PAY` | `5.0 V` | Payload camera / compute | `2.0 A` (`3.5 A` pk) | `3.5 A` | 4× (`H1-9..12`) | Synchronous buck, low ripple |
| `5V_SW_COMMS` | `5.0 V` | S-band TX PA (`~6.5 W` DC) | `1.3 A` (`1.8 A` pk) | `1.8 A` | 2× (`H1-13..14`) | RF-filtered, switched for pass |
| `5V_SW_ADCS` | `5.0 V` | Magnetorquers / RW driver | `1.0 A` (`1.5 A` pk) | `1.5 A` | 2× (`H1-15..16`) | Peak startup inrush tolerated |
| `3V3_AO` | `3.3 V` | Critical supervisor / RF RX | `0.2 A` (`0.5 A` pk) | `0.6 A` | 2× (`H1-17..18`) | Always-on post-inhibit |
| `3V3_SW_OBC` | `3.3 V` | Main OBC MCU + memory | `0.4 A` (`0.8 A` pk) | `1.0 A` | 2× (`H1-19..20`) | Power-cycled by EPS WDT |
| `3V3_SW_ADCS` | `3.3 V` | ADCS MCU, IMU, Mag | `0.3 A` (`0.6 A` pk) | `0.8 A` | 2× (`H1-21..22`) | Clean analog/sensor supply |
| `3V3_SW_COMMS` | `3.3 V` | UHF transceiver & logic | `1.0 A` (`1.2 A` pk) | `1.3 A` | 2× (`H1-23..24`) | Duty-cycled UHF TX |

*(Note: Battery heater branch runs locally on the EPS/battery PCB off `VBAT` via dual redundant MOSFET + thermistor switches, never consuming PC/104 pins.)*
