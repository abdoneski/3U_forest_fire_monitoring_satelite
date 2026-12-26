# 05 — Careful COTS & Space-Grade PCB Design Guidelines

Distilled from [SinclairDyer2013](../docs/03_papers_circuits/SinclairDyer2013_Radiation_Effects_COTS_SmallSats.pdf), [Pajusalu2014](../docs/03_papers_circuits/Pajusalu2014_ESTCube1_EPS_Design_Testing.pdf), [structure_cube.pdf](../docs/00_baseline/structure_cube.pdf), and **ECSS-Q-ST-70-12C** design principles. Apply this checklist during every KiCad schematic review (Gates 2–4).

---

## 1. "Careful COTS" Radiation & Fault Tolerance (400–600 km LEO)
Target LEO Total Ionizing Dose (TID) is typically **< 5–15 krad(Si)** over 2–3 years with aluminum/CFRP shielding (well below the ~30 krad threshold identified in Sinclair & Dyer 2013 for rational COTS use). Focus circuit design on **Single-Event Effects (SEU/SEL)** rather than expensive rad-hard silicon:

1. **LCL / eFuse on Every Subsystem Rail:** Every switched rail powering COTS CMOS ICs **must** have hardware current limiting and autonomous or OBC-commanded power-cycle reset to clear destructive **Single-Event Latchups (SEL)**.
2. **Independent External Hardware Watchdog:** Every MCU (`EPS`, `OBC`, `COMMS`, `ADCS`) must have an external RC-clocked watchdog IC (cannot be disabled in firmware) that forces a hardware reset or power-cycle if heartbeats stop.
3. **Radiation-Resilient Non-Volatile State:** Store boot counters, CDS deployment timers, mode state, and critical FDIR configs in **FRAM or MRAM** (e.g., `CY15B104Q`, `MR25H40`) using dual-copy CRC32 records — avoid frequent writes to internal Flash/EEPROM.
4. **No Single-Point Logic Shorts:** Use bus buffers/isolators on `I2C` (`TCA9511A`/`LTC4311`), dominant-timeout transceivers on `CAN`, and series damping/isolation resistors on inter-board `UART`/`SPI` lines so one latched slave cannot hang the whole stack.
5. **Brownout & Safe-State Pull Resistors:** Every active-low reset, burn-wire MOSFET gate, and LCL enable must have a **hard physical pull-up or pull-down resistor** so outputs stay in a safe OFF state while MCUs are in reset or unpowered.

---

## 2. Component Selection & Derating Policy

| Component Type | Allowed / Preferred Parts | Forbidden in Vacuum | Electrical Derating Rule |
| :--- | :--- | :--- | :--- |
| **Capacitors** | C0G/NP0 (timing, RF, analog), X7R MLCC (flex-term on ≥0805), solid polymer / derated solid tantalum | **Liquid/wet electrolytic**, non-hermetic wet tantalum (boil/vent/bulge in vacuum) | Voltage **`<= 50%`** of rated (60% max for MLCC); note DC-bias derating on X7R! |
| **Resistors** | Thick/thin film automotive/industrial (AEC-Q200) | Carbon composition | Power **`<= 50%`** of rated (vacuum eliminates convection cooling!) |
| **MOSFETs / Switches** | Logic-level industrial/auto power MOSFETs, eFuses (`TPS2592x`, `LTC4368`) | Marginal $V_{GS}$ enhancement parts without full turn-on margin | $V_{DS} \le 70\%$, $I_D \le 60\%$ (with thermal conduction plane) |
| **Inductors (MPPT/Buck)** | Shielded ferrite/composite power inductors (low EMI) | Unshielded drum coils near magnetometer/RF | $I_{sat} \ge 1.4 \times I_{pk}$; verify saturation temp margin |
| **Crystal / Oscillators** | Industrial CMOS/MEMS oscillators, matched low-ESR crystals | Loose through-hole HC-49 cans without staking | Verify startup margin at `-40 °C` to `+85 °C` |
| **Temperature Grade** | Minimum **`-40 °C` to `+85 °C`** (prefer `+105/+125 °C` for power ICs) | Commercial `0 °C` to `+70 °C` parts | Thermal analysis + copper heatsinking assuming conduction only |
| **Connectors** | Gold-plated Samtec ESQ/PC-104, keyed locking headers (Molex PicoLock/Harwin Gecko) | Friction-only consumer ribbon/USB headers | Stake tall/heavy connectors; `<= 1.0 A/pin` derating on PC/104 |

---

## 3. PCB Stackup, Materials & Vacuum Layout Rules
1. **Laminate & Outgassing:** Specify **high-$T_g$ FR4** (e.g., Isola 370HR, $T_g \ge 170\,^\circ\text{C}$) or polyimide; ensure all PCBs, adhesives, staking compounds, and conformal coatings meet **`TML < 1.0%` and `CVCM < 0.1%`** (critical to protect the cold wildfire optical sensor from condensation per [structure_cube.pdf](../docs/00_baseline/structure_cube.pdf)).
2. **Surface Finish:** **ENIG** (flat, reliable, corrosion-resistant, solderable across storage) — avoid pure tin (tin-whisker risk in vacuum).
3. **Copper Weight & Balancing:** Symmetric stackups (4- or 6-layer) with balanced copper pours on every layer to prevent board warping during thermal cycling (`-65 °C` to `+125 °C` external envelope; internal avionic target `-20 °C` to `+60 °C`). Use **2 oz copper** on EPS power layers where current/thermal conduction requires it.
4. **Clearance & Creepage (Vacuum / Paschen Margin):** Even at low voltage (`<= 8.4 V`), enforce **`>= 0.25 mm`** trace clearance on high-energy battery nets (`VBAT`) and `>= 0.50 mm` where exposed pre-coating near edges/mounts; never route battery rails close to chassis holes.
5. **Thermal Paths:** Because there is **zero air convection in LEO**, every switching converter, LCL, PA, and MCU requires solid copper pours + dense **thermal via arrays** connected to internal ground/power planes.
6. **External Interface Protection:** Place **TVS/ESD diodes** on every line leaving the chassis (solar panels, umbilical charging/UART, external thermistors, deployment switches).
7. **Bring-Up Test Points:** Include labeled SMD test points (and current-shunt jumpers where helpful) on every power rail, `GND`, reset line, watchdog kick, `CAN`, and `I2C` bus for Phase 6 Flatsat bring-up and oscilloscope verification.
8. **Vibration Mitigation:** Keep heavy components (`> 5 g`, inductors, large caps, battery holders) away from the high-deflection center of the PCB; stake tall parts with low-outgassing RTV/epoxy (e.g., Nusil CV-1142 / 3M Scotch-Weld 2216 class).

---

## 4. Gate Review Checklist (Use Before Every Board CDR)
- [ ] All MCUs have external hardware watchdog + safe reset pull resistors.
- [ ] Every switched rail has soft-start + LCL/eFuse + current/voltage telemetry (`INA226`/`INA3221`).
- [ ] Zero wet electrolytic caps; MLCC voltage & DC-bias derated `<= 50–60%`.
- [ ] Zero back-powering paths across board connectors.
- [ ] PC/104 pinout matches `systems/stack_pinout.csv` (`check_icd.py` passes).
- [ ] KiCad ERC & DRC pass with **0 errors**.
- [ ] BOM specifies `-40/+85 °C` (or wider) parts and flags any sole-source IC risk.
