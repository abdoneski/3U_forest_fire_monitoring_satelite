# Independent Engineering Gate Reviews (`docs/reviews/`)

Every hardware, firmware, and integration milestone in this project was audited by a **brand-new, independent, read-only `gate_auditor`** prior to phase sign-off. Whenever an audit reported any `[CRITICAL]` or `[MAJOR]` finding (`VERDICT: FAIL`), all defects were fixed and verified by a fresh re-audit until **`VERDICT: PASS`** (`0 [CRITICAL]`, `0 [MAJOR]`).

---

## Gate Summary Table

| Gate | Report | Final Revision / Scope | Audit Iterations | Final Verdict |
| :--- | :--- | :--- | :--- | :---: |
| **Gate 2 (EPS CDR)** | [`gate_2_eps_review.md`](gate_2_eps_review.md) | `01_eps` v2.1 (`6L`, `329` parts) + 2 actual-component SPICE decks | `FAIL` → `FAIL` → **`PASS`** | **PASS** (`0C / 0M / 6m`) |
| **Gate 3 (OBC CDR)** | [`gate_3_obc_review.md`](gate_3_obc_review.md) | `02_obc` v1.2 (`6L`, `133` parts) + WDT SPICE deck | `FAIL` → **`PASS`** | **PASS** (`0C / 0M / 5m`) |
| **Gate 4 (Full Stack CDR)** | [`gate_4_electrical_cdr_review.md`](gate_4_electrical_cdr_review.md) | `03_adcs`, `04_comms`, `05_payload_if`, `06_solar_panels` v1.1 + stack | `FAIL` → `FAIL` → **`PASS`** | **PASS** (`0C / 0M / 2m`) |
| **Gate 5 (FSW & SIL)** | [`gate_5_fsw_foundation_review.md`](gate_5_fsw_foundation_review.md) | Zero-malloc OBC/EPS C11, apps, `6/6` `ctest`, 3-orbit SIL | `FAIL` → `FAIL` → **`PASS`** | **PASS** (`0C / 0M / 2m`) |
| **Gate 6 (Final System)** | [`gate_6_final_system_review.md`](gate_6_final_system_review.md) | End-to-end `verify_all.py`, BOM/FAB pkg, ELFs, SIL, repo hygiene | **`PASS`** | **PASS** (`0C / 0M / 5m`) |

---

## Major Defects Caught & Fixed by Independent Audits

- **`01_eps` (v2.0 → v2.1):** Set `OVCSEL = 402 kΩ` (`5.7 V` clamp), `TPS26631PWP` `MODE=FLOAT` latch-off & `R_ILIM = 5.11 kΩ`, `TPS54560B` `EN` divider (`5.80 V` startup), pre-inhibit `MCP1703A` `3V3_REF` powering NTC comparators ratiometrically, corrected `LM393` cold-charge lockout polarity & `432 kΩ` Schmitt feedback, `SMAJ12A` inhibit TVS, `LT3652` `C_TIMER = 1 µF`, `SM712` CAN TVS, and actual-component SPICE verification.
- **`02_obc` (v1.1 → v1.2):** Moved all downstream OBC 3.3 V loads onto post-shunt `3V3_OBC_CORE` so `INA226` `R21` measures 100% of current; removed duplicate `I2C_EPS` backplane pull-ups; matched crystal load caps (`27 pF` / `18 pF`); fixed `stack_pinout.csv` `H1-1..4`; enforced `4.0 mm` `MH*` keep-outs and `1.600 mm` symmetric stackup.
- **`03_adcs`–`06_solar_panels` (v1.0 → v1.1):** Upgraded `03_adcs:U1` to `STM32G0B1CBT6` (dual `FDCAN` + 6× TIM PWM); replaced `04_comms:Y2` TCXO with passive `-40/+85 °C` `ABM8-16.000MHZ-D2Y-T`; added series `18 pF` DC blocks + `0.9 pF / 4.7 nH` lattice balun on `AT86RF233`; isolated `AX_PWRAMP_MON`; verified `05_payload_if:U2` against ST `DS13560` AF table + split `SPI_CAM_CS`; fixed `06_solar_panels:D11` to `Osram_BPW34S-SMD`.
- **`firmware/` (Gate 5 → 5R2):** Extracted `eps_logic.{h,c}` with pure-C `udiv_u32` (zero Cortex-M0+ `__aeabi_idiv`) and Beta-equation NTC LUT; inverted active-LOW `RBF_SENSE_N` / `DEPLOY_SW1..3_N` polarity; added `obc_reset_pulse`; enforced `csp_lite` `dlc<=8` & stream validation; enabled Cortex-M4F FPU `CPACR` + full `107`/`48`-entry vector tables + linker stack `ASSERT`s.

---

## Consolidated Non-Blocking Rev B `[MINOR]` Backlog

See [`gate_6_final_system_review.md`](gate_6_final_system_review.md) for the complete consolidated checklist covering:
- `01_eps`: `R110` ordering code (`RC0603FR-0747KL`), `J5..J8` connector MPNs, external `J4.4` NTC `B25/85=3950 K` procurement note, thermostat & `eps_buck_and_lcl.cir` comment updates, cold-pack `TPS54560B` startup characterization.
- `02_obc`: tighten `obc_wdt_reset.cir` upper assertion (`<= 280 ms`), optional cleanup of 7 detached `In4.Cu` slivers, document `TCA9535` POR-default inputs.
- `04_comms`: bump `R12` (`1k → 4.7k`) for `PC14` `< 3 mA` backup-domain limit.
- `05_payload_if`: verify mechanical stack clearance for `L1` (`SRP7050TA-6R8M`, `4.8–5.0 mm` vs `H3.5` label).
- `firmware/` & `systems/`: saturate `pay_lcl_trips` & `eps_logic.c:102` `l->fault_count` at `255U`; add reboot-restore & cooldown unit assertions; align example part names in `05_careful_cots_guidelines.md`.
