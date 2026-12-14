"""Render a fixed 20 ms gap example and a measured error sweep as standalone SVG."""

from math import isclose, isfinite
from xml.sax.saxutils import escape


def render(sweep: list[dict]) -> str:
    """Use the MATLAB sweep CSV rows, restricting the plot to gap starts 400..500 ms."""
    window = range(400, 501)
    values = {}
    for row in sweep:
        start = int(float(row["start_ms"]))
        if float(row["gap_ms"]) != 20 or start not in window:
            continue
        if start in values:
            raise ValueError(f"duplicate gap start {start} ms")
        truth, estimate = float(row["truth_J"]), float(row["all_J"])
        if not isclose(truth, 12.696, abs_tol=1e-8) or not isfinite(estimate):
            raise ValueError(f"unexpected energy data at {start} ms")
        values[start] = truth, estimate
    if set(values) != set(window):
        raise ValueError("expected one 20 ms gap per start time from 400 to 500 ms")
    truth, filled = values[450]
    if not isclose(filled, 12.0, abs_tol=1e-8):
        raise ValueError("450 ms gap should mask the entire pulse")
    error = {t: 100 * (est - ref) / ref for t, (ref, est) in values.items()}
    if any(not -6 <= e <= 4 for e in error.values()):
        raise ValueError("error exceeds the plotted range")

    ink, muted, grid = "#142F47", "#486376", "#D8E3EA"
    teal, rust = "#007364", "#B5401A"
    left, right = 90, 1010
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="640" '
        'viewBox="0 0 1060 640" role="img" aria-labelledby="title desc">',
        '<title id="title">Impact of a 20 ms data gap on energy estimation</title>',
        f'<desc id="desc">A gap covering the pulse from 450 to 470 ms leaves two '
        f'12 W endpoints. The signed energy error is {error[450]:.2f} percent for '
        f'this gap and {error[430]:+.2f} percent for a gap starting at 430 ms.</desc>',
        '<rect width="1060" height="640" fill="#FFFFFF"/>',
        '<g font-family="Segoe UI, Helvetica, Arial, sans-serif">',
    ]

    def x(t):
        return left + (t - 400) * (right - left) / 100

    def y(e):
        return 456 - 17 * e

    def label(a, b, content, size=15, color=muted, weight=400, anchor="start"):
        svg.append(f'<text x="{a:.2f}" y="{b:.2f}" text-anchor="{anchor}" '
                   f'fill="{color}" font-size="{size}" font-weight="{weight}">'
                   f'{escape(str(content))}</text>')

    def line(a, b, c, d, color=grid, width=1, dashed=False):
        dash = ' stroke-dasharray="8 5"' if dashed else ''
        svg.append(f'<line x1="{a:.2f}" y1="{b:.2f}" x2="{c:.2f}" y2="{d:.2f}" '
                   f'stroke="{color}" stroke-width="{width}"{dash}/>')

    label(38, 39, "A 20 ms gap can hide an entire load pulse", 28, ink, 700)
    label(38, 67, f"Missing 20 of 1,000 samples cuts the estimated energy from "
          f"{truth:.3f} J to {filled:.3f} J when the gap covers the pulse.", 17)
    label(38, 109, "Power (W)", 19, ink, 700)
    line(698, 103, 736, 103, teal, 3.5)
    label(746, 109, "True power", 16, ink, 600)
    line(866, 103, 905, 103, rust, 3.5, True)
    label(915, 109, "Linear fill", 16, ink, 600)

    # The last missing 1 ms interval begins at 469 ms. At 470 ms sampling resumes.
    a, b = x(450), x(470)
    svg.append(f'<rect x="{a}" y="128" width="{b-a}" height="138" fill="#FFF0E4"/>')
    for t in range(400, 501, 10):
        for top, bottom in ((128, 266), (388, 558)):
            if top == 388 or not 450 < t < 470:
                line(x(t), top, x(t), bottom, "#EAF0F4")
            label(x(t), bottom + 23, t, anchor="middle")
    for power in (0, 12, 30, 46.8):
        h = 266 - 2.5 * power
        line(left, h, right, h)
        label(left - 13, h + 5, power, anchor="end")
    svg.append(f'<path d="M{left} 236 H{a} V149 H{b} V236 H{right}" '
               f'fill="none" stroke="{teal}" stroke-width="3.5" stroke-linejoin="round"/>')
    line(a, 236, b, 236, rust, 3.5, True)
    label((a + b) / 2, 188, "20 ms gap", 18, rust, 700, "middle")
    label((a + b) / 2, 211, "450 to 470 ms", 15, rust, 500, "middle")
    label(x(450), 315, "Time in record (ms)", 16, ink, 600, "middle")
    line(38, 335, 1022, 335)

    label(38, 368, "Signed energy error (%)", 19, ink, 700)
    label(right, 368, "Same gap length, shifted in 1 ms steps", 16, anchor="end")
    for tick in range(-6, 5, 2):
        line(left, y(tick), right, y(tick), grid if tick else "#7B95A8", 1 if tick else 1.5)
        label(left - 13, y(tick) + 5, f"{tick:+}" if tick else "0", anchor="end")
    points = " ".join(f"{x(t):.2f},{y(error[t]):.2f}" for t in window)
    svg.append(f'<polyline points="{points}" fill="none" stroke="{ink}" '
               'stroke-linejoin="round" stroke-width="2.8"/>')
    for t, color, dx, anchor in ((430, teal, -18, "end"), (450, rust, 18, "start")):
        cx, cy = x(t), y(error[t])
        svg.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="6.5" '
                   f'stroke="#FFFFFF" stroke-width="2" fill="{color}"/>')
        label(cx + dx, cy + 5, f"{t} ms   {error[t]:+.2f}%", 17, color, 700, anchor)
    label(x(450), 611, "Start of 20 ms gap (ms)", 16, ink, 600, "middle")
    svg.append("</g></svg>")
    return "\n".join(svg) + "\n"
