# Engineering Automation & Verification Tools (`tools/`)

Python scripts driving parametric system budgets, ICD validation, programmatic **KiCad 10** schematic/PCB generation, automated `kicad-cli` ERC/DRC/export verification, `ngspice-47` simulation runs, C header pinmap generation, and the master end-to-end verification pipeline.

---

## Script Reference

| Script | Role | Key Outputs / Assertions |
| :--- | :--- | :--- |
| [`verify_all.py`](verify_all.py) | **Master end-to-end suite** | Runs budgets, ICD, 6-board KiCad verify, 5 SPICE decks, pinmap sync, host CMake + 6/6 `ctest`, ARM CMake + zero-heap `nm` audit |
| [`power_budget.py`](power_budget.py) | Orbital power & battery model | Verifies Config B EOL margin (`>=20%`: `+59.9%`), active DoD (`<=25%`: `6.2%`), body-only safe-mode margin (`+1.75 W`) |
| [`check_icd.py`](check_icd.py) | PC/104 `stack_pinout.csv` validator | Checks `104/104` pins, `>=12` GND (`16`), `1.0 A/pin` rail derating, required signals (`0` violations) |
| [`kicad_builder.py`](kicad_builder.py) | Shared KiCad 10 synthesis engine | Loads official `.kicad_sym`/footprints, builds `1.600 mm` mirror-symmetric stackups, places, routes, widens power/HV tracks, adds `4.0 mm` `MH*` keep-outs, exports PDF/BOM/POS/Gerbers/3D PNGs |
| [`gen_eps.py`](gen_eps.py) | Generates `hardware/01_eps/` | EPS v2.1 (`6L`, `329` comps, dual-stage CDS inhibits, MPPT, heaters, LCLs, supervisor MCU) |
| [`gen_obc.py`](gen_obc.py) | Generates `hardware/02_obc/` + `systems/obc_pinout.csv` | OBC v1.2 (`6L`, `133` comps, `STM32L496RGT6`, dual FRAM/NOR, `INA226` `3V3_OBC_CORE` shunt, WDT) |
| [`gen_adcs.py`](gen_adcs.py) | Generates `hardware/03_adcs/` | ADCS v1.1 (`6L`, `100` comps, `STM32G0B1CBT6`, sensors, TIA, `3× DRV8837`, RW interface) |
| [`gen_comms.py`](gen_comms.py) | Generates `hardware/04_comms/` | COMMS v1.1 (`6L`, `102` comps, `STM32L431CBT6`, `AX5043` + LPF, `AT86RF233` + balun, `5V_PA_BUS`/`J4`) |
| [`gen_payload_if.py`](gen_payload_if.py) | Generates `hardware/05_payload_if/` | Payload IF v1.1 (`6L`, `88` comps, `TPS54560B`, `STM32G0B1CBT6`, `20P` headers, dual CAN term) |
| [`gen_solar_panels.py`](gen_solar_panels.py) | Generates `hardware/06_solar_panels/` | 3U Solar Panel v1.1 (`4L`, `28` comps, 7 GaAs cells, diodes, `BPW34S`, NTC, MTQ pass-thru) |
| [`verify_hardware.py`](verify_hardware.py) | Cross-board KiCad 10 verifier | Runs `kicad-cli` ERC/DRC/parity (`0E/0W`, `0` unconn) on all 6 boards + `<0.01 mm` stack alignment + `CAN1`/`CAN2` `120 Ω` termination count |
| [`run_spice_sims.py`](run_spice_sims.py) | Batch `ngspice-47` runner | Executes all 5 `.cir` decks in `hardware/*/sim/`, parses `SIM_RESULT:` & `MEAS_` metrics |
| [`gen_pinmap.py`](gen_pinmap.py) | ICD → C header generator | Emits [`firmware/include/hw_pinmap_autogen.h`](../firmware/include/hw_pinmap_autogen.h) from `stack_pinout.csv` + `obc_pinout.csv` (supports `--check` CI mode) |

---

## Common Workflows

### Run Everything (Recommended)
```bash
python3 tools/verify_all.py
```

### Regenerate a PCB Board & Sync Firmware Pinmap
```bash
# Example: regenerate OBC + systems/obc_pinout.csv, sync C header, verify
python3 tools/gen_obc.py
python3 tools/gen_pinmap.py
python3 tools/verify_hardware.py
```

### Run Only SPICE Simulations
```bash
python3 tools/run_spice_sims.py
```

*Requires KiCad 10 (`kicad-cli` + Python `pcbnew`) for `gen_*.py` and `verify_hardware.py`, and `ngspice` for `run_spice_sims.py`. `power_budget.py`, `check_icd.py`, and `gen_pinmap.py` use only the Python standard library.*
