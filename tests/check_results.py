"""Check exported MATLAB data using a frame oracle and a closed-form gap sum."""

import argparse
import csv
import io
import math
from pathlib import Path

from figure import render
from oracle import replay
from replay_csv import HEADER

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
WIDTHS = (1, 3, 4, 20)
FILES = ("directed.csv", "traces.csv", "sweep.csv")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames or []
        if not names or len(set(names)) != len(names):
            raise ValueError(f"{path.name}: missing header or duplicate columns")
        if path.name == "mixed_capture.csv" and tuple(names) != HEADER:
            raise ValueError(f"{path.name}: unexpected input schema")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name}:{reader.line_num}: incorrect column count")
            rows.append(row)
        return rows


def compare(row, expected, label):
    if set(row) != set(expected):
        raise AssertionError(f"Unexpected fields in {label}: {set(row) ^ set(expected)}")
    for field, target in expected.items():
        raw = row[field]
        if isinstance(target, str):
            ok = raw == target
        else:
            actual = float(raw)
            ok = ((math.isnan(target) and math.isnan(actual))
                  or math.isclose(actual, target, rel_tol=0, abs_tol=1e-9))
        if not ok:
            raise AssertionError(f"{label} {field}: got {raw}, expected {target}")


def cases():
    flat = [(t, (250 + t) % 256, 12000, 1000) for t in range(1000)]
    pulse = [(t, s, 11700, 4000) if 450 <= t < 470 else (t, s, v, i)
             for t, s, v, i in flat]
    truth = [v*i/1e6 for _, _, v, i in pulse]
    yield "clean", pulse, truth
    for name, start, width in [
        ("idle_20", 100, 20), ("before_rise_20", 430, 20), ("hidden_20", 450, 20),
        ("first_20", 0, 20), ("last_20", 980, 20), ("pre_3", 447, 3), ("pre_4", 446, 4),
    ]:
        yield name, pulse[:start] + pulse[start+width:], truth
    yield "flat_20", flat[:450] + flat[470:], [12.0] * 1000
    yield "sparse_20", [r for r in pulse if r[0] % 50 != 25], truth
    yield "bad_wrap", pulse[:6] + [(6, 256, 12000, 1000)] + pulse[7:], truth
    yield "reordered", pulse[::-1] + [pulse[i] for i in (0, 6, 450, 469)], truth
    mixed = [tuple(map(int, r.values())) for r in read(ROOT / "examples/mixed_capture.csv")]
    yield "mixed", mixed, [12 + 0.6*t for t in range(32)]
    yield "empty", [], truth


def check_cases(directed, traces):
    table = {r["name"]: r for r in directed}
    snippets = {(r["name"], int(r["tick_ms"])): r for r in traces}
    if len(table) != len(directed) or len(snippets) != len(traces):
        raise AssertionError("Duplicate summary or trace key")
    for name, frames, truth in cases():
        results = replay(frames, len(truth))
        signals = {key: results.pop(key) for key in ("power_W", "short_W", "all_W")}
        expected = dict(name=name, n=len(truth), received=len(frames),
                        truth_J=math.fsum(truth)/1000, **results)
        compare(table.pop(name), expected, name)
        if name in ("mixed", "pre_3", "before_rise_20", "hidden_20"):
            for t in range(32) if name == "mixed" else range(420, 491):
                samples = {key: signal[t] for key, signal in signals.items()}
                compare(snippets.pop((name, t)), dict(name=name, tick_ms=t, truth_W=truth[t],
                        **samples), (name, t))
    if table or snippets:
        raise AssertionError("Unexpected scenario or trace rows")


def power_tenths(t):
    return 468 if 450 <= t < 470 else 120


def check_sweep(rows):
    todo = {(width, tick) for width in WIDTHS for tick in range(1001-width)}
    for row in rows:
        width, start = int(row["gap_ms"]), int(row["start_ms"])
        if (width, start) not in todo:
            raise AssertionError(f"Unexpected or duplicate gap at width={width}, start={start}")
        todo.remove((width, start))
        end = start + width
        # Count the exact overlap with [450, 470). Units here are 0.1 W * 1 ms.
        overlap = max(0, min(end, 470) - max(start, 450))
        observed = (126960 - (120*width + 348*overlap)) / 10000
        estimate = math.nan
        if start > 0 and end < 1000:
            endpoints = power_tenths(start-1) + power_tenths(end)
            estimate = observed + width*endpoints / 20000
        expected = dict(gap_ms=width, start_ms=start, truth_J=12.696, all_J=estimate,
                        short_J=estimate if width <= 3 else math.nan,
                        observed_J=observed, lower_J=observed, upper_J=observed+width*0.075)
        compare(row, expected, (width, start))
    if todo:
        raise AssertionError(f"Missing {len(todo)} gap positions")


def summarize(rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["gap_ms", "positions", "both_anchors", "short_estimates",
                     "min_error_pct", "max_error_pct", "worst_abs_J"])
    for width in WIDTHS:
        group = [r for r in rows if int(r["gap_ms"]) == width]
        diffs = [float(r["all_J"]) - float(r["truth_J"]) for r in group
                 if math.isfinite(float(r["all_J"]))]
        limited = sum(math.isfinite(float(r["short_J"])) for r in group)
        writer.writerow([width, len(group), len(diffs), limited,
                         f"{min(diffs) * 100 / 12.696:.6f}", f"{max(diffs) * 100 / 12.696:.6f}",
                         f"{max(map(abs, diffs)):.6f}"])
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fresh", action="store_true", help="check local MATLAB output in build/")
    group.add_argument("--publish-local", action="store_true",
                       help="validate build/ then refresh docs/ locally, with no network access")
    args = parser.parse_args()
    folder = ROOT / "build" if (args.fresh or args.publish_local) else DOCS
    directed, traces, sweep = [read(folder / name) for name in FILES]
    check_cases(directed, traces)
    check_sweep(sweep)
    derived = {"summary.csv": summarize(sweep), "gap_effect.svg": render(sweep)}
    if args.publish_local:
        DOCS.mkdir(exist_ok=True)
        for name in FILES:
            derived[name] = (folder / name).read_text(encoding="utf-8-sig")
        for name, content in derived.items():
            (DOCS / name).write_text(content, encoding="utf-8", newline="\n")
    else:
        for name, content in derived.items():
            if (DOCS / name).read_text(encoding="utf-8") != content:
                raise AssertionError(f"{name} does not match the verified results")
    print(f"PASS {folder.name}/: {len(directed)} cases, {len(traces)} trace rows, "
          f"{len(sweep)} gap placements checked")
    print(derived["summary.csv"], end="")


if __name__ == "__main__":
    main()
