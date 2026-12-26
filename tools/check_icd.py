#!/usr/bin/env python3
"""Validate systems/stack_pinout.csv for the 104-pin PC/104 CubeSat bus."""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parent.parent / "systems" / "stack_pinout.csv"
REQUIRED_COLUMNS = [
    "connector",
    "pin",
    "signal_name",
    "type",
    "voltage_v",
    "max_current_a",
    "source_board",
    "dest_boards",
    "notes",
]
REQUIRED_SIGNALS = {
    "VBAT_RAW",
    "3V3_AO",
    "CAN1_H",
    "CAN1_L",
    "OBC_WDT_KICK",
    "EPS_RST_OBC_N",
    "RBF_SENSE_N",
    "GND",
}
DERATED_AMPS_PER_PIN = 1.0  # Conservative Samtec ESQ rating under LEO vacuum/thermal
MIN_GND_PINS = 12


def main() -> int:
    if not CSV_PATH.is_file():
        print(f"ERROR: Missing pinout CSV: {CSV_PATH}", file=sys.stderr)
        return 1

    errors: list[str] = []
    seen_slots: set[tuple[str, int]] = set()
    signal_pins: dict[str, list[str]] = defaultdict(list)
    signal_types: dict[str, set[str]] = defaultdict(set)
    pwr_max_current: dict[str, float] = {}
    type_counts: Counter[str] = Counter()

    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != REQUIRED_COLUMNS:
            print(
                f"ERROR: Unexpected columns: {reader.fieldnames}\n"
                f"       Expected:           {REQUIRED_COLUMNS}",
                file=sys.stderr,
            )
            return 1

        rows = list(reader)

    if len(rows) != 104:
        errors.append(f"Expected exactly 104 rows, found {len(rows)}")

    for idx, row in enumerate(rows, start=2):
        conn = row["connector"].strip()
        try:
            pin = int(row["pin"].strip())
        except ValueError:
            errors.append(f"Line {idx}: Invalid pin number '{row['pin']}'")
            continue

        sig = row["signal_name"].strip()
        sig_type = row["type"].strip()
        slot_label = f"{conn}-{pin}"

        if conn not in ("H1", "H2") or not (1 <= pin <= 52):
            errors.append(f"Line {idx}: Out-of-range slot {slot_label}")
        if (conn, pin) in seen_slots:
            errors.append(f"Line {idx}: Duplicate connector+pin {slot_label}")
        seen_slots.add((conn, pin))

        if not sig:
            errors.append(f"Line {idx}: Empty signal_name on {slot_label}")
            continue

        signal_pins[sig].append(slot_label)
        signal_types[sig].add(sig_type)
        type_counts[sig_type] += 1

        if sig_type == "PWR":
            try:
                cur = float(row["max_current_a"].strip())
            except ValueError:
                errors.append(f"Line {idx}: Invalid max_current_a on PWR pin {slot_label}")
                continue
            if sig in pwr_max_current and pwr_max_current[sig] != cur:
                errors.append(
                    f"Inconsistent max_current_a for {sig}: "
                    f"{pwr_max_current[sig]} A vs {cur} A ({slot_label})"
                )
            pwr_max_current[sig] = cur

    # Ensure every H1/H2 pin 1..52 is populated
    expected_slots = {(c, p) for c in ("H1", "H2") for p in range(1, 53)}
    missing_slots = sorted(expected_slots - seen_slots)
    if missing_slots:
        errors.append(f"Missing slots ({len(missing_slots)}): {missing_slots[:10]}")

    # Required signals present
    for req in sorted(REQUIRED_SIGNALS):
        if req not in signal_pins:
            errors.append(f"Missing required signal: {req}")

    # GND count check
    gnd_count = len(signal_pins.get("GND", []))
    if gnd_count < MIN_GND_PINS:
        errors.append(f"Insufficient GND pins: {gnd_count} < {MIN_GND_PINS}")

    # Uniqueness of non-PWR / non-GND / non-SPARE / non-RESERVED signal names
    for sig, slots in sorted(signal_pins.items()):
        types = signal_types[sig]
        if len(types) > 1:
            errors.append(f"Signal {sig} has conflicting types: {sorted(types)}")
        sig_type = next(iter(types))
        if sig_type in ("PWR", "GND", "SPARE", "RESERVED"):
            continue
        if len(slots) > 1:
            errors.append(f"Duplicate non-power signal {sig} on pins {slots}")

    # Derated ampacity check for every power rail
    print("=== POWER RAIL AMPACITY CHECK (1.0 A/pin derated) ===")
    for sig in sorted(pwr_max_current):
        pins = signal_pins[sig]
        cap_a = len(pins) * DERATED_AMPS_PER_PIN
        req_a = pwr_max_current[sig]
        status = "PASS" if cap_a >= req_a else "FAIL"
        print(f"  {sig:<14s} | {len(pins)} pins ({cap_a:4.1f} A cap) vs {req_a:4.1f} A max -> {status}")
        if cap_a < req_a:
            errors.append(f"Power rail {sig} under-pinned: {cap_a:.1f} A < {req_a:.1f} A")

    print("\n=== PC/104 PINOUT SUMMARY ===")
    print(f"  Total Rows       : {len(rows)} / 104")
    print(f"  GND Pins         : {gnd_count} (min {MIN_GND_PINS})")
    print(f"  Type Breakdown   : {dict(sorted(type_counts.items()))}")
    print(f"  Required Signals : {len(REQUIRED_SIGNALS)}/{len(REQUIRED_SIGNALS)} checked")

    if errors:
        print("\n=== ICD CHECK FAILED ===", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("\n=== ICD CHECK PASSED (0 violations) ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
