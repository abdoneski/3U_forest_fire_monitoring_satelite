# 01 — Concept of Operations (ConOps) & Spacecraft Modes

## 1. Mission & Orbit Envelope
- **Spacecraft:** 3U Wildfire-Monitoring CubeSat (hybrid CFRP/Al chassis per [structure_cube.pdf](../docs/00_baseline/structure_cube.pdf)).
- **Target Orbit:** 400–600 km circular LEO / Sun-Synchronous Orbit (SSO).
- **Nominal Reference Orbit:** **500 km** altitude, worst-case eclipse angle ($\beta = 0^\circ$):
  - Period: **94.47 min**
  - Sunlit duration: **58.78 min**
  - Worst-case eclipse: **35.69 min** (37.8%)
  - Envelope range (400–600 km): **92.41–96.54 min** period, **35.43–36.05 min** eclipse.
- **Ground Contact:** ~2–4 usable passes/day (>10° elevation) over a mid-latitude ground station (~8 min typical usable pass for S-band downlink).

---

## 2. Spacecraft Operating Modes & State Machine

```mermaid
stateDiagram-v2
    [*] --> STOWED_OFF
    STOWED_OFF --> POST_DEPLOY_WAIT : RBF removed + 3x Deploy Switches released
    POST_DEPLOY_WAIT --> DETUMBLE : 30-min deploy timer + 45-min RF silence elapsed
    DETUMBLE --> NOMINAL_IDLE : Body rates < 1 deg/s & wings/antenna deployed
    DETUMBLE --> SAFE : Low Vbat / thermal / fault

    NOMINAL_IDLE --> WILDFIRE_IMAGING : Target pass / scheduled trigger
    WILDFIRE_IMAGING --> NOMINAL_IDLE : Capture & onboard alert complete
    NOMINAL_IDLE --> S_BAND_DOWNLINK : Ground pass > 10 deg elev
    S_BAND_DOWNLINK --> NOMINAL_IDLE : Pass complete / queue empty

    NOMINAL_IDLE --> SAFE : Fault (low Vbat, LCL trip loop, WDT > N)
    WILDFIRE_IMAGING --> SAFE : Fault / battery cutoff
    S_BAND_DOWNLINK --> SAFE : Fault / battery cutoff
    SAFE --> DETUMBLE : Recovery cmd + healthy Vbat/temp
    SAFE --> NOMINAL_IDLE : Ground recovery command
```

---

## 3. Mode Definitions, Inhibits & Fault Transitions

| Mode | Active Subsystems | Key Actions & Entry/Exit Criteria |
| :--- | :--- | :--- |
| **`STOWED_OFF`** | None (EPS electrically disconnected) | **CDS Rev. 14.1 launch configuration.** Remove-Before-Flight (`RBF_SENSE_N`) pin inserted on pad; 3× independent rail deployment switches (`DEPLOY_SW1_N`–`SW3_N`) held open inside deployer. Zero battery draw to active buses. |
| **`POST_DEPLOY_WAIT`** | EPS supervisor + OBC (low-power timer) | Entered upon ejection when all deployment inhibits clear. Persists elapsed boot time in **FRAM/MRAM** so resets do not restart the timers from zero. **At `t >= 30 min`:** dual-inhibit burn-wire deployment of UHF antenna (`BURN_ANT_EN`) and deployable 3U solar wings (`BURN_SOL_EN`). **At `t >= 45 min`:** RF transmitters unlocked. |
| **`DETUMBLE`** | EPS, OBC, ADCS (magnetometer/IMU/MTQ), UHF RX | Runs **B-dot** magnetic detumbling law via 3-axis magnetorquers. Periodic UHF health beacon active (`>= 45 min`). Exits to `NOMINAL_IDLE` when angular rate `< 1 deg/s` for 60 s and battery `Vbat >= 7.2 V`. |
| **`SAFE`** | EPS, OBC (low-power), ADCS (sensors + MTQ detumble only), UHF RX/beacon | Minimum-power survival mode (~**2.46 W** incl. 20% contingency). Payload, S-band, and reaction wheels are **physically switched off** via EPS LCLs. Entered autonomously on any fault below; remains power-positive even **without solar wings deployed** (+1.75 W margin on body panels alone). |
| **`NOMINAL_IDLE`** | EPS, OBC, ADCS (3-axis coarse pointing), UHF RX, Battery Heaters | Default orbital mode between passes (70% duty cycle). Sun-biased / nadir standby attitude, housekeeping logging, FRAM checkpointing, battery heater control (`T_bat < 2 °C` on, `> 6 °C` off; charging locked out below `0 °C`). |
| **`WILDFIRE_IMAGING`** | All nominal + ADCS nadir fine pointing + **Wildfire Payload & Compute** | Scheduled over AOIs (12% orbit duty cap). Switches on `VBAT_SW_PAY` / `5V_SW_PAY` LCLs, captures optical/thermal-IR frames, buffers imagery + runs optional onboard hotspot alert detection, then powers payload back down. |
| **`S_BAND_DOWNLINK`** | All nominal + ADCS nadir tracking + **S-Band TX** | Entered during ground passes >10° elevation (10% orbit duty cap). Transmits queued wildfire imagery & alerts at 1–2 Mbps QPSK while UHF TT&C remains available for commanding. |

---

## 4. Fault-Fallback Triggers into `SAFE` Mode
1. **Low Battery Voltage:** `Vbat < 6.8 V` sustained for `> 10 s` (hardware brownout warning via `EPS_ALERT_N` before UVLO cutoff at `6.0 V`).
2. **Battery Over-Temperature / Under-Temperature:** `T_bat > +45 °C` or `T_bat < -10 °C` (charging disabled whenever `T_bat < 0 °C`).
3. **Excessive Watchdog Resets:** `>= 3` consecutive `EPS_RST_OBC_N` power-cycle resets within 1 orbit (logged in FRAM; boots into golden safe image).
4. **Repeated LCL Faults:** Any subsystem rail trips its Latching Current Limiter `>= 2` times consecutively (rail isolated off; fault event queued for UHF beacon).
5. **Ground Command Override:** Immediate authenticated UHF `ENTER_SAFE` telecommand.
