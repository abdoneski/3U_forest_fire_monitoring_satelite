# Primary OBC Entrypoint & Startup (`firmware/src/`)

Board-level startup and top-level cyclic task wiring for **`obc_flight.elf`** on **`STM32L496RGT6`** (ARM Cortex-M4F with hard-float FPU).

---

## Files

| File | Purpose |
| :--- | :--- |
| [`startup_stm32l496.c`](startup_stm32l496.c) | Full **`107`-entry** Cortex-M4F interrupt vector table, `.data` copy / `.bss` zero-init, and **`SCB->CPACR` (`CP10`/`CP11`) hardware FPU enable** executed before entering `main()` (with `__DSB()` / `__ISB()` barriers) |
| [`main_obc.c`](main_obc.c) | Static allocations for `sched_t`, `mode_fdir_t`, `adcs_ctrl_t`, `comms_mgr_t`, `wildfire_mgr_t`, and `csp_cfp_rx_ctx_t`; drains up to 8 CAN frames per tick for `PUS_SVC_PING` → `PUS_SVC_ACK` replies; kicks hardware watchdogs **only** inside `sched_tick()` after every critical task checks in |

*Note:* Links against [`../hal/hal_stm32.c`](../hal/hal_stm32.c) for Flatsat bring-up; see [`../hal/README.md`](../hal/README.md).
