# 03 — RF Link & Data Budget

Grounded in the antenna survey in [Liu2022_Survey_CubeSat_Missions_Antenna_Designs.pdf](../docs/03_papers_circuits/Liu2022_Survey_CubeSat_Missions_Antenna_Designs.pdf), the 3U wildfire-monitoring CubeSat splits communications into **two independent links**:
1. **UHF TT&C (435–438 MHz):** Robust, omnidirectional beacon, housekeeping, and emergency commanding regardless of tumbling attitude.
2. **S-Band Payload Downlink (2.2–2.4 GHz):** High-rate directional downlink for wildfire imagery and hotspot alerts once 3-axis nadir pointing is active.

---

## 1. Orbital Geometry (500 km Circular LEO)
- **Altitude:** `500 km`
- **Slant Range at 10° Minimum Elevation:** **`1694.6 km`** (zenith = `500.0 km`)
- **Free-Space Path Loss (FSPL):**
  - UHF (`437 MHz`): **`149.83 dB`** (@ 10° elev) / `139.23 dB` (@ zenith)
  - S-Band (`2250 MHz`): **`164.06 dB`** (@ 10° elev) / `153.46 dB` (@ zenith)
- **Usable Pass Duration (>10° elev):** ~`8 min` (`480 s`) nominal pass

---

## 2. Link Budgets (Worst-Case 10° Elevation, 500 km LEO)

| Parameter | UHF TT&C (`437 MHz`, `9.6 kbps` GMSK/FSK) | S-Band Downlink (`2250 MHz`, `1 Mbps` QPSK) | S-Band Downlink (`2250 MHz`, `2 Mbps` QPSK) |
| :--- | :---: | :---: | :---: |
| TX RF Power | `1.0 W` (`+30.00 dBm`) | `2.0 W` (`+33.01 dBm`) | `2.0 W` (`+33.01 dBm`) |
| Approx. DC Input Power | `~3.5 W` (`3V3_SW_COMMS` / `5V_PA_BUS`) | `~6.5 W` (`5V_PA_BUS`) | `~6.5 W` (`5V_PA_BUS`) |
| TX Line / Filter Loss | `-1.50 dB` | `-1.50 dB` | `-1.50 dB` |
| Spacecraft Antenna Gain | `0.0 dBi` (deployable dipole/turnstile) | `+5.5 dBi` (nadir CP patch) | `+5.5 dBi` (nadir CP patch) |
| FSPL @ 10° Elev (`1694.6 km`) | `-149.83 dB` | `-164.06 dB` | `-164.06 dB` |
| Misc. Losses (atm, pol, pointing) | `-3.50 dB` | `-2.50 dB` | `-2.50 dB` |
| Ground Antenna Gain | `+12.0 dBi` (cross-Yagi) | `+29.0 dBi` (~2.4 m dish) | `+29.0 dBi` (~2.4 m dish) |
| RX Feed / Line Loss | `-1.50 dB` | `-1.50 dB` | `-1.50 dB` |
| **Received Power ($P_r$)** | **`-114.33 dBm`** | **`-102.05 dBm`** | **`-102.05 dBm`** |
| System Noise Temp ($T_{sys}$) | `600 K` | `220 K` | `220 K` |
| Noise Density ($N_0 = kT_{sys}$) | `-170.82 dBm/Hz` | `-175.18 dBm/Hz` | `-175.18 dBm/Hz` |
| **$C/N_0$** | **`56.49 dB-Hz`** | **`73.12 dB-Hz`** | **`73.12 dB-Hz`** |
| **Achieved $E_b/N_0$** | **`16.66 dB`** | **`13.12 dB`** | **`10.11 dB`** |
| Required $E_b/N_0$ (w/ FEC) | `11.50 dB` | `8.50 dB` | `8.50 dB` |
| **Link Margin** | **`+5.16 dB` [PASS]** | **`+4.62 dB` [PASS]** | **`+1.61 dB` [TIGHT]** |

> **Design Note:** Baseline S-band operation at **`1 Mbps`** provides **`+4.62 dB`** margin at low elevation (`10°`), with adaptive step-up to `2 Mbps` at higher elevation angles (`>25°`) where FSPL drops by ~`5–10 dB`.
>
> **Hardware Partitioning Note (`04_comms` v1.1):** The `04_comms` PC/104 PCB implements the `AX5043` (`437 MHz` narrow-band UHF baseband/driver + 7th-order harmonic LPF), an `AT86RF233-ZU` (`2.4 GHz` ISM Flatsat/dev high-rate transceiver with AC-coupled matched LC lattice balun), and the hardware `RBF`-inhibited **`5V_PA_BUS` (`1.80 A` `TPS259620` + `INA226` shunt)** feeding the external flight RF power-amplifier module (`+30 dBm` UHF / `+33 dBm` `2.25 GHz` S-band) via **`J4` (`RF_PA_EXT_4P`)**.

---

## 3. Data Volume & Onboard Storage Sizing

### Downlink Capacity per 8-min Pass (assuming 78% net throughput after CSP/RS/framing overhead)
- **UHF `9.6 kbps`:** `0.58 MB` raw / **`0.45 MB` net** per pass *(used strictly for HK telemetry, wildfire alert vectors, and telecommands)*
- **S-Band `1 Mbps`:** `60 MB` raw / **`47 MB` net** per pass
- **S-Band `2 Mbps`:** `120 MB` raw / **`94 MB` net** per pass

### Estimated Daily Wildfire Data Generation (2–4 S-band passes/day → ~`94–188 MB/day` net @ 1 Mbps)
| Data Product | Size per Item | Daily Rate (Nominal) | Daily Volume | Link Assigned |
| :--- | :---: | :---: | :---: | :--- |
| Housekeeping (HK) telemetry | `~128 B` / `30 s` | 2,880 pkts | `0.37 MB/day` | UHF TT&C |
| Wildfire alert packets (lat/lon/severity) | `~256 B` / alert | 50 alerts | `0.01 MB/day` | UHF TT&C (priority) |
| Compressed multispectral/IR AOI tiles | `~1.5 MB` / tile | 40 tiles/day | `60 MB/day` | S-Band |
| High-res confirmation crops (hotspots) | `~4 MB` / crop | 6 crops/day | `24 MB/day` | S-Band |
| **Total Daily Mission Data** | — | — | **`~84.4 MB/day`** | Fits in **2 passes/day** @ 1 Mbps |

### Storage Sizing Recommendation (Feeds Phase 3 OBC & Phase 4 Payload IF)
- **FRAM / MRAM (OBC):** `>= 512 KB` (`4 Mbit`, e.g., `CY15B104Q` / `MR25H40`) — critical boot counters, CDS timers, mode state, FDIR log (dual-copy CRC32).
- **Redundant Bulk Storage:** Dual industrial-grade NOR Flash (`2 × 64 MB` = `128 MB`) on OBC for HK/logs/small crops + `>= 8 GB` industrial eMMC/SD on the Payload IF board for raw scene buffering (handles multi-day pass outages with large margin).

---

## 4. Antenna & Structural Considerations
- **UHF Dipole / Turnstile:** Stowed flat on the end face with dual-inhibit burn-wire deployment (`BURN_ANT_EN`, released at `>= 30 min` post-ejection); RF silenced until `>= 45 min` per CDS Rev. 14.1.
- **S-Band Patch Antenna:** Body-mounted nadir face (`-Z` optical bay end or adjacent clearance zone); verify protrusion `<= 6.5 mm` beyond aluminum rails per CDS Rev. 14.1.
- **RF Isolation:** Keep UHF/S-band RF shields and 50 Ω coplanar waveguides away from the optical payload sensor and magnetometer.
