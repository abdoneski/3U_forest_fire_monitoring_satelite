#!/usr/bin/env python3
"""Run all ngspice circuit verification decks under hardware/*/sim/*.cir.

Each SPICE deck must print `SIM_RESULT: PASS` and no `SIM_RESULT: FAIL`.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HW_DIR = REPO_ROOT / "hardware"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--filter", help="Substring filter for deck paths")
    args = ap.parse_args()

    decks = sorted(HW_DIR.glob("*/sim/*.cir"))
    if args.filter:
        decks = [d for d in decks if args.filter in str(d)]
    if not decks:
        print("ERROR: No .cir SPICE decks found.", file=sys.stderr)
        return 1

    failed = 0
    print(f"=== NGSPICE VERIFICATION ({len(decks)} decks) ===")
    for deck in decks:
        rel = deck.relative_to(REPO_ROOT)
        r = subprocess.run(["ngspice", "-b", str(deck)], capture_output=True, text=True)
        out = r.stdout + "\n" + r.stderr
        passes = out.count("SIM_RESULT: PASS")
        fails = out.count("SIM_RESULT: FAIL")
        status = "PASS" if (r.returncode == 0 and passes > 0 and fails == 0) else "FAIL"
        print(f"  [{status}] {rel} (rc={r.returncode}, pass_lines={passes}, fail_lines={fails})")
        for line in out.splitlines():
            if any(k in line for k in ("MEAS_", "SIM_RESULT:", "vout_", "i_sel", "loss_", "rej_", "t_trip", "v_drop", "v_rst", "v_tia")):
                print(f"         {line.strip()}")
        if status != "PASS":
            failed += 1
            if passes == 0 and fails == 0:
                print("--- TAIL ---")
                print("\n".join(out.splitlines()[-25:]))

    if failed:
        print(f"\n=== NGSPICE VERIFICATION FAILED ({failed}/{len(decks)} failed) ===", file=sys.stderr)
        return 1
    print("\n=== NGSPICE VERIFICATION PASSED ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
