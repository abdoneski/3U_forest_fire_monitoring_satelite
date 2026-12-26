# Mission Applications (`firmware/apps/`)

Onboard mission-logic modules linked directly into **`obc_flight.elf`** and exercised end-to-end inside the 3-orbit fault-injected SIL ([`../sim/orbital_sil.c`](../sim/orbital_sil.c)). All state lives in statically allocated structs (`zero heap`).

---

## Modules

| Files | Function & Flight Logic |
| :--- | :--- |
| [`adcs_ctrl.h`](adcs_ctrl.h) / [`adcs_ctrl.c`](adcs_ctrl.c) | **B-dot magnetic detumbling** (`adcs_bdot_step`) with explicit **`>= 10 ms` MTQ-off blanking window** prior to magnetometer sampling (prevents self-field corruption), plus **nadir PD pointing & reaction-wheel momentum dumping** (`adcs_nadir_pd_step`) via MTQ cross-product |
| [`comms_mgr.h`](comms_mgr.h) / [`comms_mgr.c`](comms_mgr.c) | **Dual-band RF queue manager** enforcing CDS Rev. 14.1 launch inhibits (`rbf_removed && rf_allowed`, blocking TX for `< 2700 s`). Maintains separate static ring queues for **priority UHF wildfire alerts** (`uhf_priority_q`) and **S-band imagery tiles** (`sband_tile_q`), tracking `tx_blocked_inhibit`, `uhf_beacons_tx`, `uhf_alerts_tx`, and `sband_tiles_tx` |
| [`wildfire_mgr.h`](wildfire_mgr.h) / [`wildfire_mgr.c`](wildfire_mgr.c) | **Integer fixed-point contextual TIR hotspot detector** operating on `3.9 µm` MWIR / `11 µm` LWIR brightness temperatures, background MWIR delta, visible reflectance (`vis_refl_pm`), and specular `sun_glint_ang`. Distinguishes genuine wildfire hotspots from water **sun-glint false positives** (`glint_rejected`) and automatically queues UHF priority alerts |
