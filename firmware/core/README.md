# Core Flight Services (`firmware/core/`)

Hardware-independent, zero-malloc C11 core services compiled into both host unit tests and freestanding ARM flight binaries.

---

## Modules

| Files | Responsibility & Key Invariants |
| :--- | :--- |
| [`crc32.h`](crc32.h) / [`crc32.c`](crc32.c) | Standard IEEE 802.3 CRC-32 checksum used by `fram_store` dual-copy integrity validation and packet checks |
| [`sched.h`](sched.h) / [`sched.c`](sched.c) | Deterministic cooperative task scheduler (`sched_t`, `SCHED_MAX_TASKS`). **`sched_tick()` kicks hardware watchdogs ONLY when EVERY `critical` task checks in within its period** (tracks `wdt_kicks` and `wdt_withheld`). Also provides fixed-capacity `static_ringq_t` (`RING_Q_CAP=16`, `RING_Q_ITEM_MAX=256`, zero heap) |
| [`csp_lite.h`](csp_lite.h) / [`csp_lite.c`](csp_lite.c) | Lightweight CubeSat Space Protocol (CSP) + PUS packet builder and CAN Fragmentation Protocol (CFP) sender/receiver. Enforces `dlc <= 8`, validates stream `{src, dst, id}` tuples, rejects orphan `MORE` frames, and applies a `500 ms` reassembly timeout |
| [`fram_store.h`](fram_store.h) / [`fram_store.c`](fram_store.c) | Dual-copy atomic parameter store (`Slot A` / `Slot B` with monotonic sequence number + CRC32). Survives mid-write power loss and automatically heals single-slot SEU corruption |
| [`mode_fdir.h`](mode_fdir.h) / [`mode_fdir.c`](mode_fdir.c) | Spacecraft mode & FDIR state machine matching [`01_conops_and_modes.md`](../../systems/01_conops_and_modes.md): FRAM-persisted `1800 s` deploy / `2700 s` RF timers, `10 s` brownout debounce (`< 6.8 V`), `-10 °C` / `+45 °C` thermal shedding, `>= 3` WDT reset escalation, 2-strike payload LCL latch (`pay_lcl_trips`), ground-gated `SAFE` exit for latch/fault reasons, and incomplete deploy/detumble restoration |
