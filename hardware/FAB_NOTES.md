# PCB Fabrication Notes — 3U Wildfire-Monitoring CubeSat

Applies to all 5 PC/104 stack boards (`01_eps`, `02_obc`, `03_adcs`, `04_comms`, `05_payload_if`) and `06_solar_panels`.

## Stackup & Laminate
- **Material:** **Isola 370HR** (high-$T_g \ge 170\,^\circ\text{C}$, low-outgassing FR-4 laminate per NASA ASTM E595 screening guidance)
- **Finished board thickness:** `1.60 mm ± 10%` (PC/104 standard)
- **PC/104 Stack Boards (`01_eps`–`05_payload_if`) — Mirror-Symmetric 6-Layer Stackup (`2/2/1/1/2/2 oz`):**
  - `F.Cu` (`0.070 mm` / **2 oz**): Top components, power & H-preferred routing
  - `In1.Cu` (`0.070 mm` / **2 oz**): **Unbroken solid `GND` plane** (zero routed signal tracks)
  - `In2.Cu` (`0.035 mm` / 1 oz): Inner signal layer 1 (H-preferred)
  - `In3.Cu` (`0.035 mm` / 1 oz): Inner signal layer 2 (V-preferred)
  - `In4.Cu` (`0.070 mm` / **2 oz**): Power plane pour (`VBAT_RAW` / `3V3_OBC_CORE` / `3V3_SW_*` / `5V_SW_PAY`) + sparse H overflow
  - `B.Cu` (`0.070 mm` / **2 oz**): Bottom components, power & V-preferred routing
  - Dielectrics: `0.180 mm` prepreg / `0.330 mm` core / `0.200 mm` prepreg / `0.330 mm` core / `0.180 mm` prepreg + `2 × 0.015 mm` solder mask = **`1.600 mm` exact** finished thickness
- **Solar Panels (`06_solar_panels`) — Mirror-Symmetric 4-Layer Stackup (`2/2/2/2 oz`):**
  - `F.Cu` (`0.070 mm` / **2 oz**), `In1.Cu` (`0.070 mm` / **2 oz** `GND`), `In2.Cu` (`0.070 mm` / **2 oz** power), `B.Cu` (`0.070 mm` / **2 oz**)
  - Dielectrics: `0.210 mm` prepreg / `0.870 mm` core / `0.210 mm` prepreg + `2 × 0.015 mm` solder mask = **`1.600 mm` exact** finished thickness

## Surface Finish, Solder Mask & Silkscreen
- **Surface finish:** **ENIG** (Electroless Nickel Immersion Gold) — **no HASL/pure tin** (prevents tin-whisker growth in LEO vacuum).
- **Solder mask:** LPI green (matte black permitted on `06_solar_panels` non-cell margin), `0.015 mm` nominal thickness, IPC-SM-840 Class 3 compatible.
- **Silkscreen:** White LPI ink, high-contrast board identification and revision only (component references on `F.Fab`/`B.Fab` for assembly drawings).
- **Via treatment:** Tent vias under conformal coat where appropriate; thermal vias under QFN/PowerPAD packages filled/tented on bottom per assembly house guidance.

## Design Rules & Cleanliness
- **Minimum trace/space:** `0.10 mm` / `0.10 mm` (signal); power trunks automatically widened up to `0.50 mm` (`POWER`) and `0.80 mm` (`HV_VBAT`) with `0.15 mm` / `0.25 mm` target clearances.
- **Minimum via:** `0.40 mm` pad / `0.20 mm` drill (IPC Class 3 `8.0:1` aspect ratio @ `1.60 mm` thickness; annular ring `0.10 mm` >= `0.10 mm` rule).
- **Mounting holes:** `MH1..MH4` NPTH `3.2 mm` (M3 standoffs), **`4.0 mm` radial copper keep-out enforced across all copper layers**.
- **KiCad 10 ERC/DRC Waiver Notes:** Default KiCad 10 non-electrical warnings (`single_global_label`, `four_way_junction`, `simulation_model_issue`, `footprint_filter`, `missing_courtyard`, `track_not_centered_on_via`, `tuning_profile_track_geometries`, `footprint_filters_mismatch`, `footprint_type_mismatch`) are left at KiCad defaults; schematic symbols are generated from official KiCad 10 `.kicad_sym` libraries and cross-verified by independent CDR audits.
- **Conformal coating:** Apply space-grade acrylic/silicone conformal coat (`Arathane 5750` or `Humiseal 1B73`) **post-test**, masking `H1`/`H2`, SMA connectors, test points, optical sensors, and `J` headers.
- **Thermal/Vacuum bakeout:** 24 h bakeout at `+85 °C` under vacuum before flight integration to minimize molecular outgassing near optical/IR payload.
