#!/usr/bin/env python3
"""Module D pilot: full vehicle-contour reconstruction evaluation.

10 vehicles x m={16,32,64,128,256} x 2 reconstruction methods = 100 settings, scored with
one shared code path (``src.pipeline.evaluate_reconstruction``):

    nodes -> reconstruct (q=4096) -> symmetric contour distance (R=2048)
          -> rasterise -> IoU -> reliability validation -> CSV + figures

The two reconstruction methods are ISOLATED PROTOTYPES owned by module D. Nothing here is
member B's or member E's official solver, and all outputs are written under
``results/pilot/prototype_only/`` to keep that fact unmissable.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import SRC                  # noqa: E402
sys.path.insert(0, str(SRC))

import environment as ENV                    # noqa: E402
import plotting as P                        # noqa: E402
from data_loader import Dataset, strip_duplicate_endpoint   # noqa: E402
from integration import PredictionRecord                    # noqa: E402
from metrics import point_to_polyline_distance              # noqa: E402
from paths import figures_dir, reports_dir, results_dir     # noqa: E402
from pipeline import DEFAULT_Q, DEFAULT_R, evaluate_reconstruction  # noqa: E402
from prototype_methods import (METHOD_LINEAR, METHOD_TEMP_SPLINE,   # noqa: E402
                               PROTOTYPE_METHODS, reconstruct)

RAW_COLUMNS = ["sample_id", "method", "m", "q", "R", "evaluated_in",
               "distance_px", "distance_normalized",
               "iou", "self_intersection", "out_of_bounds", "validity_status",
               "failure_reason", "reliability_warning", "warnings", "max_deviation_px",
               "mean_ref_to_pred_px", "mean_pred_to_ref_px", "raster_area",
               "reference_area", "n_curve_points", "coordinate_system",
               "distance_computable", "iou_computable", "metrics_status",
               "val_area_px2", "val_signed_area_px2", "val_bbox_expansion_px",
               "val_area_ratio_vs_reference", "val_closure_gap_px",
               "val_closing_edge_px", "val_closure_is_suspicious",
               "val_n_crossings", "val_n_tangencies", "val_n_duplicate_consecutive",
               "val_min_segment_px", "val_max_deviation_px", "eval_time_s"]


# --------------------------------------------------------------------------- #
def run(settings: dict) -> tuple[list[dict], dict]:
    ds = Dataset(settings["reference_root"])
    rows, curves = [], {}
    t0 = time.perf_counter()
    for sample in ds.samples:
        if settings["samples"] and sample.sample_id not in settings["samples"]:
            continue
        for m in settings["ms"]:
            nodes_xy, nodes_t = sample.nodes(m)
            for method in settings["methods"]:
                try:
                    curve = reconstruct(method, nodes_xy, nodes_t, q=settings["q"])
                except Exception as exc:
                    rows.append({"sample_id": sample.sample_id, "method": method, "m": m,
                                 "q": settings["q"], "R": settings["R"],
                                 "validity_status": "invalid", "metrics_status": "NA",
                                 "failure_reason": f"reconstruction_failed: {type(exc).__name__}: {exc}",
                                 "warnings": [], "reliability_warning": True,
                                 "distance_px": None, "distance_normalized": None,
                                 "iou": None, "self_intersection": None,
                                 "out_of_bounds": None})
                    continue
                row = evaluate_reconstruction(sample, curve, method=method, m=m,
                                              q=settings["q"], R=settings["R"],
                                              coordinate_system="pixel")
                curves[(sample.sample_id, method, m)] = curve
                rows.append(row)
                if settings["save_predictions"]:
                    pred_dir = Path(settings["out_dir"]) / "predictions"
                    PredictionRecord(sample.sample_id, method, m, curve, settings["q"],
                                    "pixel", "ok",
                                    notes="module D prototype, not member B/E output"
                                    ).save(pred_dir)
    if settings["limit_rows"]:
        rows = rows[: settings["limit_rows"]]
    return rows, {"curves": curves, "dataset": ds,
                  "wall_time_s": time.perf_counter() - t0}


def clean_row(r: dict) -> dict:
    out = {k: r.get(k, r.get(f"val_{k}")) for k in RAW_COLUMNS}
    out["warnings"] = ";".join(r.get("warnings") or [])
    return out


# --------------------------------------------------------------------------- #
def summarise(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    g = df.groupby(["method", "m"], dropna=False)
    summ = g.apply(lambda x: pd.Series({
        "n_settings": len(x),
        "n_vehicles": x["sample_id"].nunique(),
        "mean_distance_px": x["distance_px"].mean(),
        "std_distance_px": x["distance_px"].std(ddof=1),
        "mean_distance_normalized": x["distance_normalized"].mean(),
        "std_distance_normalized": x["distance_normalized"].std(ddof=1),
        "median_distance_normalized": x["distance_normalized"].median(),
        "mean_iou": x["iou"].mean(),
        "std_iou": x["iou"].std(ddof=1),
        "min_iou": x["iou"].min(),
        "n_valid": int((x["validity_status"] == "valid").sum()),
        "n_valid_with_warnings": int((x["validity_status"] == "valid_with_warnings").sum()),
        "n_invalid": int((x["validity_status"] == "invalid").sum()),
        "n_metrics_na": int((x["metrics_status"] == "NA").sum()),
        "n_self_intersection": int((x["self_intersection"] == True).sum()),  # noqa: E712
        "n_out_of_bounds": int((x["out_of_bounds"] == True).sum()),          # noqa: E712
        "n_failures": int((x["validity_status"] == "invalid").sum()
                          + (x["metrics_status"] == "NA").sum()),
        "failure_rate": (int((x["validity_status"] == "invalid").sum()
                             + (x["metrics_status"] == "NA").sum()) / max(1, len(x))),
    }), include_groups=False).reset_index()
    per_vehicle = df.groupby(["sample_id", "m"], dropna=False).apply(
        lambda x: pd.Series({
            "spline_distance_normalized": x.loc[x["method"] == METHOD_TEMP_SPLINE,
                                                "distance_normalized"].mean(),
            "linear_distance_normalized": x.loc[x["method"] == METHOD_LINEAR,
                                                "distance_normalized"].mean(),
            "spline_iou": x.loc[x["method"] == METHOD_TEMP_SPLINE, "iou"].mean(),
            "linear_iou": x.loc[x["method"] == METHOD_LINEAR, "iou"].mean(),
            "n_settings": len(x)}), include_groups=False).reset_index()
    per_vehicle["distance_advantage_linear_minus_spline"] = (
        per_vehicle["linear_distance_normalized"] - per_vehicle["spline_distance_normalized"])
    return summ, per_vehicle


def paired_stats(df: pd.DataFrame) -> dict:
    """Paired analysis. The statistical unit is the VEHICLE (n=10), never a setting."""
    from scipy import stats
    out = {"unit_of_analysis": "vehicle (n = number of distinct sample_ids)",
           "note": ("m = 16..256 are repeated measurements on the same 10 vehicles, so "
                    "they are NOT independent samples; the headline test averages over m "
                    "per vehicle and the per-m tests are descriptive."),
           "per_m": {}, "vehicles": {}}
    piv = df.pivot_table(index=["sample_id", "m"], columns="method",
                         values="distance_normalized")
    if METHOD_TEMP_SPLINE not in piv or METHOD_LINEAR not in piv:
        return out
    for m in sorted(df["m"].unique()):
        sub = df[df["m"] == m].pivot_table(index="sample_id", columns="method",
                                           values="distance_normalized").dropna()
        d = (sub[METHOD_LINEAR] - sub[METHOD_TEMP_SPLINE]).to_numpy()
        w = stats.wilcoxon(sub[METHOD_LINEAR], sub[METHOD_TEMP_SPLINE],
                           alternative="two-sided", zero_method="wilcox")
        t = stats.ttest_rel(sub[METHOD_LINEAR], sub[METHOD_TEMP_SPLINE])
        out["per_m"][int(m)] = {
            "n_vehicles": int(len(d)), "mean_advantage_linear_minus_spline": float(d.mean()),
            "median_advantage": float(np.median(d)), "sd": float(d.std(ddof=1)),
            "n_vehicle_spline_better": int((d > 0).sum()),
            "n_vehicle_linear_better": int((d < 0).sum()),
            "n_tie": int((d == 0).sum()),
            "relative_reduction_pct": float(np.mean(d / sub[METHOD_LINEAR]) * 100),
            "paired_t_stat": float(t.statistic), "paired_t_p": float(t.pvalue),
            "wilcoxon_stat": float(w.statistic), "wilcoxon_p": float(w.pvalue)}
    perveh = piv.groupby(level="vehicle" if False else piv.index.nlevels - 1)
    agg = piv.groupby(level=0).mean()          # mean over the 5 densities per vehicle
    d = (agg[METHOD_LINEAR] - agg[METHOD_TEMP_SPLINE]).to_numpy()
    w = stats.wilcoxon(agg[METHOD_LINEAR], agg[METHOD_TEMP_SPLINE], alternative="two-sided")
    t = stats.ttest_rel(agg[METHOD_LINEAR], agg[METHOD_TEMP_SPLINE])
    ci = stats.t.interval(0.95, len(d) - 1, loc=d.mean(), scale=stats.sem(d))
    out["vehicles"] = {
        "n_vehicles": int(len(d)), "mean_advantage_linear_minus_spline": float(d.mean()),
        "sd_advantage": float(d.std(ddof=1)),
        "ci95_low": float(ci[0]), "ci95_high": float(ci[1]),
        "n_vehicle_spline_better": int((d > 0).sum()),
        "n_vehicle_linear_better": int((d < 0).sum()),
        "paired_t_stat": float(t.statistic), "paired_t_p": float(t.pvalue),
        "wilcoxon_stat": float(w.statistic), "wilcoxon_p": float(w.pvalue),
        "sign_test_p_binominal": float(stats.binomtest(int((d > 0).sum()), len(d), 0.5).pvalue)}
    # IoU paired comparison
    pivI = df.pivot_table(index="sample_id", columns="method", values="iou").dropna()
    if not pivI.empty:
        di = (pivI[METHOD_TEMP_SPLINE] - pivI[METHOD_LINEAR]).to_numpy()
        out["iou_per_vehicle"] = {"mean_advantage_spline_minus_linear": float(di.mean()),
                                  "n_vehicle_spline_better": int((di > 0).sum()),
                                  "n_vehicle_linear_better": int((di < 0).sum())}
    # convergence order (log-log slope of mean error vs m)
    out["convergence"] = {}
    for method in (METHOD_TEMP_SPLINE, METHOD_LINEAR):
        sub = df[(df["method"] == method) & df["distance_normalized"].notna()]
        g = sub.groupby("m")["distance_normalized"].mean()
        ms = g.index.to_numpy(float)
        if len(ms) >= 2 and np.all(g.to_numpy() > 0):
            slope = np.polyfit(np.log2(ms), np.log2(g.to_numpy()), 1)[0]
            out["convergence"][method] = {"log2_log2_slope": float(slope),
                                          "implied_order_in_1_over_m": float(-slope),
                                          "theory": "O(h^2) piecewise linear, O(h^4) cubic spline"}
    return out


# --------------------------------------------------------------------------- #
def make_figures(df: pd.DataFrame, curves: dict, ds: Dataset, settings: dict,
                 fdir: Path) -> list[str]:
    made = []
    made.append(str(P.fig_mean_distance_vs_m(df, fdir / "fig01_mean_distance_vs_m.png")))
    made.append(str(P.fig_mean_iou_vs_m(df, fdir / "fig02_mean_iou_vs_m.png")))
    made.append(str(P.fig_per_vehicle_distance(df, fdir / "fig03_per_vehicle_distance.png")))
    made.append(str(P.fig_per_vehicle_iou(df, fdir / "fig04_per_vehicle_iou.png")))
    made.append(str(P.fig_spline_vs_linear(df, fdir / "fig05_spline_vs_linear.png")))
    made.append(str(P.fig_accuracy_vs_density(df, fdir / "fig09_accuracy_vs_density.png")))

    d = df[df["distance_normalized"].notna()]
    # typical = vehicle whose m=64 spline error is closest to the median
    med = d[(d["method"] == METHOD_TEMP_SPLINE) & (d["m"] == 64)]["distance_normalized"].median()
    typical = med if med is not None and np.isfinite(med) else 0.0
    pick = (d[(d["method"] == METHOD_TEMP_SPLINE) & (d["m"] == 64)]
            .assign(err=lambda x: (x["distance_normalized"] - typical).abs())
            .sort_values("err")["sample_id"].iloc[0])
    for method, tag in ((METHOD_TEMP_SPLINE, "spline"), (METHOD_LINEAR, "linear")):
        cbm, met = {}, {}
        for m in sorted(df["m"].unique()):
            key = (pick, method, m)
            if key not in curves:
                continue
            cbm[m] = (method.split("_")[0], curves[key])
            row = d[(d["sample_id"] == pick) & (d["method"] == method) & (d["m"] == m)].iloc[0]
            met[m] = f"E/D={row['distance_normalized']:.4f} IoU={row['iou']:.4f}"
        made.append(str(P.fig_overlays(
            ds[pick], cbm, fdir / f"fig06_typical_overlays_{tag}.png", metric_by_m=met,
            title=f"{pick} — {method} (typical vehicle, m = 16..256)")))

    worst = d.sort_values("distance_normalized", ascending=False).iloc[0]
    best = d.sort_values("distance_normalized").iloc[0]
    for tag, r in (("worst", worst), ("best", best)):
        key = (r["sample_id"], r["method"], int(r["m"]))
        if key not in curves:
            continue
        s = ds[r["sample_id"]]
        other = METHOD_LINEAR if r["method"] == METHOD_TEMP_SPLINE else METHOD_TEMP_SPLINE
        cbm = {int(r["m"]): (r["method"], curves[key])}
        k2 = (r["sample_id"], other, int(r["m"]))
        if k2 in curves:
            cbm[int(r["m"]) + 0.5] = (other, curves[k2])
        # two-panel: one per method
        for k, (lbl, c) in cbm.items():
            made.append(str(P.fig_overlays(
                s, {int(r["m"]): (lbl, c)},
                fdir / f"fig07_{tag}_{r['sample_id']}_{lbl.split('_')[0]}_m{int(r['m'])}.png",
                metric_by_m={int(r["m"]): f"E/D={_err(d, r, lbl):.4f}"},
                title=f"{tag.upper()} setting — {r['sample_id']}, {lbl}, m={int(r['m'])}")))
        # error-magnitude visual of the winner row
        made.append(str(P.fig_method_side_by_side(
            s, {int(r["m"]): curves[key]}, fdir / f"fig07b_{tag}_{r['sample_id']}.png",
            labels={int(r["m"]): r["method"]},
            annotation=(f"{tag} setting: {r['sample_id']} · {r['method']} · m={int(r['m'])} · "
                        f"E/D={r['distance_normalized']:.4f} · IoU={r['iou']:.4f}"))))

    flagged = df[df["validity_status"] != "valid"]
    made.append(str(P.fig_failure_cases(df.to_dict("records"),
                                        fdir / "fig08_failure_cases.png",
                                        title=("Reliability outcomes over the 100 settings "
                                               f"(flagged: {len(flagged)})"))))
    made.append(str(P.fig_flagged_cases(
        ds, flagged.to_dict("records"), curves,
        fdir / "fig12_flagged_cases.png",
        title=("Reliability-flagged settings — metrics retained and flagged, nothing "
               "discarded\n(blue stars = curve points outside the image; dashed lines = "
               "image bounds)"))))
    # error-map figure for the vehicle with most corners
    if not curves:
        return made
    return made


def _err(d, r, method):
    try:
        return float(d[(d["sample_id"] == r["sample_id"]) & (d["method"] == method)
                       & (d["m"] == int(r["m"]))]["distance_normalized"].iloc[0])
    except Exception:
        return float("nan")


# --------------------------------------------------------------------------- #
def write_markdown(df, summ, stats_json, settings, out_dir: Path, fdir: Path,
                   meta: dict) -> Path:
    lines = ["# Module D pilot evaluation (PROTOTYPE reconstruction methods)", ""]
    env = meta.get("environment", {})
    pkgs = ", ".join(f"{k} {v}" for k, v in env.get("packages", {}).items())
    lines.append(f"* generated: `{meta['timestamp']}` · python `{env.get('python', '?')}` on "
                 f"`{env.get('platform', '?')}`")
    lines.append(f"* packages actually imported during this run: {pkgs}")
    lines.append("* environment is recorded verbatim in `run_metadata.json`; reconcile with "
                 "`python experiments/report_environment.py --check`")
    lines.append(f"* settings grid: {settings['n_samples']} vehicles x "
                 f"m={settings['ms']} x {len(settings['methods'])} methods = "
                 f"**{len(df)} settings**; q={settings['q']}, R={settings['R']}")
    lines.append(f"* reference root: `{settings['reference_root']}`")
    lines.append("* **All reconstruction methods here are module D prototypes. Member B's "
                 "official periodic cubic spline solver and member E's official periodic "
                 "piecewise linear baseline (`E_Periodic_Linear`, name to be confirmed with E) "
                 "have "
                 "NOT been integrated yet.** Results live under `results/pilot/"
                 "prototype_only/`.")
    lines.append("")
    lines.append("## Results by method and sampling density")
    lines.append("")
    cols = ["method", "m", "n_vehicles", "mean_distance_normalized",
            "std_distance_normalized", "mean_distance_px", "mean_iou", "std_iou",
            "n_valid", "n_valid_with_warnings", "n_invalid", "n_metrics_na", "failure_rate"]
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("|" + "---|" * len(cols))
    for _, r in summ[cols].iterrows():
        lines.append("| " + " | ".join(
            f"{r[c]:.6g}" if isinstance(r[c], (int, float, np.floating, np.integer))
            else str(r[c]) for c in cols) + " |")
    lines.append("")
    lines.append("## Paired per-vehicle comparison (spline prototype vs linear prototype)")
    lines.append("")
    v = stats_json.get("vehicles") or {}
    if not v:
        lines.append("_not available: both prototype methods must be present in the run_")
        return _finish_markdown(lines, fdir, path=out_dir / "pilot_report.md",
                                out_dir=out_dir)
    lines.append(f"* unit of analysis: **vehicle**, n = {v['n_vehicles']}. The five "
                 "densities are repeated measures on the same vehicles and are averaged "
                 "per vehicle for this headline test.")
    lines.append(f"* mean (linear − spline) of E_sym/D = {v['mean_advantage_linear_minus_spline']:.6g} "
                 f"(SD {v['sd_advantage']:.6g}, 95% CI [{v['ci95_low']:.6g}, {v['ci95_high']:.6g}])")
    lines.append(f"* vehicles where the spline is better: {v['n_vehicle_spline_better']} / "
                 f"{v['n_vehicles']} (linear better: {v['n_vehicle_linear_better']})")
    lines.append(f"* paired t-test: t = {v['paired_t_stat']:.3f}, p = {v['paired_t_p']:.3g}; "
                 f"Wilcoxon signed-rank: W = {v['wilcoxon_stat']:.1f}, p = {v['wilcoxon_p']:.3g}; "
                 f"sign test p = {v['sign_test_p_binominal']:.3g}")
    lines.append("")
    lines.append("| m | mean(lin − spline) E_sym/D | spline better | linear better | t p-value | Wilcoxon p |")
    lines.append("|---|---|---|---|---|---|")
    for m, r in stats_json["per_m"].items():
        lines.append(f"| {m} | {r['mean_advantage_linear_minus_spline']:.6g} | "
                     f"{r['n_vehicle_spline_better']}/{r['n_vehicles']} | "
                     f"{r['n_vehicle_linear_better']}/{r['n_vehicles']} | "
                     f"{r['paired_t_p']:.3g} | {r['wilcoxon_p']:.3g} |")
    lines.append("")
    lines.append("## Observed convergence order")
    lines.append("")
    for k, r in stats_json["convergence"].items():
        lines.append(f"* `{k}`: log-log slope = {r['log2_log2_slope']:.2f} "
                     f"(apparent order {r['implied_order_in_1_over_m']:.2f} in 1/m; "
                     f"smooth-data theory: {r['theory']})")
    lines.append("")
    lines.append("## Reliability")
    lines.append("")
    nflag = int((df["validity_status"] != "valid").sum())
    lines.append(f"* settings with a validity status other than `valid`: {nflag} / {len(df)}")
    lines.append(f"* self-intersecting reconstructions: "
                 f"{int((df['self_intersection'] == True).sum())}")   # noqa: E712
    lines.append(f"* out-of-image reconstructions: "
                 f"{int((df['out_of_bounds'] == True).sum())}")        # noqa: E712
    lines.append(f"* settings whose metrics are NA: {int((df['metrics_status'] == 'NA').sum())}")
    lines.append("")
    lines.append("## Figures")
    lines.append("")
    for rel in _figure_links(fdir, out_dir):
        lines.append(f"![{Path(rel).stem}]({rel})")
    lines.append("")
    path = out_dir / "pilot_report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _figure_links(fdir, out_dir):
    import os
    return [os.path.relpath(f, out_dir) for f in sorted(Path(fdir).glob("*.png"))]


def _finish_markdown(lines, fdir, path, out_dir=None):
    lines.append("")
    lines.append("## Figures")
    lines.append("")
    for rel in _figure_links(fdir, path.parent if out_dir is None else out_dir):
        lines.append(f"![{Path(rel).stem}]({rel})")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reference-root", default=None)
    ap.add_argument("--ms", default="16,32,64,128,256")
    ap.add_argument("--methods", default=",".join(PROTOTYPE_METHODS))
    ap.add_argument("--samples", default="", help="comma-separated sample_id filter")
    ap.add_argument("--q", type=int, default=DEFAULT_Q)
    ap.add_argument("--R", type=int, default=DEFAULT_R)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--figures-dir", default=None)
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--save-predictions", action="store_true",
                    help="write each reconstruction as .npy + .json (the B/E exchange format)")
    ap.add_argument("--limit-rows", type=int, default=0)
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir) if args.out_dir else results_dir() / "pilot" / "prototype_only"
    fdir = Path(args.figures_dir) if args.figures_dir else figures_dir() / "pilot"
    out_dir.mkdir(parents=True, exist_ok=True)
    fdir.mkdir(parents=True, exist_ok=True)

    settings = dict(reference_root=args.reference_root,
                    ms=[int(v) for v in args.ms.split(",") if v.strip()],
                    methods=[m.strip() for m in args.methods.split(",") if m.strip()],
                    samples=[s.strip() for s in args.samples.split(",") if s.strip()],
                    q=args.q, R=args.R, out_dir=out_dir, save_predictions=args.save_predictions,
                    limit_rows=args.limit_rows)
    ds_probe = Dataset(args.reference_root)
    settings["n_samples"] = len([s for s in ds_probe.samples
                                 if not settings["samples"] or s.sample_id in settings["samples"]])
    settings["reference_root"] = str(ds_probe.root)

    print(f"[pilot] {settings['n_samples']} vehicles x m={settings['ms']} x "
          f"{len(settings['methods'])} methods = "
          f"{settings['n_samples'] * len(settings['ms']) * len(settings['methods'])} settings "
          f"(q={args.q}, R={args.R})")
    rows, extra = run(settings)
    df = pd.DataFrame([clean_row(r) for r in rows])
    df["distance_px"] = pd.to_numeric(df["distance_px"], errors="coerce")
    df["distance_normalized"] = pd.to_numeric(df["distance_normalized"], errors="coerce")
    df["iou"] = pd.to_numeric(df["iou"], errors="coerce")

    raw = out_dir / "vehicle_raw.csv"
    df[RAW_COLUMNS].to_csv(raw, index=False)
    summ, per_vehicle = summarise(df)
    summ.to_csv(out_dir / "vehicle_summary.csv", index=False)
    overall = df.groupby("method", dropna=False).apply(
        lambda x: pd.Series({"n_settings": len(x), "n_vehicles": x["sample_id"].nunique(),
                             "mean_distance_normalized": x["distance_normalized"].mean(),
                             "std_distance_normalized": x["distance_normalized"].std(ddof=1),
                             "mean_distance_px": x["distance_px"].mean(),
                             "mean_iou": x["iou"].mean(), "std_iou": x["iou"].std(ddof=1),
                             "n_valid": int((x["validity_status"] == "valid").sum()),
                             "n_failures": int((x["validity_status"] == "invalid").sum()
                                               + (x["metrics_status"] == "NA").sum()),
                             "failure_rate": float((x["validity_status"] == "invalid").sum()
                                                   + (x["metrics_status"] == "NA").sum()) / max(1, len(x))}),
        include_groups=False).reset_index()
    overall.to_csv(out_dir / "vehicle_summary_overall.csv", index=False)
    per_vehicle.to_csv(out_dir / "vehicle_per_sample.csv", index=False)
    df[df["validity_status"] != "valid"].to_csv(out_dir / "vehicle_flagged.csv", index=False)

    stats_json = paired_stats(df)
    env = ENV.collect()
    meta = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "environment": env,
            "environment_note": ("versions were captured from the interpreter that produced "
                                 "these files; compare with environment.lock.json using "
                                 "`python experiments/report_environment.py --check`"),
            "wall_time_s": extra["wall_time_s"],
            "n_settings": len(df), "deterministic": True,
            "randomness": "no stochastic component; identical inputs give identical outputs",
            "settings": {k: v for k, v in settings.items() if k != "out_dir"},
            "dataset_summary": ds_probe.summary()}
    (out_dir / "statistics.json").write_text(json.dumps(stats_json, indent=2), encoding="utf-8")
    (out_dir / "run_metadata.json").write_text(json.dumps(meta, indent=2, default=str),
                                               encoding="utf-8")
    report = write_markdown(df[RAW_COLUMNS], summ, stats_json, settings, out_dir, fdir, meta)

    figs = []
    if not args.no_figures:
        figs = make_figures(df[RAW_COLUMNS], extra["curves"], ds_probe, settings, fdir)

    print(f"[pilot] wrote {raw} ({len(df)} rows)")
    print(f"[pilot] wrote {out_dir / 'vehicle_summary.csv'}, vehicle_summary_overall.csv, "
          f"vehicle_per_sample.csv, vehicle_flagged.csv")
    print(f"[pilot] wrote {report}")
    if figs:
        print(f"[pilot] wrote {len(figs)} figures -> {fdir}")
    print(f"[pilot] wall time {extra['wall_time_s']:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
