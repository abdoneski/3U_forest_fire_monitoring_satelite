# Linker Scripts (`firmware/linker/`)

Memory layout definition enforcing zero dynamic heap and guaranteed stack reserve for **`obc_flight.elf`** (`STM32L496RGT6`).

---

## `stm32l496rg.ld` Memory Map

| Region | Origin | Length | Usage |
| :--- | :---: | :---: | :--- |
| `FLASH (rx)` | `0x08000000` | `1024 KB` | `.isr_vector` (`107` entries), `.text`, `.rodata` |
| `RAM (rwx)` | `0x20000000` | `320 KB` | `.data`, `.bss`, `COMMON`, descending stack |

- **Entrypoint:** `Reset_Handler`
- **Zero-Heap Enforcement:** `/DISCARD/` drops `*(.heap*)` and `*(.eh_frame*)`.
- **Stack Safety Assertion:** `ASSERT(_ebss + _Min_Stack_Size <= _estack, "RAM overflow: insufficient stack reserve")` with **`_Min_Stack_Size = 0x2000` (`8 KB`)**.
- **Companion EPS Linker Script:** See [`../eps_fw/stm32g0b1cb.ld`](../eps_fw/stm32g0b1cb.ld) (`STM32G0B1CBT6`: `128 KB` Flash, `144 KB` SRAM, `4 KB` stack `ASSERT`).
