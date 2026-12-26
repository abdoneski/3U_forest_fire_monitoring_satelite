# Hardware Abstraction Layer (`firmware/hal/`)

Dual backend implementations of [`../include/hal.h`](../include/hal.h) enabling identical flight logic (`core/`, `apps/`, `eps_fw/eps_logic.c`) to run on both Linux host tests/SIL and ARM Cortex-M targets.

---

## Backends

| File | Target | Description |
| :--- | :--- | :--- |
| [`hal_mock.c`](hal_mock.c) | Host (`gcc` / `ctest` / SIL) | Deterministic software mock with dual virtual FRAM slots (supporting SEU byte-flip injection), CAN loopback ring queue, and an I²C stuck-SDA 9-clock recovery simulator |
| [`hal_stm32.c`](hal_stm32.c) | ARM (`obc_flight.elf` / `eps_supervisor.elf`) | **Bounded-loop Flatsat bring-up HAL backend** with fail-safe active-LOW launch-inhibit defaults (HIGH = stowed/safe). *Swap in STM32L496 / STM32G0B1 LL/HAL peripheral register drivers during physical EM Flatsat integration.* |

> **Scope Note:** Because no physical STM32 target hardware is attached in this repository, `hal_stm32.c` provides compile-time/link-time bring-up stubs rather than live register I/O. All flight algorithms, packet framing, watchdogs, FRAM persistence, and EPS logic are exercised via `hal_mock.c`.
