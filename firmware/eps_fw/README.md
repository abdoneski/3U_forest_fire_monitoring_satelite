# EPS Supervisor Firmware (`firmware/eps_fw/`)

Standalone freestanding firmware for the **EPS Supervisor MCU (`STM32G0B1CBT6`, ARM Cortex-M0+, `128 KB` Flash / `144 KB` SRAM)** on [`hardware/01_eps`](../../hardware/01_eps/README.md).

Compiled artifact: **`eps_supervisor.elf`** (`text=2992 B`, `data=4 B`, `bss=944 B`, **`0` heap symbols**, **`0` undefined**).

---

## Files

| File | Purpose |
| :--- | :--- |
| [`eps_logic.h`](eps_logic.h) / [`eps_logic.c`](eps_logic.c) | Pure control logic shared between `eps_supervisor.elf`, [`test_eps_supervisor.c`](../tests/test_eps_supervisor.c), and [`orbital_sil.c`](../sim/orbital_sil.c). Includes pure-C **`udiv_u32`** (eliminating Cortex-M0+ `__aeabi_idiv` dependency), exact Beta-equation (`B=3950 K`) NTC mV-to-deci-°C LUT (`eps_ntc_mv_to_dc`), `<0 °C` cold-charge lockout, Schmitt heater control, LCL fault cooldown & 2nd-fault latch, default-HIGH `pay_veto`, and edge-detected OBC WDT with `obc_reset_pulse` |
| [`eps_supervisor.c`](eps_supervisor.c) | Main Cortex-M0+ entrypoint; polls up to 8 queued CAN frames/tick (`CSP_ADDR_EPS`), responds to `PUS_SVC_HK` / `PUS_SVC_PING` with 9-byte EPS telemetry, and inverts active-LOW `RBF_SENSE_N` / `DEPLOY_SW1..3_N` GPIO levels |
| [`startup_stm32g0b1.c`](startup_stm32g0b1.c) | `48`-entry Cortex-M0+ vector table, `.data`/`.bss` initialization, and `Reset_Handler` |
| [`stm32g0b1cb.ld`](stm32g0b1cb.ld) | Linker script (`128 KB` Flash @ `0x08000000`, `144 KB` SRAM @ `0x20000000`, `4 KB` `_Min_Stack_Size` `ASSERT`, `.heap` discarded) |

*Rev B `[MINOR]` note:* Guard `l->fault_count++` in `eps_logic.c` line 102 at `255U` (non-blocking because `l->latched = true` stays asserted).
