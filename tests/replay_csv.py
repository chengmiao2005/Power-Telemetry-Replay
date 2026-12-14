"""Replay a telemetry CSV with the independent Python reference."""

import argparse
import csv
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path

from oracle import replay

HEADER = ("tick_ms", "seq8", "voltage_mV", "current_mA")


def frames(stream, n):
    """Fail on schema errors, but let the oracle count bad data rows."""
    rows = csv.reader(stream, strict=True)
    if tuple(next(rows, ())) != HEADER:
        raise ValueError("Expected header: " + ",".join(HEADER))
    for row in rows:
        if not row:
            continue
        if len(row) != 4:
            raise ValueError(f"Line {rows.line_num}: expected four columns")
        try:
            values = [Decimal(value) for value in row]
        except InvalidOperation:
            yield ()
            continue
        # Do not round a fractional ADC reading into a legal integer via float.
        # Bound values before int() so malformed exponents cannot cause huge ints.
        if all(x.is_finite() and 0 <= x <= max(n, 15_000) and x == x.to_integral_value()
               for x in values):
            yield tuple(map(int, values))
        else:
            yield ()


def report(stream, samples, max_gap=3, trace=False):
    result = replay(frames(stream, samples), samples, max_gap)
    out = {"samples": samples, "max_gap_ms": max_gap}
    for key, value in result.items():
        if isinstance(value, list):
            if trace:
                out[key] = [v if math.isfinite(v) else None for v in value]
        else:
            out[key] = value if math.isfinite(value) else None
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="CSV with header " + ",".join(HEADER))
    parser.add_argument("--samples", type=int, required=True,
                        help="expected 1 ms samples, including missing start and end frames")
    parser.add_argument("--max-gap", type=int, default=3, metavar="MS",
                        help="largest interior gap to fill in the limited trace (default 3)")
    parser.add_argument("--trace", action="store_true",
                        help="include the three power traces, with null at missing ticks")
    args = parser.parse_args()
    try:
        with args.capture.open("r", encoding="utf-8-sig", newline="") as stream:
            data = report(stream, args.samples, args.max_gap, args.trace)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(data, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
