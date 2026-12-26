# Flight Software (`firmware/`)

Freestanding, zero-malloc **C11** flight software targeting two ARM Cortex-M microcontrollers on the 3U Wildfire-Monitoring CubeSat:

- **Primary OBC (`obc_flight.elf`):** `STM32L496RGT6` (ARM Cortex-M4F, hard-float FPU, `1024 KB` Flash / `320 KB` SRAM)
- **EPS Supervisor (`eps_supervisor.elf`):** `STM32G0B1CBT6` (ARM Cortex-M0+, pure-C `udiv_u32`, `128 KB` Flash / `144 KB` SRAM)

Both targets compile cleanly with **`-std=c11 -Wall -Wextra -Werror -ffreestanding -nostdlib`** and pass `arm-none-eabi-nm` verification confirming **zero dynamic heap symbols** (`malloc`, `calloc`, `realloc`, `free`, `_sbrk`) and **zero undefined symbols**.

---

## Layered Architecture

```mermaid
flowchart TD
    APPS["apps/<br/>adcs_ctrl · comms_mgr · wildfire_mgr"] --> CORE["core/<br/>crc32 · sched · csp_lite · fram_store · mode_fdir"]
    SRC["src/<br/>main_obc.c · startup_stm32l496.c"] --> APPS
    SRC --> CORE
    EPSFW["eps_fw/<br/>eps_logic · eps_supervisor · startup_stm32g0b1"] --> CORE
    CORE --> HAL["hal/<br/>hal_stm32.c (ARM Flatsat) / hal_mock.c (Host SIL)"]
    EPSFW --> HAL
    HAL --> INC["include/<br/>cubesat_types.h · hal.h · hw_pinmap_autogen.h"]
    SIL["sim/orbital_sil.c & tests/*"] --> APPS
    SIL --> EPSFW
    SIL --> HAL
```

---

## Sub-Directory Index (Every Firmware Part)

| Folder | Documentation | Purpose |
| :--- | :--- | :--- |
| [`include/`](include/README.md) | [`include/README.md`](include/README.md) | Shared types, HAL contract, auto-generated `hw_pinmap_autogen.h` (`104+64` pins) |
| [`core/`](core/README.md) | [`core/README.md`](core/README.md) | CRC32, cooperative WDT scheduler, CSP-lite/CFP, dual-copy FRAM store, mode/FDIR |
| [`apps/`](apps/README.md) | [`apps/README.md`](apps/README.md) | B-dot/nadir ADCS, RF-silence COMMS queue manager, TIR wildfire & glint filter |
| [`eps_fw/`](eps_fw/README.md) | [`eps_fw/README.md`](eps_fw/README.md) | Standalone Cortex-M0+ EPS supervisor (`eps_logic`, `eps_supervisor`, startup, linker) |
| [`src/`](src/README.md) | [`src/README.md`](src/README.md) | Cortex-M4F OBC `main_obc.c` entrypoint & `startup_stm32l496.c` (`CPACR` FPU) |
| [`hal/`](hal/README.md) | [`hal/README.md`](hal/README.md) | Host fault-injection mock (`hal_mock.c`) & Flatsat bring-up backend (`hal_stm32.c`) |
| [`linker/`](linker/README.md) | [`linker/README.md`](linker/README.md) | `stm32l496rg.ld` memory map (`8 KB` stack `ASSERT`, zero `.heap`) |
| [`cmake/`](cmake/README.md) | [`cmake/README.md`](cmake/README.md) | `arm-none-eabi.cmake` cross-compilation toolchain file |
| [`sim/`](sim/README.md) | [`sim/README.md`](sim/README.md) | Coupled 3-orbit (`17,040 s`) fault-injected SIL harness (`orbital_sil.c`) |
| [`tests/`](tests/README.md) | [`tests/README.md`](tests/README.md) | 5 host unit test suites run via `ctest` |

---

## Verified ARM Binary Footprints & Host Tests

| Artifact / Suite | Size / Result | Notes |
| :--- | :--- | :--- |
| **`obc_flight.elf`** (`Cortex-M4F`) | `text=4052 B` · `data=4 B` · `bss=9460 B` | Links `core/`, `apps/`, `hal_stm32.c`, `src/`; `8 KB` stack `ASSERT`; `0` heap |
| **`eps_supervisor.elf`** (`Cortex-M0+`) | `text=2992 B` · `data=4 B` · `bss=944 B` | Links `eps_fw/`, `crc32`, `fram_store`, `csp_lite`, `hal_stm32.c`; `4 KB` stack `ASSERT`; `0` heap |
| **Host `ctest`** (`gcc`, C11) | **`6/6 PASS`** (`0.05 s`) | Includes byte-for-byte reproducible `sil_telemetry.csv` (`1,755` rows) |

---

## Build & Test Commands

### Host Unit Tests + 3-Orbit SIL
```bash
cmake -B firmware/build_host firmware
cmake --build firmware/build_host
ctest --test-dir firmware/build_host --output-on-failure
```

### Freestanding ARM Cross-Build + Zero-Heap Audit
```bash
cmake -B firmware/build_arm -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi.cmake firmware
cmake --build firmware/build_arm
arm-none-eabi-size firmware/build_arm/obc_flight.elf firmware/build_arm/eps_supervisor.elf
arm-none-eabi-nm firmware/build_arm/obc_flight.elf | grep -E '\b(malloc|calloc|realloc|free|_sbrk)\b' || echo "ZERO HEAP"
```

*Scope Note:* [`hal/hal_stm32.c`](hal/hal_stm32.c) is a bounded-loop Flatsat bring-up HAL backend — replace with STM32L4/G0 LL/HAL peripheral register drivers when bringing up physical EM PCBs.
