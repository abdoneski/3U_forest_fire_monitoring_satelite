# Host Unit Tests (`firmware/tests/`)

Five C11 unit test suites compiled with `-Wall -Wextra -Werror` on Linux `gcc` and executed via `ctest` alongside the 3-orbit SIL (`test_orbital_sil`).

---

## Test Matrix (`6/6 PASS` in `0.05 s`)

| Test File | What It Verifies |
| :--- | :--- |
| [`test_fram_crc.c`](test_fram_crc.c) | IEEE CRC-32 correctness, dual-copy FRAM atomic writes, simulated mid-write power loss, and single-slot SEU corruption auto-healing |
| [`test_csp_packets.c`](test_csp_packets.c) | CSP/PUS encoding, CAN CFP multi-frame fragmentation/reassembly, `dlc <= 8` checks, stream `{src, dst, id}` validation, orphan `MORE` rejection, and `500 ms` timeout |
| [`test_i2c_recovery.c`](test_i2c_recovery.c) | I²C stuck-SDA lockup detection and autonomous 9-clock recovery sequence restoring clean bus transfers |
| [`test_fdir_modes.c`](test_fdir_modes.c) | `1800 s` deploy / `2700 s` RF silence timers, `10 s` brownout debounce, thermal `SAFE` triggers, WDT escalation, 2-strike payload LCL latch, ground-gated `SAFE` exit |
| [`test_eps_supervisor.c`](test_eps_supervisor.c) | Beta-equation NTC LUT (`-20..+45 °C`), `<0 °C` cold-charge lockout, Schmitt heater hysteresis, default-HIGH `pay_veto`, LCL cooldown/latch, `obc_reset_pulse` on WDT timeout |
| `test_orbital_sil` ([`../sim/orbital_sil.c`](../sim/README.md)) | Full coupled 3-orbit (`17,040 s`) fault-injected SIL mission simulation |

## Run Tests

```bash
cmake -B firmware/build_host firmware
cmake --build firmware/build_host
ctest --test-dir firmware/build_host --output-on-failure
```

*Rev B `[MINOR]` notes:* Add explicit reboot-restore assertion for `pay_lcl_trips` in `test_fdir_modes.c` and standalone `RAIL_VBAT_PAY` cooldown check in `test_eps_supervisor.c`.
