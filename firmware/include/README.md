# Firmware Headers & Pinmap (`firmware/include/`)

Shared data types, hardware abstraction interface, and auto-generated hardware pin definitions locked to [`systems/stack_pinout.csv`](../../systems/stack_pinout.csv) and [`systems/obc_pinout.csv`](../../systems/obc_pinout.csv).

---

## Files

| Header | Purpose |
| :--- | :--- |
| [`cubesat_types.h`](cubesat_types.h) | Core status codes (`cs_status_t`), spacecraft modes, FDIR reasons, and power rail enums (`RAIL_COUNT`) shared across OBC, EPS, and host tests |
| [`hal.h`](hal.h) | Platform-independent HAL contract for GPIO/inhibit reads, FRAM R/W, CAN RX/TX, I²C transactions + 9-clock bus recovery, ADC/telemetry, and WDT kicks |
| [`hw_pinmap_autogen.h`](hw_pinmap_autogen.h) | **Auto-generated** — `104` PC/104 stack pins (`STACK_H1_*`, `STACK_H2_*`), `64` OBC MCU pins (`OBC_PIN_*`), `enum csp_node_addr`, and compile-time `_Static_assert` checks |

## Keeping `hw_pinmap_autogen.h` Synced

Never hand-edit `hw_pinmap_autogen.h`. Regenerate and verify it directly from the locked CSVs:

```bash
python3 tools/gen_pinmap.py          # Regenerate header
python3 tools/gen_pinmap.py --check  # CI drift check (also run inside tools/verify_all.py)
```
