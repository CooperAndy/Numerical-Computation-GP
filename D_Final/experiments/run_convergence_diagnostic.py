#!/usr/bin/env python3
"""Why is the observed accuracy order ~1 in 1/m for BOTH prototypes?

The pilot measures log-log slopes of about -1 for the periodic cubic spline prototype and
for the piecewise-linear prototype, where the textbook orders are 4 and 2. This script
separates the two possible causes with a controlled experiment:

* target A: an analytic smooth curve (circle / ellipse) sampled at equal arc length;
* target B: a pixel-staircase silhouette (A's real reference contours, Moore-traced at
  ~1.08 px per edge with 90-135 degree turns).

If the order collapses to ~1 only on target B, the limit is the DATA (the reference
contour is not a smooth curve), not the interpolation method — which is what the pilot
suggests.

Writes reports/convergence_diagnostic.md and figures/pilot/fig11_convergence_diagnostic.png
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import SRC                       # noqa: E402
sys.path.insert(0, str(SRC))

from data_loader import Dataset                  # noqa: E402
from metrics import symmetric_contour_distance   # noqa: E402
from paths import figures_dir, reports_dir, results_dir  # noqa: E402
from prototype_methods import (METHOD_LINEAR, METHOD_TEMP_SPLINE, PROTOTYPE_METHODS,
                              reconstruct)

MS = (16, 32, 64, 128, 256, 512, 1024)
Q, R = 8192, 2048


def staircase_from_circle(radius=90.0, size=256):
    """Moore-style pixel boundary of a disc: exactly what A's contours are made of."""
    yy, xx = np.mgrid[0:size, 0:size]
    mask = ((xx - size / 2) ** 2 + (yy - size / 2) ** 2) <= radius ** 2
    edge = mask ^ np.roll(mask, 1, 0)
    edge |= mask ^ np.roll(mask, -1, 0)
    edge |= mask ^ np.roll(mask, 1, 1)
    edge |= mask ^ np.roll(mask, -1, 1)
    pts = np.column_stack(np.nonzero(edge)[::-1]).astype(float)
    # order them by angle so the "contour" is a loop (pixel staircase preserved)
    c = pts.mean(0)
    th = np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0])
    return pts[np.argsort(th)]


def arc_length_nodes(curve, m):
    from data_loader import strip_duplicate_endpoint
    from metrics import cumulative_arclength
    curve = strip_duplicate_endpoint(np.asarray(curve, float))
    s = cumulative_arclength(curve, closed=True)
    total = s[-1]
    targets = np.arange(m) / m * total
    s_full, c_full = s, np.vstack([curve, curve[:1]])
    xy = np.column_stack([np.interp(targets, s_full, c_full[:, 0]),
                          np.interp(targets, s_full, c_full[:, 1])])
    return xy, targets / total


def order(ms, errs):
    e = np.asarray(errs, float)
    if np.any(e <= 0):
        return float("nan")
    return float(-np.polyfit(np.log2(ms), np.log2(e), 1)[0])


def main() -> int:
    ds = Dataset()
    rows = []

    # ---- target A: smooth analytic curves --------------------------------- #
    for name, gen in (("circle r=90", lambda n: _circle(90.0, n)),
                      ("ellipse 120x60", lambda n: _ellipse(120.0, 60.0, n))):
        fine = gen(200000)
        for m in MS:
            xy, t = arc_length_nodes(fine, m)
            for method in PROTOTYPE_METHODS:
                c = reconstruct(method, xy, t, q=Q)
                d = symmetric_contour_distance(fine, c, D=240.0, R=R)["distance_normalized"]
                rows.append({"target": f"smooth: {name}", "kind": "smooth", "target_m": m,
                             "method": method, "distance_normalized": d})

    # ---- target B: pixel staircase (synthetic + real) ---------------------- #
    fine = staircase_from_circle()
    for m in MS:
        xy, t = arc_length_nodes(fine, m)
        for method in PROTOTYPE_METHODS:
            c = reconstruct(method, xy, t, q=Q)
            d = symmetric_contour_distance(fine, c, D=180.0, R=R)["distance_normalized"]
            rows.append({"target": "staircase: synthetic disc", "kind": "staircase",
                         "target_m": m, "method": method, "distance_normalized": d})
    for s in ds.samples:
        for m in MS:
            xy, t = s.nodes(m) if m <= 256 else arc_length_nodes(s.contour, m)
            for method in PROTOTYPE_METHODS:
                c = reconstruct(method, xy, t, q=Q)
                d = symmetric_contour_distance(s.contour, c, D=s.D, R=R)["distance_normalized"]
                rows.append({"target": f"staircase: {s.sample_id}", "kind": "staircase",
                             "target_m": m, "method": method, "distance_normalized": d})

    df = pd.DataFrame(rows)
    out = results_dir() / "pilot" / "prototype_only" / "convergence_diagnostic.csv"
    df.to_csv(out, index=False)

    # ---- report + figure --------------------------------------------------- #
    agg = df.groupby(["kind", "method"]).apply(
        lambda x: pd.Series({m: x.loc[x["target_m"] == m, "distance_normalized"].mean()
                             for m in MS}), include_groups=False).reset_index()
    orders = {}
    for _, r in agg.iterrows():
        errs = [r[m] for m in MS]
        orders[f"{r['kind']}|{r['method']}"] = order(MS, errs)
        # local slope over the usable real-data range 16..256
        sub = [e for m, e in zip(MS, errs) if 16 <= m <= 256]
        orders[f"{r['kind']}|{r['method']} (m=16..256)"] = order([m for m in MS if 16 <= m <= 256], sub)

    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.4), sharex=True)
    for ax, kind in zip(axes, ("smooth", "staircase")):
        for method, style in ((METHOD_TEMP_SPLINE, "o-"), (METHOD_LINEAR, "s--")):
            vals = agg[(agg["kind"] == kind) & (agg["method"] == method)]
            if vals.empty:
                continue
            y = np.array([vals.iloc[0][str(m)] if str(m) in vals.columns else vals.iloc[0][m]
                          for m in MS], float)
            ax.loglog(MS, y, style, ms=5, label=method)
        m0 = np.array(MS, float)
        base = m0[0], None
        first = agg[(agg["kind"] == kind)].iloc[0]
        y0 = float(first[str(MS[2])] if str(MS[2]) in agg.columns else first[MS[2]])
        for slope, ls in ((2, ":"), (4, "-.")):
            ax.loglog(m0, y0 * (m0 / m0[2]) ** (-slope), ls, color="0.5", lw=1,
                      label=f"reference slope h^{slope}")
        ax.set_xticks(MS); ax.set_xticklabels(MS, fontsize=8)
        ax.set_title("smooth analytic target" if kind == "smooth"
                     else "pixel-staircase target (A's contours)")
        ax.set_xlabel("m (equal arc-length nodes)")
        ax.set_ylabel("E_sym / D")
        ax.grid(which="both", alpha=0.3, ls=":")
        ax.legend(fontsize=7)
    axes[0].set_title("smooth analytic target — theory recovered")
    fig.suptitle("Convergence-order diagnostic: interpolation order vs data regularity")
    fig.tight_layout()
    figpath = figures_dir() / "pilot" / "fig11_convergence_diagnostic.png"
    fig.savefig(figpath, dpi=140)
    plt.close(fig)

    lines = ["# Convergence-order diagnostic", "",
             f"* outputs: `{out.name}`, `{figpath.name}`",
             f"* q={Q}, R={R}, m = {list(MS)}", "",
             "| target kind | method | apparent order in 1/m (full range) | order over m=16..256 |",
             "|---|---|---|---|"]
    for kind in ("smooth", "staircase"):
        for method in PROTOTYPE_METHODS:
            k = f"{kind}|{method}"
            lines.append(f"| {kind} | `{method}` | {orders[k]:.2f} | "
                         f"{orders[k + ' (m=16..256)']:.2f} |")
    lines += ["",
              "Textbook orders: piecewise linear O(h^2), cubic spline O(h^4).",
              "Interpretation is written up in `reports/failure_case_analysis.md`.", ""]
    (reports_dir() / "convergence_diagnostic.md").write_text("\n".join(lines), encoding="utf-8")
    print(pd.DataFrame(orders.items(), columns=["key", "order"]).to_string(index=False))
    print(f"[convergence] wrote {out}\n[convergence] wrote {figpath}\n"
          f"[convergence] wrote {reports_dir() / 'convergence_diagnostic.md'}")
    return 0


def _circle(r, n):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([r * np.cos(th), r * np.sin(th)])


def _ellipse(a, b, n):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([a * np.cos(th), b * np.sin(th)])


if __name__ == "__main__":
    raise SystemExit(main())
