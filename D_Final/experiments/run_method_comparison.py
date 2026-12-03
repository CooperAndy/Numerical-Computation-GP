#!/usr/bin/env python3
"""Final paired comparison of the group's OFFICIAL reconstruction methods.

Reads the per-method results already produced by ``run_official_evaluation.py`` under
``results/official/<method_id>/official_raw.csv`` and compares them on a common grid:
20 vehicles x m = {16, 32, 64, 128, 256} x 2 methods = 200 settings.

This script never synthesises a missing method: if a method has no delivered curves, it
says so and exits non-zero. Prototype results under ``results/pilot/prototype_only/`` are
deliberately out of scope here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import SRC                        # noqa: E402
sys.path.insert(0, str(SRC))

import plotting as P                              # noqa: E402
from paths import figures_dir, reports_dir, results_dir  # noqa: E402

REQUIRED = ("sample_id", "method", "m", "q", "R", "distance_normalized", "distance_px",
            "iou", "validity_status", "metrics_status")


def load_method(method_id: str, root: Path) -> tuple[pd.DataFrame | None, str]:
    d = root / method_id
    f = d / "official_raw.csv"
    if not f.is_file():
        return None, f"missing {f.relative_to(root.parent)} — member has not delivered yet"
    df = pd.read_csv(f)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return None, f"{f}: missing columns {missing}"
    meta = {}
    mf = d / "run_metadata.json"
    if mf.is_file():
        meta = json.loads(mf.read_text())
    return df, meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--methods", default="B_Periodic_Cubic_Spline,E_Periodic_Linear")
    ap.add_argument("--root", default=None, help="default: results/official")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--figures-dir", default=None,
                    help="default: figures/official/comparison (pass a scratch dir in tests)")
    ap.add_argument("--report", default=None,
                    help="default: reports/official_method_comparison.md")
    args = ap.parse_args(argv)

    root = Path(args.root) if args.root else results_dir() / "official"
    wanted = [m.strip() for m in args.methods.split(",") if m.strip()]
    if len(wanted) < 2:
        print("[compare] at least two official methods are required", file=sys.stderr)
        return 2

    frames, absent, metas = [], [], {}
    for m in wanted:
        df, info = load_method(m, root)
        if df is None:
            absent.append((m, info))
        else:
            frames.append(df)
            metas[m] = info
    if absent:
        print(f"[compare] CANNOT RUN: {len(absent)} of {len(wanted)} official methods are "
              f"not available.\n" + "\n".join(f"  - {m}: {why}" for m, why in absent),
              file=sys.stderr)
        print("[compare] module D does not fabricate a missing method's curves; the "
              "comparison and the group's accuracy figures wait for that delivery.",
              file=sys.stderr)
        return 2

    df = pd.concat(frames, ignore_index=True)
    grid = df.groupby("method").apply(
        lambda x: frozenset(zip(x["sample_id"], x["m"])), include_groups=False)
    if len(set(grid)) != 1:
        only = {k: sorted(set(grid[k]) - set(grid[grid.index[0]]))[:3] for k in grid}
        print(f"[compare] the methods were not evaluated on the same grid: {only}",
              file=sys.stderr)
        return 2
    # the same evaluation convention is a precondition for comparing numbers: q and R are
    # compared across methods, the method names obviously differ
    per_conv = {m: (metas[m].get("R"), tuple(metas[m].get("q_observed", [])))
                for m in metas}
    distinct = sorted({str(v) for v in per_conv.values()})
    conv = [f"{m}: R={v[0]}, q={list(v[1])}" for m, v in sorted(per_conv.items())]
    if len(distinct) > 1:
        print(f"[compare] WARNING: methods were scored with different q/R settings: "
              f"{distinct}", file=sys.stderr)

    out = root / "comparison"
    out.mkdir(parents=True, exist_ok=True)
    fdir = Path(args.figures_dir) if args.figures_dir \
        else figures_dir() / "official" / "comparison"
    fdir.mkdir(parents=True, exist_ok=True)

    wide = df.pivot_table(index=["sample_id", "m"], columns="method",
                          values=["distance_normalized", "iou", "max_deviation_px"],
                          aggfunc="mean")
    wide.columns = ["|".join([str(x) for x in c if str(x)]) for c in wide.columns]
    wide = wide.reset_index()
    a, b = wanted[0], wanted[1]
    wide[f"delta_distance_{a}_minus_{b}"] = (wide[f"distance_normalized|{a}"]
                                             - wide[f"distance_normalized|{b}"])
    wide[f"delta_iou_{a}_minus_{b}"] = wide[f"iou|{a}"] - wide[f"iou|{b}"]
    wide.to_csv(out / "method_comparison_paired.csv", index=False)
    df.to_csv(out / "method_comparison_raw.csv", index=False)

    per_veh = wide.groupby("sample_id").mean(numeric_only=True).reset_index()
    per_veh.to_csv(out / "method_comparison_per_vehicle.csv", index=False)
    agg = df.groupby(["method", "m"]).agg(
        n_vehicles=("sample_id", "nunique"),
        mean_distance_normalized=("distance_normalized", "mean"),
        std_distance_normalized=("distance_normalized", lambda x: x.std(ddof=1)),
        mean_iou=("iou", "mean"), std_iou=("iou", lambda x: x.std(ddof=1)),
        n_flagged=("validity_status", lambda x: int((x != "valid").sum())),
        n_invalid=("validity_status", lambda x: int((x == "invalid").sum())),
    ).reset_index()
    agg.to_csv(out / "method_comparison_summary.csv", index=False)

    from scipy import stats
    densities = sorted(set(df["m"]))
    dd = per_veh[f"delta_distance_{a}_minus_{b}"].to_numpy()
    di = per_veh[f"delta_iou_{a}_minus_{b}"].to_numpy()
    nz = dd[dd != 0]
    res = {"methods": wanted, "n_vehicles": int(len(per_veh)),
           "n_densities": len(densities),
           "n_paired_cells": int(len(wide)),           # vehicle x density
           "n_method_settings": int(len(df)),           # vehicle x density x method
           "grid_formula": (f"{len(per_veh)} vehicles x {len(densities)} densities "
                            f"x {len(wanted)} methods = "
                            f"{len(per_veh) * len(densities) * len(wanted)}"),
           "q_R_conventions": conv,
           "q_R_identical_across_methods": bool(len(distinct) == 1),
           "delta_metric": f"{a} minus {b}",
           "mean_delta_distance": float(dd.mean()),
           "mean_delta_iou": float(di.mean()),
           "n_vehicle_{0}_better_on_distance".format(a): int((dd < 0).sum()),
           "n_vehicle_{0}_better_on_distance".format(b): int((dd > 0).sum()),
           "n_tie": int((dd == 0).sum()),
           "unit_of_analysis": "vehicle (repeated densities averaged per vehicle)",
           "caveat": "failure rows stay in the denominator; no assumption about which "
                     "method should win"}
    if nz.size >= 2:
        w = stats.wilcoxon(nz)
        res.update({"wilcoxon_stat": float(w.statistic), "wilcoxon_p": float(w.pvalue),
                    "significant_at_alpha": bool(w.pvalue < args.alpha), "alpha": args.alpha,
                    "mean_abs_delta_distance": float(np.abs(dd).mean())})
    (out / "method_comparison_stats.json").write_text(json.dumps(res, indent=2),
                                                      encoding="utf-8")

    figs = []
    for fn, name in ((P.fig_mean_distance_vs_m, "cmp01_distance_vs_m.png"),
                     (P.fig_mean_iou_vs_m, "cmp02_iou_vs_m.png"),
                     (P.fig_per_vehicle_distance, "cmp03_per_vehicle_distance.png"),
                     (P.fig_per_vehicle_iou, "cmp04_per_vehicle_iou.png"),
                     (P.fig_accuracy_vs_density, "cmp05_accuracy_vs_density.png")):
        try:
            figs.append(str(fn(df, fdir / name)))
        except Exception as exc:
            print(f"[compare] {name} skipped: {exc}", file=sys.stderr)

    L = ["# Official method comparison", ""]
    L.append(f"* methods: {', '.join('`%s`' % m for m in wanted)}")
    L.append(f"* grid: {res['n_vehicles']} vehicles x {densities} = "
             f"{res['n_paired_cells']} paired cells = **{res['n_method_settings']} "
             f"method-settings** ({res['grid_formula']})")
    L.append(f"* evaluation convention (q, R): {res['q_R_conventions']}")
    L.append(f"* reported as `{a}` minus `{b}`")
    L.append("")
    L.append("| metric | mean | vehicles favouring " + a + " | favouring " + b +
             " | ties | Wilcoxon p |")
    L.append("|---|---|---|---|---|---|")
    L.append(f"| E_sym/D | {res['mean_delta_distance']:.6g} | "
             f"{res.get('n_vehicle_%s_better_on_distance' % a, '?')} | "
             f"{res.get('n_vehicle_%s_better_on_distance' % b, '?')} | {res['n_tie']} | "
             f"{res.get('wilcoxon_p', float('nan')):.4g} |")
    L.append(f"| IoU | {res['mean_delta_iou']:.6g} | — | — | — | — |")
    L.append("")
    L.append(f"* {res['unit_of_analysis']}; {res['caveat']}")
    L.append("")
    L.append("## Per density")
    L.append("")
    L.append("| m | " + " | ".join(f"{mm} E/D | {mm} IoU" for mm in wanted) + " |")
    L.append("|---|" + "---|" * (2 * len(wanted)))
    for m in sorted(set(df["m"])):
        cells = []
        for mm in wanted:
            r = agg[(agg["method"] == mm) & (agg["m"] == m)]
            cells.append(f"{r['mean_distance_normalized'].iloc[0]:.6f} | "
                         f"{r['mean_iou'].iloc[0]:.6f}")
        L.append(f"| {m} | " + " | ".join(cells) + " |")
    p = Path(args.report) if args.report \
        else reports_dir() / "official_method_comparison.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"[compare] {res['n_paired_cells']} paired cells "
          f"({res['n_vehicles']} vehicles x {res['n_densities']} densities) = "
          f"{res['n_method_settings']} method-settings across {wanted}")
    print(f"[compare] mean d(E_sym/D) [{a} - {b}] = {res['mean_delta_distance']:.6g}; "
          f"vehicles favouring {a}: "
          f"{res.get('n_vehicle_%s_better_on_distance' % a, '?')}, {b}: "
          f"{res.get('n_vehicle_%s_better_on_distance' % b, '?')}, ties {res['n_tie']}; "
          f"Wilcoxon p = {res.get('wilcoxon_p', float('nan')):.4g}")
    print(f"[compare] wrote {out}/ and {p}")
    return 0


if __name__ == "__main__":
    from final_workflow import compare_main
    raise SystemExit(compare_main())
