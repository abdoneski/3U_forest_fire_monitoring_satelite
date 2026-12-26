# Gate 5 CDR Review — Flight Software & EPS Supervisor

- **Date:** 2026-12-26
- **Final Verdict:** **PASS** (`0 [CRITICAL]`, `0 [MAJOR]`, `2 [MINOR]` non-blocking coverage/saturation notes)

## Independent Audit Chain
1. **Gate 5 Initial Audit:** [Gate 5 Firmware Foundation Auditor](conversation://45a16d3a-9763-45a1-9df7-60280ba720fa) → `VERDICT: FAIL` (`4 [CRITICAL]`, `6 [MAJOR]`, `11 [MINOR]`)
   - Resolved: extracted `eps_fw/eps_logic.{h,c}` with ratiometric NTC mV-to-deci-°C LUT + pure-C `udiv_u32` (zero `__aeabi_idiv`), `OBC_WDT_KICK` edge reset, RBF/deploy-gated FRAM-persisted `burn_timer_s`, deferred LCL retry on low VBAT + 2nd-fault latch, `pay_veto` default-HIGH; updated `mode_fdir.c` (`10 s` brownout, `-10 °C` under-temp, `3×` WDT resets, immediate FRAM persist after deploy burns, ground-gated SAFE exit for latch/fault reasons, incomplete deploy/detumble restoration); updated `csp_lite.c` (`dlc <= 8`, stream `{src,dst,id}` validation, orphan `MORE` rejection, `500 ms` timeout); linked `apps/{adcs_ctrl,comms_mgr,wildfire_mgr}.c` into `obc_flight.elf` with FPU `SCB->CPACR` enabled before `main()`; expanded full peripheral vector tables (`107` / `48` entries) + `__DSB()` + `_Min_Stack_Size` `ASSERT`s; honestly scoped `hal_stm32.c` as bounded-loop Flatsat bring-up HAL backend.
2. **Gate 5R Re-Audit:** [Gate 5R Firmware & SIL Re-Auditor](conversation://cccf440c-2422-41e5-89c6-7c497204eadc) → `VERDICT: FAIL` (`0 [CRITICAL]`, `2 [MAJOR]`, `6 [MINOR]`)
   - Resolved: inverted active-LOW `RBF_SENSE_N` / `DEPLOY_SW1..3_N` polarity in `eps_supervisor.c` and `main_obc.c` + fail-safe HIGH default in `hal_stm32.c`; added `obc_reset_pulse` flag so `OBC_RST_DRV` fires only on actual timeout; tightened NTC LUT to exact Beta-equation points (`+45 °C = 452 mV`, `-20 °C = 2619 mV`, `-10 °C = 2244 mV`, `+18 °C = 1103 mV`, `+40 °C = 535 mV`); added `RAIL_VBAT_PAY` retry cooldown to `pay_veto`; changed `detumble_hold_s` to `float`; persisted `pay_lcl_trips` in `fram_state_t`.
3. **Gate 5R2 Final Verification Audit:** [Gate 5R2 Firmware Final Auditor](conversation://c9f38ae8-58a1-4b5b-a7a9-327c1f2bb936) → **`VERDICT: PASS`** (`0 [CRITICAL]`, `0 [MAJOR]`)

## Verified Build & Test Matrix
| Check | Result |
| :--- | :--- |
| `python3 tools/gen_pinmap.py --check` | PASS (`104` stack + `64` OBC pins) |
| Host `ctest` (`-Wall -Wextra -Werror`) | **6/6 PASS** (`0.05 s`) — `test_fram_crc`, `test_csp_packets`, `test_i2c_recovery`, `test_fdir_modes`, `test_eps_supervisor`, `test_orbital_sil` |
| `firmware/build_arm/obc_flight.elf` (Cortex-M4F, `-nostdlib`) | `text=4052 B`, `data=4 B`, `bss=9460 B` (`0` warnings, `0` undefined, `0` heap symbols) |
| `firmware/build_arm/eps_supervisor.elf` (Cortex-M0+, `-nostdlib`) | `text=2992 B`, `data=4 B`, `bss=944 B` (`0` warnings, `0` undefined, `0` heap symbols) |
| 3-Orbit SIL (`sil_telemetry.csv`, `17,040 s`) | `0` rows `tbat<0 C && charge_ok==1`; `0` rows `t<2700 s && RF TX>0`; sun-glint rejected; wildfire alert + S-band tile delivered; all 5 faults passed |

## Non-Blocking `[MINOR]` Notes Tracked
- Saturate `pay_lcl_trips` increment at `255U` in `mode_fdir.c` (latching already prevents re-enable).
- Add explicit reboot-restore assertion for `pay_lcl_trips` in `test_fdir_modes.c` and standalone `RAIL_VBAT_PAY` cooldown check in `test_eps_supervisor.c`.
