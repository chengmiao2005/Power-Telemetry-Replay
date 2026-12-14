"""Independent telemetry reference using integer microwatts and 1 ms bins."""

from collections.abc import Iterable
from math import nan


def _integer(x: object) -> bool:
    # Integral floats may come from a numeric CSV reader. Reject bool and NaN/Inf.
    return type(x) is int or (type(x) is float and x.is_integer())


def replay(frames: Iterable[tuple], n: int, max_gap_ms: int = 3) -> dict:
    """Return three power traces and energy estimates for n expected samples.

    Frames are (tick_ms, seq8, voltage_mV, current_mA) in arrival order.
    Only unambiguous valid measurements may anchor an interpolation.
    max_gap_ms applies only to the limited trace. Zero disables its fills.
    """
    if type(n) is not int or n < 1:
        raise ValueError("n must be a positive integer")
    if type(max_gap_ms) is not int or max_gap_ms < 0:
        raise ValueError("max_gap_ms must be a nonnegative integer")

    readings: dict[int, set[tuple[int, int]]] = {}
    invalid = duplicates = 0
    for frame in frames:
        if len(frame) != 4 or not all(map(_integer, frame)):
            invalid += 1
            continue
        tick, seq, mv, ma = map(int, frame)
        if not (0 <= tick < n and seq == (250 + tick) % 256
                and 0 <= mv <= 15_000 and 0 <= ma <= 5_000):
            invalid += 1
            continue
        pairs = readings.setdefault(tick, set())
        if (mv, ma) in pairs:
            duplicates += 1
        else:
            pairs.add((mv, ma))

    # Compare V/I pairs before multiplying. Different pairs can give equal power.
    anchors = {}
    raw = [nan] * n
    for tick, pairs in readings.items():
        if len(pairs) == 1:
            mv, ma = next(iter(pairs))
            anchors[tick] = mv * ma
            raw[tick] = anchors[tick] / 1_000_000

    short, full = raw.copy(), raw.copy()
    missing = n - len(anchors)
    observed_nj = sum(anchors.values())  # 1 microwatt x 1 ms = 1 nanojoule
    # Twice the gap energy in nJ is integral even for half-unit averages.
    short_twice_nj = full_twice_nj = 2 * observed_nj
    max_gap = short_filled = full_filled = 0
    left = -1
    for right in [*sorted(anchors), n]:
        gap = right - left - 1
        max_gap = max(max_gap, gap)
        if gap and left >= 0 and right < n:
            a, b = anchors[left], anchors[right]
            span = right - left
            for tick in range(left + 1, right):
                value = ((right - tick) * a + (tick - left) * b) / (span * 1_000_000)
                full[tick] = value
                if gap <= max_gap_ms:
                    short[tick] = value
            # Sum the arithmetic progression analytically, independently of the trace.
            full_twice_nj += gap * (a + b)
            full_filled += gap
            if gap <= max_gap_ms:
                short_twice_nj += gap * (a + b)
                short_filled += gap
        left = right

    return {
        "power_W": raw, "short_W": short, "all_W": full,
        "invalid_rows": invalid, "duplicates": duplicates,
        "conflicts": len(readings) - len(anchors), "missing": missing,
        "short_filled": short_filled, "unresolved": missing - short_filled,
        "max_gap": max_gap,
        "observed_J": observed_nj / 1e9, "lower_J": observed_nj / 1e9,
        "upper_J": (observed_nj + missing * 75_000_000) / 1e9,
        "short_J": short_twice_nj / 2e9 if short_filled == missing else nan,
        "all_J": full_twice_nj / 2e9 if full_filled == missing else nan,
    }
