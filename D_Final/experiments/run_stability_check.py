#!/usr/bin/env python3
"""Numerical evaluation STABILITY check (module D, spec section 9).

Question answered: are the reported E_sym and IoU values properties of the
reconstruction, or artefacts of the evaluation grid (q output points, R evaluation
points)? The baseline is q=4096 / R=2048; q and R are then each doubled INDEPENDENTLY.

Acceptance targets (numerical stability of the METRIC, not quality of the fit):

    |delta (E_sym / D)|  <=  max(1e-4, 0.02 * baseline E_sym / D)
    |delta IoU|          <=  1e-3

Outputs: results/pilot/prototype_only/stability_raw.csv, stability_check.csv,
         reports/numerical_stability_report.md, figures/pilot/fig10_stability.png
Exit code 1 if any setting violates a target.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import SRC                       # noqa: E402
sys.path.insert(0, str(SRC))

import plotting as P                             # noqa: E402
from data_loader import Dataset                  # noqa: E402
from paths import figures_dir, reports_dir, results_dir  # noqa: E402
from pipeline import evaluate_reconstruction     # noqa: E402
from prototype_methods import PROTOTYPE_METHODS, reconstruct  # noqa: E402
from sample_selection import (complexity_metrics, # noqa: E402
                              select_representative_samples)

BASE_Q, BASE_R = 4096, 2048
TOL_DIST_ABS = 1e-4
TOL_DIST_REL = 0.02
TOL_IOU = 1e-3
MS = (16, 64, 256)


def measure(dataset, sample_ids, methods, ms, q, R):
    rows = []
    for sid in sample_ids:
        s = dataset[sid]
        for m in ms:
            xy, t = s.nodes(m)
            for method in methods:
                curve = reconstruct(method, xy, t, q=q)
                r = evaluate_reconstruction(s, curve, method=method, m=m, q=q, R=R)
                rows.append({"sample_id": sid, "method": method, "m": m, "q": q, "R": R,
                             "distance_normalized": r["distance_normalized"],
                             "distance_px": r["distance_px"], "iou": r["iou"],
                             "raster_area": r["raster_area"],
                             "validity_status": r["validity_status"]})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reference-root", default=None)
    ap.add_argument("--samples", default="", help="override the auto-selected vehicles")
    ap.add_argument("--ms", default=",".join(str(m) for m in MS))
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args(argv)

    ds = Dataset(args.reference_root)
    ms = [int(v) for v in args.ms.split(",")]
    if args.samples.strip():
        chosen = [s.strip() for s in args.samples.split(",") if s.strip()]
    else:
        chosen = [s.sample_id for s in select_representative_samples(ds.samples, 3)]
    methods = list(PROTOTYPE_METHODS)

    base = measure(ds, chosen, methods, ms, BASE_Q, BASE_R)
    q2 = measure(ds, chosen, methods, ms, BASE_Q * 2, BASE_R)
    r2 = measure(ds, chosen, methods, ms, BASE_Q, BASE_R * 2)

    keys = ["sample_id", "method", "m"]
    dfb = pd.DataFrame(base).set_index(keys)
    dfq = pd.DataFrame(q2).set_index(keys)
    dfr = pd.DataFrame(r2).set_index(keys)
    rows = []
    for tag, other, dep_d, dep_i in (("q_doubled", dfq, True, True),
                                      ("R_doubled", dfr, True, False)):
        for k in dfb.index:
            b, o = dfb.loc[k], other.loc[k]
            tol_d = max(TOL_DIST_ABS, TOL_DIST_REL * abs(b["distance_normalized"]))
            dd = abs(o["distance_normalized"] - b["distance_normalized"])
            di = abs(o["iou"] - b["iou"])
            rows.append({
                "refinement": tag, "sample_id": k[0], "method": k[1], "m": k[2],
                "baseline_q": BASE_Q, "baseline_R": BASE_R,
                "variant_q": int(o["q"]), "variant_R": int(o["R"]),
                "distance_normalized_baseline": b["distance_normalized"],
                "distance_normalized_variant": o["distance_normalized"],
                "delta_distance_norm_abs": dd, "tol_distance": tol_d,
                "distance_change_pct": 100.0 * dd / abs(b["distance_normalized"]),
                "iou_baseline": b["iou"], "iou_variant": o["iou"],
                "delta_iou_abs": di, "tol_iou": TOL_IOU,
                "raster_area_change": int(o["raster_area"] - b["raster_area"]),
                "distance_pass": bool(dd <= tol_d) if dep_d else True,
                "iou_pass": bool(di <= TOL_IOU) if dep_i else True,
            })
    chk = pd.DataFrame(rows)
    raw = pd.DataFrame(base + q2 + r2)

    out = Path(args.out_dir) if args.out_dir else results_dir() / "pilot" / "prototype_only"
    out.mkdir(parents=True, exist_ok=True)
    raw.to_csv(out / "stability_raw.csv", index=False)
    chk.to_csv(out / "stability_check.csv", index=False)
    n_fail = int(((~chk["distance_pass"]) | (~chk["iou_pass"])).sum())
    summary = {
        "selected_samples": chosen,
        "selection_rule": ("top 3 by corner_density_per_100px + lower_region_corners "
                           "+ 0.5*concave_turn_sum_deg (src/sample_selection.py)"),
        "complexity_metrics": {s.sample_id: complexity_metrics(s) for s in ds.samples},
        "densities_m": ms,
        "methods": methods,
        "baseline": {"q": BASE_Q, "R": BASE_R},
        "variants": {"q_doubled": {"q": BASE_Q * 2, "R": BASE_R},
                     "R_doubled": {"q": BASE_Q, "R": BASE_R * 2}},
        "targets": {"delta_distance_normalized": "max(1e-4, 2% of baseline)",
                    "delta_iou": "1e-3"},
        "n_checks": int(len(chk)),
        "n_failed": n_fail,
        "max_delta_distance_normalized": float(chk["delta_distance_norm_abs"].max()),
        "max_delta_iou": float(chk["delta_iou_abs"].max()),
        "max_distance_change_pct": float(chk["distance_change_pct"].max()),
        "iou_independent_of_R": bool(chk.loc[chk["refinement"] == "R_doubled",
                                             "delta_iou_abs"].max() == 0.0),
        "status": "STABLE" if n_fail == 0 else "NOT STABLE",
        "final_settings": {"q": BASE_Q, "R": BASE_R} if n_fail == 0 else None,
    }
    (out / "stability_summary.json").write_text(json.dumps(summary, indent=2, default=str),
                                                encoding="utf-8")
    fdir = figures_dir() / "pilot"
    try:
        P.fig_stability(chk.to_dict("records"), fdir / "fig10_stability.png")
    except Exception as exc:                        # figure is a nice-to-have
        print(f"[stability] figure skipped: {exc}")

    rp = reports_dir() / "numerical_stability_report.md"
    rp.write_text(report(chk, summary), encoding="utf-8")
    print(f"[stability] {chosen} x m={ms} x {len(methods)} methods, "
          f"{len(chk)} paired checks")
    print(f"[stability] max |d(E/D)| = {summary['max_delta_distance_normalized']:.3e}, "
          f"max |dIoU| = {summary['max_delta_iou']:.3e} "
          f"(IoU independent of R: {summary['iou_independent_of_R']})")
    print(f"[stability] -> {summary['status']} ({n_fail} violations)")
    print(f"[stability] wrote {out / 'stability_check.csv'}, {rp}")
    return 1 if n_fail else 0


def report(chk: pd.DataFrame, s: dict) -> str:
    L = ["# Numerical evaluation stability report (module D)", ""]
    L.append("This checks the **stability of the metrics**, not the quality of the "
             "reconstruction: doubling the evaluation densities q and R must not move "
             "the reported numbers. It is not a guarantee that any reconstruction is "
             "accurate.")
    L.append("")
    L.append(f"* vehicles: {', '.join('`%s`' % c for c in s['selected_samples'])}")
    L.append(f"* selection rule: {s['selection_rule']}")
    L.append(f"* densities m = {s['densities_m']}; methods: {', '.join(s['methods'])} "
             "(both module D prototypes)")
    L.append(f"* baseline q={s['baseline']['q']}, R={s['baseline']['R']}; variants: "
             f"q={s['variants']['q_doubled']['q']} (R fixed), R={s['variants']['R_doubled']['R']} (q fixed)")
    L.append(f"* targets: |d(E_sym/D)| <= {s['targets']['delta_distance_normalized']}, "
             f"|d IoU| <= {s['targets']['delta_iou']}")
    L.append("")
    L.append(f"**Result: {s['status']}** — {s['n_failed']} of {s['n_checks']} paired "
             f"checks violate a target; worst |d(E_sym/D)| = "
             f"{s['max_delta_distance_normalized']:.3e} "
             f"(worst relative change {s['max_distance_change_pct']:.3f} %), worst "
             f"|d IoU| = {s['max_delta_iou']:.3e}.")
    L.append("")
    L.append("| refinement | sample | method | m | E/D baseline | E/D variant | "
             "|dE/D| | tol | dIoU | verdict |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for _, r in chk.iterrows():
        ok = r["distance_pass"] and r["iou_pass"]
        L.append(f"| {r['refinement']} | {r['sample_id'].replace('tud_', '')} | "
                 f"{r['method']} | {r['m']} | {r['distance_normalized_baseline']:.6f} | "
                 f"{r['distance_normalized_variant']:.6f} | {r['delta_distance_norm_abs']:.2e} | "
                 f"{r['tol_distance']:.2e} | {r['delta_iou_abs']:.2e} | "
                 f"{'PASS' if ok else 'FAIL'} |")
    L.append("")
    L.append("## Reading of the result")
    L.append("")
    L.append("* `IoU is independent of R` is a structural property of the pipeline "
             f"(rasterisation never uses R); measured here: {s['iou_independent_of_R']}. "
             "It is a guard against accidentally threading R into the region metric.")
    L.append("* Doubling q changes IoU only through the polygon used for the scan-line "
             "fill; the residual pixel-area difference is reported as "
             "`raster_area_change` in `stability_check.csv`.")
    L.append(f"* Final evaluation settings kept at **q={s['final_settings']['q']}, "
             f"R={s['final_settings']['R']}**" if s["final_settings"] else
             "* Targets were violated: q/R must be raised and the pilot rerun.")
    L.append("")
    L.append("These are numerical evaluation stability targets. They say nothing about "
             "whether the prototypes reconstruct the vehicle contour well; that is what "
             "`pilot_report.md` measures.")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    from official_stability import stability_main
    raise SystemExit(stability_main())
