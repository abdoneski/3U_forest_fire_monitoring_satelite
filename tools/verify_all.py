#!/usr/bin/env python3
"""Master end-to-end verification suite for the 3U Wildfire-Monitoring CubeSat.

Runs every automated check across systems, KiCad 10 hardware, ngspice sims,
autgenerated pinmap, freestanding ARM firmware (+ zero-heap nm audit), and host ctest/SIL.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_step(label: str, cmd: list[str]) -> bool:
    print(f"\n>>> [{label}] {' '.join(cmd)}", flush=True)
    res = subprocess.run(cmd, cwd=str(REPO_ROOT), text=True)
    if res.returncode != 0:
        print(f"!!! FAIL: {label} (exit {res.returncode})", file=sys.stderr)
        return False
    print(f"--- PASS: {label}")
    return True


def check_zero_heap(elf: Path) -> bool:
    print(f"\n>>> [HEAP AUDIT] {elf.relative_to(REPO_ROOT)}")
    if not elf.is_file():
        print(f"!!! FAIL: missing {elf}", file=sys.stderr)
        return False
    res = subprocess.run(["arm-none-eabi-nm", str(elf)], capture_output=True, text=True, check=True)
    bad = [
        line for line in res.stdout.splitlines()
        if any(tok in line.split() for tok in ("malloc", "calloc", "realloc", "free", "_sbrk"))
    ]
    if bad:
        print(f"!!! FAIL: dynamic heap symbols found in {elf.name}: {bad}", file=sys.stderr)
        return False
    sz = subprocess.run(["arm-none-eabi-size", str(elf)], capture_output=True, text=True, check=True)
    print(sz.stdout.strip())
    print(f"--- PASS: {elf.name} (0 heap symbols)")
    return True


def main() -> int:
    steps = [
        ("Power Budget", ["python3", "tools/power_budget.py"]),
        ("ICD Pinout", ["python3", "tools/check_icd.py"]),
        ("KiCad 6-Board Verify", ["python3", "tools/verify_hardware.py"]),
        ("ngspice 5-Deck Sims", ["python3", "tools/run_spice_sims.py"]),
        ("Pinmap Sync", ["python3", "tools/gen_pinmap.py", "--check"]),
        ("Host CMake Configure", ["cmake", "-B", "firmware/build_host", "firmware"]),
        ("Host CMake Build", ["cmake", "--build", "firmware/build_host"]),
        ("Host CTest + 3-Orbit SIL", ["ctest", "--test-dir", "firmware/build_host", "--output-on-failure"]),
        ("ARM CMake Configure", ["cmake", "-B", "firmware/build_arm", "-DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi.cmake", "firmware"]),
        ("ARM CMake Build", ["cmake", "--build", "firmware/build_arm"]),
    ]
    ok = True
    for label, cmd in steps:
        if not run_step(label, cmd):
            ok = False
            break
    if ok:
        ok = check_zero_heap(REPO_ROOT / "firmware" / "build_arm" / "obc_flight.elf") and ok
        ok = check_zero_heap(REPO_ROOT / "firmware" / "build_arm" / "eps_supervisor.elf") and ok

    if not ok:
        print("\n=== VERIFY_ALL: FAILED ===", file=sys.stderr)
        return 1
    print("\n=== VERIFY_ALL: PASSED (ALL GATES GREEN) ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
