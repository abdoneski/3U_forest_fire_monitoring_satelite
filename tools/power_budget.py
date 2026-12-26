#!/usr/bin/env python3
"""Parametric orbital power & battery budget for the 3U Wildfire-Monitoring CubeSat.

Compares:
  - Config A: 3U Body-Mounted Solar Panels only (4 long faces)
  - Config B: 3U Body + 2x Single-Sided Deployable 3U Wings (3 coplanar faces)

Exit code:
  0 if Config B meets orbit-average energy margin >= 20% and eclipse DoD <= 25%.
  1 otherwise.
"""

from __future__ import annotations

import math
import sys

# Physical & orbital constants
R_EARTH_KM = 6371.0
MU_EARTH_KM3_S2 = 398600.4418
SOLAR_CONSTANT_W_M2 = 1361.0  # AM0 at 1 AU

# Triple-junction GaAs cell parameters (e.g., 3G30A-class ~30.18 cm^2/cell)
CELL_AREA_M2 = 30.18e-4
CELLS_PER_3U_FACE = 7  # standard 3U side packing (211.26 cm^2)
FACE_AREA_M2 = CELLS_PER_3U_FACE * CELL_AREA_M2
EFF_BOL = 0.295
EFF_EOL = 0.260  # after LEO UV/radiation/thermal degradation (2-3 yr)
TEMP_FACTOR = 0.92  # derating at elevated sunlit panel temperature (~60 C)
MPPT_EFF = 0.90  # standalone DMPPT converter efficiency (ref: Pajusalu2014)
BAT_ROUND_TRIP_EFF = 0.90  # Li-Ion charge/discharge efficiency
PATH_LOSS_FACTOR = 0.95  # harness, blocking diodes, LCL sensing drops

# 2S2P 18650 Li-Ion pack (e.g., 4x Samsung 35E / LG MJ1 class, 3.4 Ah/cell @ 3.6 V nom)
BAT_CELL_V_NOM = 3.6
BAT_CELL_AH = 3.4
BAT_SERIES = 2
BAT_PARALLEL = 2
BAT_V_NOM = BAT_CELL_V_NOM * BAT_SERIES  # 7.2 V
BAT_V_MIN = 3.0 * BAT_SERIES  # 6.0 V
BAT_V_MAX = 4.2 * BAT_SERIES  # 8.4 V
BAT_CAP_AH = BAT_CELL_AH * BAT_PARALLEL  # 6.8 Ah
BAT_ENERGY_WH = BAT_V_NOM * BAT_CAP_AH  # 48.96 Wh

# Design targets
MIN_ENERGY_MARGIN_PCT = 20.0
MAX_ECLIPSE_DOD_PCT = 25.0
CONTINGENCY = 1.20  # +20% system power contingency


def orbit_params(altitude_km: float) -> tuple[float, float, float]:
    """Return (period_min, worst_case_eclipse_min, sunlit_min) for circular LEO."""
    r = R_EARTH_KM + altitude_km
    period_s = 2.0 * math.pi * math.sqrt((r**3) / MU_EARTH_KM3_S2)
    rho_rad = math.asin(R_EARTH_KM / r)  # Earth angular half-angle
    eclipse_frac = (2.0 * rho_rad) / (2.0 * math.pi)
    period_min = period_s / 60.0
    eclipse_min = period_min * eclipse_frac
    sunlit_min = period_min - eclipse_min
    return period_min, eclipse_min, sunlit_min


def solar_generation(effective_sunlit_faces: float) -> tuple[float, float]:
    """Return (sunlit_bus_power_bol_w, sunlit_bus_power_eol_w) after MPPT & path losses."""
    per_face_bol = SOLAR_CONSTANT_W_M2 * FACE_AREA_M2 * EFF_BOL * TEMP_FACTOR
    per_face_eol = SOLAR_CONSTANT_W_M2 * FACE_AREA_M2 * EFF_EOL * TEMP_FACTOR
    p_bol = per_face_bol * effective_sunlit_faces * MPPT_EFF * PATH_LOSS_FACTOR
    p_eol = per_face_eol * effective_sunlit_faces * MPPT_EFF * PATH_LOSS_FACTOR
    return p_bol, p_eol


def main() -> int:
    # Mode power table (raw subsystem powers in Watts BEFORE 20% contingency)
    # Duty fractions sum to 1.00 over a typical active orbit (94.6 min at 500 km).
    modes = [
        # (name, duty_frac, {EPS, OBC, ADCS, UHF, S_BAND, PAYLOAD, HEATERS})
        (
            "NOMINAL_IDLE",
            0.70,
            {"EPS": 0.25, "OBC": 0.55, "ADCS": 0.90, "UHF": 0.25, "S_BAND": 0.00, "PAYLOAD": 0.00, "HEATERS": 0.40},
        ),
        (
            "WILDFIRE_IMAGING",
            0.12,
            {"EPS": 0.25, "OBC": 0.85, "ADCS": 2.40, "UHF": 0.25, "S_BAND": 0.00, "PAYLOAD": 7.50, "HEATERS": 0.20},
        ),
        (
            "S_BAND_DOWNLINK",
            0.10,
            {"EPS": 0.25, "OBC": 0.75, "ADCS": 2.20, "UHF": 0.40, "S_BAND": 6.50, "PAYLOAD": 0.00, "HEATERS": 0.20},
        ),
        (
            "UHF_BEACON_TX",
            0.08,
            {"EPS": 0.25, "OBC": 0.60, "ADCS": 0.90, "UHF": 3.50, "S_BAND": 0.00, "PAYLOAD": 0.00, "HEATERS": 0.40},
        ),
    ]

    # Verify duty cycle sums to 1.0
    duty_sum = sum(m[1] for m in modes)
    if not math.isclose(duty_sum, 1.0, abs_tol=1e-6):
        print(f"ERROR: Mode duty cycle sum = {duty_sum:.4f} (expected 1.0)", file=sys.stderr)
        return 1

    print("=== ORBITAL GEOMETRY (Worst-Case Beta = 0 deg) ===")
    for alt in (400.0, 500.0, 600.0):
        t_min, ecl_min, sun_min = orbit_params(alt)
        print(
            f"  {alt:5.0f} km : Period = {t_min:5.2f} min | "
            f"Sunlit = {sun_min:5.2f} min | Eclipse = {ecl_min:5.2f} min ({ecl_min/t_min*100:.1f}%)"
        )

    t_nom, ecl_nom, sun_nom = orbit_params(500.0)
    print(f"\n=== NOMINAL 500 km MODE POWER (with {(CONTINGENCY-1)*100:.0f}% contingency) ===")
    orbit_avg_raw = 0.0
    peak_raw = 0.0
    for name, duty, loads in modes:
        raw = sum(loads.values())
        cont = raw * CONTINGENCY
        orbit_avg_raw += raw * duty
        peak_raw = max(peak_raw, raw)
        print(f"  {name:<18s} | Duty: {duty*100:4.0f}% | Raw: {raw:5.2f} W | +20% Cont.: {cont:5.2f} W")

    orbit_avg_cont = orbit_avg_raw * CONTINGENCY
    orbit_energy_load_wh = orbit_avg_cont * (t_nom / 60.0)
    # Conservative eclipse-only baseline load (IDLE + heaters worst case, 20% contingency)
    eclipse_idle_w = (0.25 + 0.55 + 0.90 + 0.25 + 0.00 + 0.00 + 0.80) * CONTINGENCY
    # Active eclipse case: includes 1x short imaging/downlink burst (~6 min equivalent)
    eclipse_active_wh = (
        eclipse_idle_w * ((ecl_nom - 6.0) / 60.0)
        + ((0.25 + 0.85 + 2.40 + 0.25 + 7.50 + 0.60) * CONTINGENCY) * (6.0 / 60.0)
    )
    eclipse_idle_wh = eclipse_idle_w * (ecl_nom / 60.0)

    print(f"\n  Orbit-Avg Load (Raw)       : {orbit_avg_raw:5.2f} W")
    print(f"  Orbit-Avg Load (+20% Cont.): {orbit_avg_cont:5.2f} W ({orbit_energy_load_wh:.2f} Wh/orbit)")
    print(f"  Peak Mode Load (Raw/+20%)  : {peak_raw:5.2f} W / {peak_raw*CONTINGENCY:5.2f} W")

    # Energy required from solar panels per orbit accounting for battery round-trip loss
    # during eclipse (fraction ecl_nom / t_nom passes through battery)
    ecl_frac = ecl_nom / t_nom
    sun_frac = sun_nom / t_nom
    required_orbit_gen_wh = (
        orbit_energy_load_wh * sun_frac
        + (orbit_energy_load_wh * ecl_frac) / BAT_ROUND_TRIP_EFF
    )

    print(f"  Required Solar Gen / Orbit : {required_orbit_gen_wh:.2f} Wh/orbit (incl. battery RT loss)")

    # Battery pack check (2S2P 18650 Li-Ion)
    dod_idle_pct = (eclipse_idle_wh / BAT_ENERGY_WH) * 100.0
    dod_active_pct = (eclipse_active_wh / BAT_ENERGY_WH) * 100.0
    print("\n=== BATTERY PACK SIZING (2S2P 18650 Li-Ion) ===")
    print(f"  Pack Config   : {BAT_SERIES}S{BAT_PARALLEL}P ({BAT_V_NOM:.1f} V nom, {BAT_V_MIN:.1f}-{BAT_V_MAX:.1f} V)")
    print(f"  Total Energy  : {BAT_CAP_AH:.1f} Ah | {BAT_ENERGY_WH:.2f} Wh")
    print(f"  Eclipse DoD   : {dod_idle_pct:.1f}% (idle+heaters: {eclipse_idle_wh:.2f} Wh) | {dod_active_pct:.1f}% (w/ 6 min active: {eclipse_active_wh:.2f} Wh)")

    # Compare solar array configurations (effective sunlit equivalent 3U faces)
    # Config A: 3U body-mounted only (4 sides, avg projected cosine/tumbling factor ~1.15 faces)
    # Config B: 3U body + 2x deployable 3U wings (3 coplanar faces facing sun, avg cos factor ~0.82 -> 2.46 faces)
    configs = [
        ("Config A: 3U Body-Mounted Only (4 sides, 1.15 eq. faces)", 1.15),
        ("Config B: 3U Body + 2x Deployable 3U Wings (2.46 eq. faces)", 2.46),
    ]

    print("\n=== SOLAR ARRAY COMPARISON (EOL @ 500 km, 29.5% BOL / 26.0% EOL GaAs) ===")
    print(f"  Single 3U Face Area : {FACE_AREA_M2*1e4:.2f} cm^2 ({CELLS_PER_3U_FACE} cells x 30.18 cm^2)")
    config_b_margin = 0.0
    for label, eq_faces in configs:
        p_bol, p_eol = solar_generation(eq_faces)
        gen_wh_bol = p_bol * (sun_nom / 60.0)
        gen_wh_eol = p_eol * (sun_nom / 60.0)
        oap_eol = gen_wh_eol / (t_nom / 60.0)
        margin_pct = ((gen_wh_eol - required_orbit_gen_wh) / required_orbit_gen_wh) * 100.0
        status = "PASS" if margin_pct >= MIN_ENERGY_MARGIN_PCT else "MARGINAL/DEFICIT"
        print(f"\n  {label}")
        print(f"    Sunlit Bus Power (BOL/EOL) : {p_bol:5.2f} W / {p_eol:5.2f} W")
        print(f"    Orbit Energy Gen (BOL/EOL) : {gen_wh_bol:5.2f} Wh / {gen_wh_eol:5.2f} Wh")
        print(f"    Orbit-Avg Power (EOL)      : {oap_eol:5.2f} W")
        print(f"    EOL Energy Margin          : {margin_pct:+5.1f}% [{status}]")
        if "Config B" in label:
            config_b_margin = margin_pct

    # Safe mode survival check
    safe_mode_w = (0.25 + 0.35 + 0.45 + 0.20 + 0.80) * CONTINGENCY
    _, p_eol_a = solar_generation(1.15)
    safe_oap_a = p_eol_a * (sun_nom / t_nom)
    print("\n=== SAFE MODE CHECK (Low-Power Survival, Even Without Wings Deployed) ===")
    print(f"  Safe Mode Load (+20% Cont.) : {safe_mode_w:.2f} W")
    print(f"  Body-Only EOL Orbit-Avg     : {safe_oap_a:.2f} W -> {'POSITIVE' if safe_oap_a > safe_mode_w else 'NEGATIVE'}")

    ok_margin = config_b_margin >= MIN_ENERGY_MARGIN_PCT
    ok_dod = dod_active_pct <= MAX_ECLIPSE_DOD_PCT
    ok_safe = safe_oap_a > safe_mode_w

    print("\n=== GATE 1 VERIFICATION SUMMARY ===")
    print(f"  Config B EOL Margin >= {MIN_ENERGY_MARGIN_PCT:.0f}% : {config_b_margin:+.1f}% -> {'PASS' if ok_margin else 'FAIL'}")
    print(f"  Eclipse DoD <= {MAX_ECLIPSE_DOD_PCT:.0f}%         : {dod_active_pct:.1f}% -> {'PASS' if ok_dod else 'FAIL'}")
    print(f"  Safe Mode (Body-Only) > 0  : {safe_oap_a - safe_mode_w:+.2f} W -> {'PASS' if ok_safe else 'FAIL'}")

    return 0 if (ok_margin and ok_dod and ok_safe) else 1


if __name__ == "__main__":
    raise SystemExit(main())
