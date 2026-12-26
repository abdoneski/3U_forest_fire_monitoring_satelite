# 3U Wildfire-Monitoring CubeSat (LEO 500 km SSO)

Fabrication-ready **KiCad 10** electrical design packages, **`ngspice-47`** circuit simulations, and zero-malloc freestanding **C11 / ARM Cortex-M** flight firmware for a **3U LEO (400–600 km, nominal 500 km SSO)** wildfire-monitoring CubeSat.

## Architecture Summary

- **Form Factor & Stackup:** Standard **PC/104** (`90.17 × 95.89 mm`, `H1` + `H2` 2×26 Samtec ESQ `2.54 mm`, `MH1..MH4` M3 with `4.0 mm` radial keep-outs) plus 3U solar panel (`82.6 × 320.0 mm`). Mirror-symmetric `1.600 mm` **`Isola 370HR` ENIG** stackups (`2/2/1/1/2/2 oz` 6-layer on PC/104 boards; `2/2/2/2 oz` 4-layer on solar panels), IPC Class 3 `0.40/0.20 mm` (`8.0:1`) vias.
- **Power Baseline (Config B):** 3U body-mounted + 2× deployable 3U GaAs wings (`+59.9%` EOL energy margin @ 500 km), `2S2P` 18650 Li-Ion pack (`48.96 Wh`, `6.2%` worst-case active eclipse DoD), CDS Rev. 14.1 RBF + 3× deploy inhibits, `<0 °C` cold-charge lockout, Schmitt battery heaters, and eFuse/LCL rails.
- **Microcontrollers:** OBC `STM32L496RGT6` (`LQFP-64`, Cortex-M4F), EPS/ADCS/Payload IF `STM32G0B1CBT6` (`LQFP-48`, Cortex-M0+), COMMS `STM32L431CBT6` (`LQFP-48`, Cortex-M4F).
- **Redundant Buses:** Dual `CAN` backbone (`CAN1` terminated at `eps:R114` & `payload_if:R23`; `CAN2` terminated at `obc:R28` & `payload_if:R25`), isolated `I2C_EPS`/`I2C_SENS` (`TCA9517D`), `SPI`, and `UART`.

## Repository Layout

```text
cubesat/
├── systems/          # ConOps, power/link budgets, ICD, COTS rules, stack_pinout.csv, obc_pinout.csv
├── hardware/
│   ├── FAB_NOTES.md  # Stackup, laminate, finish, via, keep-out & conformal coat rules
│   ├── 01_eps/       # v2.1 6L EPS PCB, schematics, outputs/ (Gerbers, PDF, BOM, POS, 3D), sim/
│   ├── 02_obc/       # v1.2 6L OBC PCB, outputs/, sim/
│   ├── 03_adcs/      # v1.1 6L ADCS PCB, outputs/, sim/
│   ├── 04_comms/     # v1.1 6L COMMS PCB, outputs/, sim/
│   ├── 05_payload_if/# v1.1 6L Payload IF PCB, outputs/
│   └── 06_solar_panels/ # v1.1 4L 3U solar panel PCB, outputs/
├── firmware/         # Zero-malloc C11 OBC/EPS flight software, mission apps, tests, 3-orbit SIL
├── tools/            # Power/ICD checkers, KiCad builders/verifiers, SPICE runner, pinmap gen, verify_all.py
└── docs/reviews/     # Independent CDR gate reports (Gates 2–6) and Rev B [MINOR] backlog
```

## One-Command End-to-End Verification

Run the master verification suite from the repository root:

```bash
python3 tools/verify_all.py
```

This runs:
1. `tools/power_budget.py` — orbital geometry, energy balance, DoD, and safe-mode survival (`+59.9%` EOL margin, `6.2%` DoD).
2. `tools/check_icd.py` — PC/104 `104/104` pin allocation, `16` GND pins, `1.0 A/pin` derating (`0` violations).
3. `tools/verify_hardware.py` — `kicad-cli` ERC, DRC, unconnected items, schematic parity, `<0.01 mm` stack alignment, and `CAN1`/`CAN2` terminations across all 6 boards (`0E/0W` each).
4. `tools/run_spice_sims.py` — 5 `ngspice-47` decks (`eps_buck_and_lcl`, `eps_inhibit_and_cold_lockout`, `obc_wdt_reset`, `adcs_sunsensor_tia`, `comms_uhf_lpf`).
5. `tools/gen_pinmap.py --check` — sync check for `firmware/include/hw_pinmap_autogen.h` (`104` stack + `64` OBC pins).
6. Host CMake build & `ctest` (`6/6` tests including 3-orbit fault-injected SIL in `firmware/build_host/sil_telemetry.csv`).
7. Freestanding ARM cross-build (`obc_flight.elf` Cortex-M4F, `eps_supervisor.elf` Cortex-M0+, `-nostdlib -Wall -Wextra -Werror`) and `arm-none-eabi-nm` zero-heap audits (`0` dynamic allocation symbols).

## Scope Notes & Known Rev B Backlog

- **Flatsat HAL Backend:** `firmware/hal/hal_stm32.c` is a bounded-loop Flatsat bring-up HAL backend (no physical STM32 target hardware is attached in this workspace).
- **COMMS External RF PA:** `04_comms` exports `J4` (`RF_PA_EXT_4P`) on `5V_PA_BUS` for an external flight RF power amplifier module (see `systems/03_link_and_data_budget.md`).
- **CDR Gate Reports & Minor Notes:** See [`docs/reviews/`](docs/reviews/) for independent audit sign-offs (`gate_2_eps_review.md` through `gate_6_final_system_review.md`) and the consolidated non-blocking Rev B `[MINOR]` backlog.
