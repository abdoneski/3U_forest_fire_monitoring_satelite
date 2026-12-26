# 04 — Master Electrical Interface Control Document (ICD)

## 1. Mechanical PCB Envelope & Stack Order (PC/104)
- **Form Factor:** PC/104 CubeSat standard, **`90.17 × 95.89 mm`** nominal (`~90 × 96 mm`), `1.6 mm` nominal thickness (high-$T_g$ 4- or 6-layer PCB).
- **Stacking Connector:** 104-pin Samtec ESQ/SSQ-style header — **`H1` (52 pins, 2×26)** + **`H2` (52 pins, 2×26)**, `2.54 mm` pitch, derated at **`1.0 A/pin`** max under LEO vacuum/thermal cycling.
- **Mounting Holes:** 4× corner M3 mounting standoffs (`4.0 mm` radial copper keep-out around each hole; tie to chassis only via controlled ground/bleed strategy below).
- **Recommended 3U Vertical Stack Order** (from zenith `-Z` / deployer foot to nadir `+Z` / optical aperture):
  1. **Battery Pack + EPS Board** (center-of-mass stability, shortest path to solar harnesses & RBF/umbilical)
  2. **OBC (C&DH) Board** (adjacent to EPS for shortest watchdog & `I2C_EPS` lines)
  3. **ADCS Board** (magnetometer mounted away from high-current EPS/MTQ traces)
  4. **COMMS Board** (RF shield cans, short coax to UHF & S-band antennas)
  5. **Wildfire Payload Interface Board** → Optical/IR Camera & Baffle (nadir face)

---

## 2. Power Bus Architecture & Rules
- **Source of Truth:** Complete pin allocation is locked in [`stack_pinout.csv`](stack_pinout.csv) and verified automatically by [`tools/check_icd.py`](../tools/check_icd.py) (`104/104` pins, **`16` GND pins**, zero conflicts).
- **Safety Inhibits (CDS Rev. 14.1):**
  - `RBF_SENSE_N` + 3× series mechanical rail deployment switches (`DEPLOY_SW1_N`, `DEPLOY_SW2_N`, `DEPLOY_SW3_N`) mechanically disconnect the `2S2P` battery pack from every spacecraft bus until deployment.
  - Deployable burn-wires (`BURN_ANT_EN`, `BURN_SOL_EN`) require **dual independent inhibits**: `EPS` MCU high-side `AO3401A` arming gate (`BURN_*_ARM`) + `OBC` MCU low-side `AO3400A` fire command (`BURN_*_EN`), both gated by independent FRAM-persisted `>= 1800 s` (`30 min`) timers and upstream mechanical `RBF`/deploy-switch bus inhibit.
- **Inrush & SEL Protection:** Every switched rail (`3V3_SW_*`, `5V_SW_*`, `VBAT_SW_PAY`) passes through an **eFuse / Latching Current Limiter (LCL)** with soft-start slew control (`< 5 ms` ramp) to prevent collapsing `VBAT_RAW` on subsystem turn-on.
- **Pin Allocation Summary (`stack_pinout.csv`):**
  - `PWR`: **28 pins** (`VBAT_RAW`×4, `VBAT_SW_PAY`×4, `5V_SW_PAY`×4, `5V_SW_COMMS`×2, `5V_SW_ADCS`×2, `3V3_AO`×2, `3V3_SW_OBC`×2, `3V3_SW_ADCS`×2, `3V3_SW_COMMS`×2, `UMB_CHG_POS`×2, `UMB_CHG_NEG`×2)
  - `GND`: **16 pins** (8 on `H1`, 8 on `H2`, distributed next to power and high-speed SPI groups)
  - `BUS`: **28 pins** (`CAN1`, `CAN2`, `I2C_EPS`, `I2C_SENS`, `SPI_COMMS`, `SPI_PAY`, `SPI_ADCS`, `UART_COMMS`, `UART_ADCS`, `UART_PAY`, `UART_DBG`)
  - `CTRL`: **14 pins** (watchdogs, resets, burn-wire enables, IRQs, `PPS_SYNC`, `PAY_EN_CMD`, `EPS_ALERT_N`, `BAT_HEATER_EN`)
  - `SAFE`: **4 pins** (`RBF_SENSE_N`, `DEPLOY_SW1_N..3_N`)
  - `DBG`: **6 pins** (`SWD_OBC_*`, `SWD_EPS_*`, `UMB_UART_*`)
  - `ANA`: **2 pins** (`THERM_SOL_X`, `THERM_PAY_BAY`)
  - `SPARE` / `RESERVED`: **6 pins** (`SPARE_1..4`, `RESERVED_1..2`)

---

## 3. Internal Bus Protocol & Electrical Rules

| Bus | Logic / Physical | Speed | Pull-Up / Termination | Fault Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **`CAN1` (Primary)** | 3.3 V CAN (`SN65HVD230`/`TCAN332`) | `500 kbps` – `1 Mbps` | `120 Ω` termination **only at physical stack ends** (EPS & Payload IF) | Dominant-timeout transceiver; `libcsp` framing w/ CRC32 |
| **`CAN2` (Redundant/Pay)** | 3.3 V CAN | `1 Mbps` | `120 Ω` at OBC & Payload IF | Isolated fallback from `CAN1` |
| **`I2C_EPS` / `I2C_SENS`** | 3.3 V Open-Drain | `100` / `400 kHz` | Buffered via `TCA9517D`: **single `3.3 kΩ` pull-up pair on backplane A-side** (EPS `I2C_EPS` on `3V3_AO`; OBC `I2C_SENS` on post-shunt `3V3_OBC_CORE`); local `3.3 kΩ` pull-ups on each B-side segment | Hot-swap / stuck-bus isolation (`EN` control); firmware 9-clock recovery + rail power-cycle |
| **`SPI_COMMS` / `PAY` / `ADCS`** | 3.3 V Push-Pull | `1–10 MHz` | `33 Ω` series source dampers near master | Keep adjacent to `GND` pins; CS pulled high at slave |
| **`UART_*`** | 3.3 V Push-Pull | `115.2 kbps` – `921.6 kbps` | `100 kΩ` weak pull-down/up to avoid floating RX | Series ESD/current-limit resistor (`100–330 Ω`) across board borders |

- **No Back-Powering Rule:** Never connect an unpowered subsystem I/O pin directly to an always-on powered output without high-impedance isolation, series current limiting, or level-shifting buffers (`SN74LVC`/open-drain), because clamping diodes will back-power latched subsystems and defeat LCL isolation.

---

## 4. Grounding, Bonding & Hybrid CFRP/Al Chassis Rules
Consistent with [structure_cube.pdf](../docs/00_baseline/structure_cube.pdf) (3U hybrid CFRP panels + aluminum rails):
1. **Single-Point Chassis Reference:** Tie internal digital/power `GND` to the aluminum structural rails at a **single star bond point** (on the EPS board) via a **parallel `1 MΩ` bleed resistor + `10 nF` RF bypass cap** (prevents DC ground loops across standoffs while bleeding electrostatic charge in LEO plasma and shunting RF noise).
2. **Optical Payload Partitioning:** Separate high-current switching returns (`5V_SW_PAY`, `VBAT_SW_PAY`, MTQ H-bridges) from sensitive optical sensor analog ground and magnetometer sensing loops.
3. **Galvanic Isolation:** Preserve insulating washers/bushings at CFRP-to-aluminum mechanical interfaces per `structure_cube.pdf` so structural carbon fiber is never relied on as a current return path.

---

## 5. Automated Verification
Run after **any** edit to `systems/stack_pinout.csv`:
```bash
python3 tools/check_icd.py
```
Last verified result: **`104/104` pins, `16` GND pins, `11/11` power rails within `1.0 A/pin` derating, `0` violations**.
