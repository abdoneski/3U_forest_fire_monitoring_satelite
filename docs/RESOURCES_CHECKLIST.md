# 3U Wildfire-Monitoring CubeSat — Resources Checklist

## Locked Project Baseline
- **Mission & Form Factor:** 3U CubeSat in 400–600 km Low Earth Orbit (LEO; nominal 500 km SSO/LEO) — Wildfire-Monitoring Optical Earth-Observation (EO) Payload
- **EDA Tool:** KiCad (schematics & PCB layout)
- **Development Order:** **Phase 1: Circuit Design** → **Phase 2: Firmware**
- **Board Interconnect:** PC/104 stack (`90 × 96 mm`, `H1` 52-pin + `H2` 52-pin = 104-pin Samtec ESQ stacking header)
- **Primary OBC MCU:** `STM32L4` / `STM32H7` (ARM Cortex-M; paired with low-power `STM32L4`/`STM32G0` on EPS)
- **Wildfire Payload Architecture:** Custom Payload Interface & Power PCB hosting a COTS optical/IR camera + optional companion compute module
- **Firmware Framework:** FreeRTOS or Zephyr RTOS + `libcsp` (CubeSat Space Protocol)
- **Physical Build Scope:** Fabrication-ready KiCad packages + SPICE/SIL/dev-board firmware first

---

## Folder Tracker

### `00_baseline/` — Existing Project & Reference PDFs
- [x] `structure_cube.pdf` — 3U hybrid CFRP/Al chassis briefing (400–600 km LEO wildfire monitoring mission constraints)
- [x] `cubesat_design.pdf` — Ampatzoglou & Kostopoulos (2018), *Design, Analysis, Optimization, Manufacturing, and Testing of a 2U Cubesat* (UPSat hybrid CFRP/Al structure)
- [x] `ESTCube-1nanosatelliteforelectricsolarwindsailin-orbittechnologydemonstrationLatt2014.pdf` — Lätt et al. (2014), 1U mission overview (points to detailed EPS `[19]` and CDHS `[17]` papers)

### `01_standards/` — Mandatory Standards & Official Guides (Free PDFs)
- [ ] **CubeSat Design Specification (CDS) Rev. 14.1** — Cal Poly SLO (2022) *(RBF pin, deployment switches / triple inhibits, 30-min deploy & 45-min RF silence timers, 3U envelope & rail specs)*
- [ ] **NASA *CubeSat 101*** — *Basic Concepts and Processes for First-Time CubeSat Developers* (NASA CSLI)
- [ ] **NASA *State-of-the-Art of Small Spacecraft Technology*** — Latest annual edition (NASA S3VI, Ames)
- [ ] **ECSS-Q-ST-70-12C Rev. 1** — *Design rules for printed circuit boards* (free account on ecss.nl)
- [ ] **ECSS-E-ST-20C** — *Electrical and electronic* (grounding, bonding, EMI/EMC, LCLs, fault isolation)
- [ ] **ECSS-E-ST-70-41C** — *Telemetry and telecommand packet utilization (PUS)* (firmware packet services)
- [ ] **CCSDS 131.0 / 132.0 / 231.0 / 232.0** (Blue Books) — Space link framing, coding, and TM/TC synchronization

### `02_books/` — Core Textbooks & Handbooks (RAeS e-Library / Academic Access)
- [ ] **Cappelletti, Battistini & Malphrus (2020/2021)** — *CubeSat Handbook: From Mission Design to Operations* (Academic Press / Elsevier, ISBN `978-0128178843`)
- [ ] **Wertz, Everett & Puschell (2011)** — *Space Mission Engineering: The New SMAD* (Microcosm Press)
- [ ] **Patel, M. R. (2005 / 2nd ed.)** — *Spacecraft Power Systems* (CRC Press)
- [ ] **Fortescue, Swinerd & Stark (2011)** — *Spacecraft Systems Engineering*, 4th ed. (Wiley)
- [ ] **Ott, H. W. (2009)** — *Electromagnetic Compatibility Engineering* (Wiley) *or* **Bogatin, E.** — *Signal and Power Integrity — Simplified*
- [ ] **White, E.** — *Making Embedded Systems*, 2nd ed. (O'Reilly) *+* **Mastering the FreeRTOS Real Time Kernel** (free official PDF)

### `03_papers_circuits/` — Phase 1: Circuit Design, Fault-Tolerant COTS & Power (Priority)
- [x] `SinclairDyer2013_Radiation_Effects_COTS_SmallSats.pdf` — **Sinclair, D. & Dyer, J. (2013)** — *"Radiation Effects and COTS Parts in SmallSats"*, 27th AIAA/USU SmallSat, `SSC13-IV-3` (*"Careful COTS"* methodology)
- [x] `Pajusalu2014_ESTCube1_EPS_Design_Testing.pdf` — **Pajusalu, M. et al. (2014)** — *"Design and pre-flight testing of the electrical power system for the ESTCube-1 nanosatellite"*, *Proc. Estonian Acad. Sci.*, 63(2S), 232–241 *(Ref. `[19]` in ESTCube-1 PDF)*
- [ ] **Laizans, K. et al. (2014)** — *"Design of the fault tolerant command and data handling subsystem for ESTCube-1"*, *Proc. Estonian Acad. Sci.*, 63(2S), 222–231 *(Ref. `[17]` in ESTCube-1 PDF)*
- [x] `Edpuganti2022_CubeSat_EPS_Architectures_Review.pdf` — **Edpuganti, A. et al. (2022)** — *"A Comprehensive Review on CubeSat Electrical Power System Architectures"*, *IEEE Trans. Power Electron.*, 37(3), 3161–3177
- [ ] **Holliday, M. et al. (2019)** — *"PyCubed: An Open-Source, Radiation-Tested CubeSat Platform Programmable Entirely in Python"*, 33rd AIAA/USU SmallSat, `SSC19-WKIII-04`
- [ ] **Langer, M. & Bouwmeester, J. (2016)** — *"Reliability of CubeSats – Statistical Data, Developers' Beliefs and the Way Forward"*, 30th AIAA/USU SmallSat, `SSC16-X-2` *(or Bouwmeester et al., 2022, Acta Astronautica)*
- [ ] **Avery, K. et al. (2011)** — *"Total Dose Test Results for CubeSat Electronics"*, *IEEE Radiation Effects Data Workshop* *(Ref. `[26]` in ESTCube-1 PDF)* + NASA GSFC NEPP COTS radiation compendiums
- [x] `Liu2022_Survey_CubeSat_Missions_Antenna_Designs.pdf` — **Liu, S. et al. (2022)** — *"A Survey on CubeSat Missions and Their Antenna Designs"*, *Electronics*, 11, 2021 (`10.3390/electronics11132021`)

### `04_papers_firmware/` — Phase 2: Firmware, Bus Protocols & Flight Software
- [x] `Bocchino2018_FPrime_Flight_Software_Framework.pdf` — **Bocchino, R. et al. (2018)** — *"F Prime: An Open-Source Framework for Small-Scale Flight Software Systems"*, 32nd AIAA/USU SmallSat, `SSC18-XII-04`
- [ ] **Slavinskis, A. et al. (2014)** — *"Attitude determination and control for centrifugal tether deployment on the ESTCube-1 nanosatellite"*, *Proc. Estonian Acad. Sci.*, 63(2S), 242–249 *(Ref. `[14]` in ESTCube-1 PDF)*
- [ ] **Markley & Crassidis (2014)** — *Fundamentals of Spacecraft Attitude Determination and Control* (Springer) *(reference for B-dot / EKF / TRIAD firmware)*
- [ ] **CubeSat Bus Reliability Papers** — I²C bus lockup mitigation, CAN vs. RS-485 vs. I²C trade-offs, *CubeSat Space Protocol (CSP)* notes, OreSat CANopen papers

### `05_reference_hw/` — Open-Source KiCad Hardware & Flight Software Repositories
- [ ] **OreSat** (Portland State Aerospace Society) — `https://github.com/oresat` *(3U-compatible modular KiCad cards: C3 OBC, solar MPPT, battery pack, ADCS + ChibiOS/CANopen firmware)*
- [ ] **Libre Space Foundation — UPSat & SatNOGS COMMS** — `https://gitlab.com/librespacefoundation` *(KiCad schematics for UPSat & UHF/S-band SatNOGS COMMS transceiver + STM32/Zephyr firmware)*
- [ ] **PyCubed** — `https://github.com/pycubed/hardware` *(KiCad PC/104 mainboard with Sinclair–Dyer load switches, external WDT, MPPT, MRAM, burn-wire drivers)*
- [ ] **NASA F´ (F Prime)** — `https://github.com/nasa/fprime` *(component-driven C++ flight software framework)*
- [ ] **FreeRTOS / Zephyr RTOS + `libcsp`** — `https://github.com/libcsp/libcsp` *(lightweight CubeSat Space Protocol stack for STM32-class OBCs)*
- [ ] **NASA cFS** (core Flight System) — *(optional reference if using a Linux/RTEMS payload compute module alongside the MCU OBC)*

### `06_datasheets/` — Candidate Component Datasheets & App Notes
- [ ] **EPS Power Path:** Li-Ion 18650 cells (e.g., Samsung 35E, LG MJ1, Sony VTC6) + battery heater/thermistor notes, MPPT controllers (`BQ24650`, `LT3652`, `SPV1040`, `LT8490`), ideal diode OR-ing controllers, eFuse / LCLs (`TPS2592x`, `LTC4368`, `STMPS2141`)
- [ ] **OBC & Memory:** MCUs (`STM32L4`/`H7`/`F4`, `MSP430FR`, `TMS570`, `SAMV71`), radiation-resilient FRAM/MRAM (`CY15B104Q`, `MR25H40`), external hardware watchdogs (`TPS3823`, `MAX6369`, `TPL5010`)
- [ ] **Internal Bus & Isolation:** CAN transceivers (`SN65HVD230`, `TCAN332`), RS-485 transceivers, I²C bus buffers/stuck-bus recovery (`TCA9511A`, `LTC4311`)
- [ ] **Sensors & Telemetry:** Current/voltage monitors (`INA226`, `INA3221`), temperature sensors (`TMP100`, `TMP117`, PT1000), 3-axis magnetometers (`RM3100`, `MMC5983MA`), IMUs (`BMI088`, `ICM-20602`), photodiode sun sensors
- [ ] **Actuators & Deployables:** Magnetorquer H-bridge drivers (`DRV8837`, `DRV8838`), burn-wire MOSFET switches with dual-inhibit gating, reaction wheel driver references (for 3-axis pointing)
- [ ] **RF Front-End (COMMS):** Sub-GHz UHF/VHF transceivers (`SI4463`, `AX5043`, `SX1262`, `AT86RF215`), S-band downlink front-end candidates, PA/LNA & matching network app notes

---

## 3U Wildfire-Monitoring Design Implications

Targeting a **3U optical Earth-observation (wildfire-monitoring)** CubeSat instead of a 1U starter platform adds four key electrical/firmware requirements to account for from day one:

1. **Higher EPS Power Budget:** Deployable or larger body-mounted 3U solar arrays, higher-capacity battery pack, dedicated regulated rails (e.g., 3.3 V / 5 V / 12 V or unregulated Vbat bus), and current-limited switching for peak loads during **optical/IR payload capture**, **onboard processing**, and **high-rate downlink (e.g., S-band)** alongside the baseline UHF TT&C link.
2. **3-Axis ADCS Pointing Electronics:** Unlike a simple tumbling or spinning 1U sat, nadir-pointing wildfire imaging requires 3-axis determination and control — plan early for sun-sensor analog front-ends, precision magnetometer/IMU placement away from high-current traces, 3-axis magnetorquer H-bridges, and power/control interfaces (e.g., CAN/UART/PWM + LCL protection) for **reaction wheels**.
3. **High-Speed Payload Interface & Companion Compute Rail:** Optical/multispectral/thermal-IR wildfire sensors and optional onboard fire-detection compute (MCU/FPGA/SoC) require a dedicated high-speed interface (**SPI / LVDS / MIPI CSI-2 / Ethernet** depending on the chosen camera/compute module), isolated switched power rails so the OBC can power-cycle the payload on SEL/hang, and non-volatile mass storage buffering before ground passes.
4. **Strict Vacuum, Thermal & EMC Isolation for Optics:** Consistent with `structure_cube.pdf`, keep switching converters and noisy RF power amplifiers physically and electrically partitioned from the optical sensor chain (ground plane partitioning, LC filtering, EMI shielding), select low-outgassing conformal coatings/adhesives/laminates (`TML < 1.0%`, `CVCM < 0.1%`) so volatiles do not condense on cold optics, and include temperature sensing + heater control channels around the battery pack and optical payload bay.
