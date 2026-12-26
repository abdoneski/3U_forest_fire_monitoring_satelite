# Gate 3 CDR Review — On-Board Computer (`02_obc` v1.2)

- **Date:** 2026-12-26
- **Final Verdict:** **PASS** (`0 [CRITICAL]`, `0 [MAJOR]`, `5 [MINOR]` non-blocking hygiene notes)

## Independent Audit Chain
1. **Gate 3 Initial Audit:** [Gate 3 OBC CDR Auditor](conversation://3db9871b-ee01-4fdb-a07f-2a1d73dfe509) → `VERDICT: FAIL` (`1 [CRITICAL]`, `5 [MAJOR]`, `9 [MINOR]`)
   - Resolved in `02_obc` v1.2:
     - **`INA226` (`U7`) shunt `R21` fixed:** `3V3_SW_OBC` feeds ONLY input cap `C19`, `R21` (`0.02R_1206`), `U7.10` (`IN+`), and `TP2`; ALL downstream OBC 3.3 V loads (`U1..U13`, `OBC_VDDA`, pull-ups, `In4.Cu` pour) moved onto **`3V3_OBC_CORE`** so 100% of current traverses `R21`.
     - **Single `I2C_EPS` A-side pull-up coordination:** removed duplicate `I2C_EPS` pull-ups from OBC (single `3.3 kΩ` pair lives on `01_eps` `3V3_AO`).
     - **Crystal load caps matched to datasheet `CL`:** `Y1` (`16 MHz`, `CL=18 pF`) → `27 pF`; `Y2` (`32.768 kHz`, `CL=12.5 pF`) → `18 pF`.
     - **`stack_pinout.csv` `H1-1..4` (`VBAT_RAW`):** updated `dest_boards=COMMS` (`0` mismatches across 104 pins).
     - **`4.0 mm` radial `MH1..MH4` keep-outs** across all 6 copper layers (`4.070 mm` min filled zone clearance).
     - **Mirror-symmetric `1.600 mm` `2/2/1/1/2/2 oz` `Isola 370HR` ENIG stackup** + `0.40/0.20 mm` (`8.0:1` IPC Class 3) vias.
     - **`SM712` bidirectional `CAN1`/`CAN2` TVS**, `TCA9535` unused I/O pull-downs (`EXP_UNUSED_A/B`), `10 kΩ` cross-rail isolation on `RBF_SENSE_N` / `DEPLOY_SW1..3_N`, qualified passive MPNs, single-vendor `SoleSource` tags.
     - Cleaned `obc_wdt_reset.cir` (removed invalid `Ron=10` warning; `C_PF=33u` → `166 ms` pulse inside `120–280 ms` `TPS3823-33` spec).
2. **Gate 3R Re-Audit:** [Gate 3R OBC v1.2 CDR Re-Auditor](conversation://b993dc3e-f10b-4e87-85e2-7759a6266ed0) → **`VERDICT: PASS`** (`0 [CRITICAL]`, `0 [MAJOR]`)

## Verified Results
| Check | Result |
| :--- | :--- |
| Components / Routing / Widened Tracks | `133` parts / `263` routed / `404` widened / `0` misses |
| `kicad-cli` ERC / DRC / Unconnected / Parity | **`0E/0W` / `0E/0W` / `0` / `0E/0W`** |
| `obc_wdt_reset.cir` | `PASS` (`0` warnings, `t_timeout=1.623 s`, `pulse_ms=166 ms`) |
| `obc_pinout.csv` / `stack_pinout.csv` | `64/64` `U1` pins matched, `0` `H1`/`H2` mismatches |
| `CAN1` / `CAN2` / Vias / Lockfiles | `CAN1` un-term, `CAN2` `obc:R28` (`120 Ω`), `659/659` vias `0.40/0.20 mm`, `0` `~*.lck` |

## Non-Blocking `[MINOR]` Notes Tracked
- Active IC `Value` equals full orderable MPN on `U1`, `U6`, `U9` (`0` passive rows match `MPN == Value`).
- Tighten `obc_wdt_reset.cir` assertion upper bound (`pulse_ms <= 280.0`) on next sim edit.
- Optional cleanup of 7 small detached copper slivers on `In4.Cu` (`0` unconnected items).
- Document in firmware ICD that `TCA9535` `EXP_UNUSED_A/B` pins remain inputs (POR default).
- Sync `systems/04_electrical_icd.md` line 40 note (`I2C_SENS` pull-ups powered from post-shunt `3V3_OBC_CORE`).
