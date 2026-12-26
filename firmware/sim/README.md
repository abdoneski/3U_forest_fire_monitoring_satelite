# 3-Orbit Fault-Injected SIL (`firmware/sim/`)

Coupled Software-in-the-Loop (SIL) simulation ([`orbital_sil.c`](orbital_sil.c)) running **3 full 500 km LEO orbits (`3 × 5,680 s = 17,040 s @ 1 Hz`)** uniting the OBC mode/FDIR state machine, mission apps (`adcs_ctrl`, `comms_mgr`, `wildfire_mgr`), **and** the EPS supervisor control logic (`eps_logic`) against a coupled battery, thermal, and B-dot damping model.

---

## Verified Fault-Injection Timeline

| Scenario / Fault | Trigger Time | Verified Behavior / Assertion |
| :--- | :---: | :--- |
| **Stowed Launch Inhibit** | `t = 0 s` (pre-release) | `MODE_STOWED_OFF`, `rf_allowed == false`, `deploy_allowed == false`, `comms_step_1s` returns `CS_ERR_LOCKOUT` |
| **Fault 1 — Unexpected MCU Reset** | Orbit 1, `t = 900 s` | Persists and reloads FRAM; `deploy_timer_sec` resumes seamlessly at `900 s` (`boot_count >= 3`) |
| **RF Silence & Burn-Wire Deploy** | `t < 2,700 s` | Strictly `0` UHF beacons, `0` alerts, `0` S-band tiles before `45 min`; burn-wire cmds verified |
| **Wildfire vs Sun-Glint Rejection** | Orbit 2 (`o_t = 610 s`, `620 s`) | Rejects specular water sun-glint (`sun_glint_ang = 6°`, `vis_refl_pm = 720`); detects true hotspot (`385 K` MWIR), queues UHF alert + S-band tile (`o_t = 1800–2100 s`) |
| **Fault 2 — Payload SEL LCL Trip** | Orbit 3, `o_t = 1,500 s` | Injects `RAIL_5V_PAY` fault pulse into both `eps_logic` and `mode_fdir` |
| **Fault 3 — Stuck `I2C_SENS` SDA** | Orbit 3, `o_t = 2,000 s` | Injects stuck-LOW SDA; autonomous 9-clock recovery restores bus (`recoveries >= 1`) |
| **Fault 4 — FRAM Slot A SEU Flip** | Orbit 3, `o_t = 2,500 s` | XORs byte `12` with `0xA5`; CRC detects `slot_a_errors == 1` and auto-heals from Slot B (`auto_heals == 1`) |
| **Cold Eclipse Soak (`< 0 °C`)** | Orbit 3, `o_t = 3,400–3,700 s` | Asserts `charge_allowed == false` and `heater_on == true` across all `< 0 °C` samples |
| **Fault 5 — Battery Brownout** | Orbit 3, `o_t = 4,400–4,480 s` | Bus droops to `~6.65 V` → enters `MODE_SAFE` (`15,773 s`), then recovers to `MODE_NOMINAL_IDLE` (`15,800 s`) on solar recharge |

---

## Telemetry Output (`firmware/build_host/sil_telemetry.csv`)

Byte-for-byte reproducible `1,755`-row CSV (`t_s = 0..17,030 s`) produced by `ctest`:

| Column | Meaning |
| :--- | :--- |
| `t_s`, `orbit`, `mode` | Mission elapsed seconds, orbit index (`1..3`), active `spacecraft_mode_t` enum |
| `vbat_mv`, `tbat_dc` | Battery voltage (`mV`) and temperature (`deci-°C`) |
| `omega_deg_s` | Spacecraft tumble rate magnitude (`deg/s`, starting at `~15.1 deg/s`) |
| `charge_ok`, `heater_on`, `pay_en` | EPS cold-charge enable, battery heater state, payload power enable |
| `uhf_bcn`, `uhf_alt`, `sband_tiles` | Cumulative UHF beacons (`238`), priority wildfire alerts (`1`), S-band tiles (`1`) |
| `safe_entries` | Cumulative autonomous `SAFE` mode entries (`1`) |
