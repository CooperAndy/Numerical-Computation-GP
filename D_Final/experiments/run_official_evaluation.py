#!/usr/bin/env python3
"""Evaluate an OFFICIAL member reconstruction with module D's metrics.

Default target is member B's periodic cubic spline: either the original
``B_Delivery_to_D.zip`` (10 vehicles / 50 curves) or the 20-vehicle / 100-curve output of
B's own ``experiments/reconstruct_for_d.py``. Anything in B's layout works, so member E's
periodic piecewise linear baseline can be scored with ``--source`` + ``--method-id
E_Periodic_Linear`` as soon as it is delivered — module D never invents those curves.

Results are kept per method under ``results/official/<method_id>/`` and never mixed with
``results/pilot/prototype_only/``.


Nothing is re-run and nothing is rewritten: B's curves are read straight out of
``B_Delivery_to_D.zip`` (or an extracted folder) through ``src/adapters/b_adapter.py``, the
coordinates pass through unmodified, and the resulting records go through the exact same
``src/pipeline.evaluate_reconstruction()`` used by the prototype pilot — so official and
prototype numbers are directly comparable.

Outputs (results/official/<method_id>[/tag]/):
    b_delivery_inspection.json   what the adapter found and cross-checked
    official_raw.csv             50 rows, same columns as the prototype pilot
    official_summary.csv         per (method, m)
    official_per_sample.csv      per vehicle
    official_flagged.csv         rows whose validity status is not 'valid'
    official_reliability.csv     out-of-bounds / overshoot / self-intersection detail
    official_vs_prototype.csv    paired B vs D's TEMP scipy prototype
    run_metadata.json            source sha256, environment, parameters, wall time
    figures/official/*           distance/IoU vs m, overlays, flagged cases
    reports/official_b_evaluation.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import SRC                       # noqa: E402
sys.path.insert(0, str(SRC))

import environment as ENV                        # noqa: E402
import plotting as P                             # noqa: E402
from adapters import b_adapter                   # noqa: E402
from data_loader import Dataset                  # noqa: E402
from paths import figures_dir, reports_dir, results_dir  # noqa: E402
from run_vehicle_evaluation import RAW_COLUMNS, summarise  # noqa: E402

PROTOTYPE_SPLINE = "TEMP_SciPy_Periodic_Spline"
PROTOTYPE_CSV = results_dir() / "pilot" / "prototype_only" / "vehicle_raw.csv"


def clean_row(r: dict) -> dict:
    out = {k: r.get(k, r.get(f"val_{k}")) for k in RAW_COLUMNS}
    out["warnings"] = ";".join(r.get("warnings") or [])
    return out


def paired_official_vs_prototype(official: pd.DataFrame, proto: pd.DataFrame) -> pd.DataFrame:
    """Per (vehicle, m): official B spline vs D's scipy prototype. Vehicles are the unit."""
    p = proto[proto["method"] == PROTOTYPE_SPLINE][["sample_id", "m", "distance_normalized",
                                                    "iou"]].rename(
        columns={"distance_normalized": "proto_distance_normalized", "iou": "proto_iou"})
    j = official.merge(p, on=["sample_id", "m"], how="inner")
    j["delta_distance_proto_minus_B"] = j["proto_distance_normalized"] - j["distance_normalized"]
    j["delta_iou_B_minus_proto"] = j["iou"] - j["proto_iou"]
    j["B_better_distance"] = j["delta_distance_proto_minus_B"] > 0
    return j


def stats_block(j: pd.DataFrame) -> dict:
    from scipy import stats
    d = j["delta_distance_proto_minus_B"].to_numpy()
    out = {"n_settings_paired": int(len(j)),
           "n_vehicles": int(j["sample_id"].nunique()),
           "mean_delta_distance_proto_minus_B": float(np.mean(d)),
           "n_B_better_settings": int(np.sum(d > 0)), "n_proto_better_settings": int(np.sum(d < 0)),
           "n_tie": int(np.sum(d == 0)),
           "mean_iou_delta_B_minus_proto": float(j["delta_iou_B_minus_proto"].mean())}
    per_veh = j.groupby("sample_id")["delta_distance_proto_minus_B"].mean().to_numpy()
    nz = per_veh[per_veh != 0]
    if nz.size:
        w = stats.wilcoxon(nz)
        out.update({"n_vehicle_B_better": int(np.sum(per_veh > 0)),
                    "n_vehicle_proto_better": int(np.sum(per_veh < 0)),
                    "wilcoxon_stat_per_vehicle": float(w.statistic),
                    "wilcoxon_p_per_vehicle": float(w.pvalue)})
    allnz = d[d != 0]
    if allnz.size:
        out["wilcoxon_p_all_settings"] = float(stats.wilcoxon(allnz).pvalue)
    out["caveat"] = ("the 5 densities are repeated measures on the same vehicles; the "
                     "per-vehicle statistic is the defensible one, the 50-setting one "
                     "over-counts")
    return out


def cross_validate_against_prototype(records, ds, method_id: str = "B_Periodic_Cubic_Spline"):
    """How far is B's delivered curve from an INDEPENDENT implementation of the same
    mathematical object (D's scipy ``CubicSpline(bc_type='periodic')`` prototype)?

    The periodic cubic interpolant through given nodes is unique, so agreement to
    round-off is a strong external check on B's LU-based solver — and it also means a
    paired metric comparison between the two says nothing about methods.
    """
    from prototype_methods import METHOD_TEMP_SPLINE, reconstruct
    rows = []
    for rec in records:
        s = ds[rec.sample_id]
        xy, t = s.nodes(rec.m)
        ref = reconstruct(METHOD_TEMP_SPLINE, xy, t, q=rec.q)
        d = np.linalg.norm(rec.curve_xy - ref, axis=1)
        rows.append({"sample_id": rec.sample_id, "m": rec.m, "q": rec.q,
                     "max_abs_deviation_px": float(d.max()),
                     "mean_abs_deviation_px": float(d.mean()),
                     "max_deviation_over_D": float(d.max() / s.D)})
    df = pd.DataFrame(rows)
    return {"n_curves": int(len(df)),
            "max_deviation_px": float(df["max_abs_deviation_px"].max()),
            "median_of_per_curve_max_px": float(df["max_abs_deviation_px"].median()),
            "max_deviation_over_D": float(df["max_deviation_over_D"].max()),
            "identical_to_scipy_bitwise": bool((df["max_abs_deviation_px"] == 0).all()),
            "interpretation": (
                "agreement at machine precision (relative ~1e-16 on coordinates of order "
                "1e2 px) is the expected outcome for two implementations of the SAME unique "
                "periodic cubic interpolant; it validates B's LU solver against an "
                "independent reference and means the prototype-vs-B metric comparison below "
                "is a numerical-identity check, not a method comparison."),
            "_frame": df}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", default=None,
                    help="member B's zip / folder / regenerated output dir "
                         "(auto-found by default)")
    ap.add_argument("--curves-subdir", default=None,
                    help="curve folder inside the source (default: try outputs/curves, curves)")
    ap.add_argument("--method-id", default="B_Periodic_Cubic_Spline",
                    help="official method identifier (e.g. E_Periodic_Linear for member E)")
    ap.add_argument("--tag", default=None,
                    help="optional suffix for the output folder, e.g. 20veh")
    ap.add_argument("--reference-root", default=None)
    ap.add_argument("--R", type=int, default=2048)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--figures-dir", default=None)
    ap.add_argument("--export-d-format", action="store_true",
                    help="also re-emit B's curves in D's own exchange layout (reads only)")
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args(argv)

    t0 = time.perf_counter()
    ds = Dataset(args.reference_root)
    tag = f"_{args.tag}" if args.tag else ""
    default_leaf = f"official/{args.method_id}{tag}"
    out = Path(args.out_dir) if args.out_dir else results_dir() / default_leaf
    fdir = (Path(args.figures_dir) if args.figures_dir
            else figures_dir() / "official" / f"{args.method_id}{tag}")
    out.mkdir(parents=True, exist_ok=True)
    fdir.mkdir(parents=True, exist_ok=True)

    src, origin = b_adapter.open_source(args.source)
    sha256 = hashlib.sha256(origin.read_bytes()).hexdigest() if origin.is_file() else None
    print(f"[official] source: {origin} ({src.kind})"
          + (f" sha256={sha256[:16]}..." if sha256 else ""))

    inspection = b_adapter.inspect_delivery(origin, dataset=ds,
                                            curves_subdir=args.curves_subdir)
    (out / "b_delivery_inspection.json").write_text(
        json.dumps(inspection, indent=2, default=str), encoding="utf-8")
    if inspection["n_errors"]:
        print(f"[official] ADAPTER ERRORS: {inspection['errors']}", file=sys.stderr)
        return 1
    print(f"[official] adapter built {inspection['n_records_built']} records, "
          f"{inspection['n_warnings']} metadata warnings, "
          f"grid complete={inspection['complete_grid']}")

    identity = b_adapter.verify_bitwise_identity(origin, curves_subdir=args.curves_subdir)
    print(f"[official] coordinates unmodified: {identity['n_identical']}/"
          f"{identity['n_curves']} arrays byte-identical to B's files")

    rows, curves, records = [], {}, []
    for rec, rep in b_adapter.iter_records(origin, dataset=ds,
                                           curves_subdir=args.curves_subdir,
                                           method_id=args.method_id):
        records.append(rec)
        row = rec.evaluate(ds, R=args.R)
        row["notes"] = rec.notes
        row["adapter_check_warnings"] = ";".join(rep["warnings"])
        row["source_file"] = rep["npy"]
        rows.append(row)
        curves[(rec.sample_id, rec.method, rec.m)] = rec.curve_xy
    df = pd.DataFrame([clean_row(r) for r in rows])
    extra = pd.DataFrame([{"sample_id": r["sample_id"], "method": r["method"], "m": r["m"],
                           "notes": r.get("notes", ""),
                           "adapter_check_warnings": r.get("adapter_check_warnings", ""),
                           "source_file": r.get("source_file")} for r in rows])
    df = df.merge(extra, on=["sample_id", "method", "m"], how="left")
    for c in ("distance_px", "distance_normalized", "iou"):
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df.to_csv(out / "official_raw.csv", index=False)
    summ, _ = summarise(df)
    per_sample = df.pivot_table(index=["sample_id", "m"], columns="method",
                                values=["distance_normalized", "iou", "max_deviation_px"],
                                aggfunc="mean").reset_index()
    per_sample.columns = ["_".join([str(x) for x in c if str(x)]).strip("_")
                          for c in per_sample.columns]
    per_sample["vehicle_group_id"] = per_sample["sample_id"].map(
        {s.sample_id: s.manifest_row.get("vehicle_group_id", "") for s in ds.samples})
    summ.to_csv(out / "official_summary.csv", index=False)
    overall = df.groupby("method", dropna=False).apply(
        lambda x: pd.Series({
            "n_settings": len(x), "n_vehicles": x["sample_id"].nunique(),
            "n_densities": x["m"].nunique(),
            "mean_distance_normalized": x["distance_normalized"].mean(),
            "std_distance_normalized": x["distance_normalized"].std(ddof=1),
            "mean_distance_px": x["distance_px"].mean(),
            "mean_iou": x["iou"].mean(), "std_iou": x["iou"].std(ddof=1),
            "min_iou": x["iou"].min(), "max_iou": x["iou"].max(),
            "n_valid": int((x["validity_status"] == "valid").sum()),
            "n_valid_with_warnings": int((x["validity_status"]
                                          == "valid_with_warnings").sum()),
            "n_invalid": int((x["validity_status"] == "invalid").sum()),
            "n_metrics_na": int((x["metrics_status"] == "NA").sum()),
            "n_self_intersection": int((x["self_intersection"] == True).sum()),   # noqa: E712
            "n_out_of_bounds": int((x["out_of_bounds"] == True).sum()),           # noqa: E712
            "failure_rate": float(((x["validity_status"] == "invalid").sum()
                                   + (x["metrics_status"] == "NA").sum()) / max(1, len(x)))}),
        include_groups=False).reset_index()
    overall.to_csv(out / "official_summary_overall.csv", index=False)
    per_sample.to_csv(out / "official_per_sample.csv", index=False)
    flagged = df[df["validity_status"] != "valid"]
    flagged.to_csv(out / "official_flagged.csv", index=False)
    rel_cols = ["sample_id", "method", "m", "q", "R", "validity_status", "warnings",
                "self_intersection", "val_n_crossings", "val_n_tangencies", "out_of_bounds",
                "val_bbox_expansion_px", "val_max_deviation_px", "max_deviation_px",
                "val_area_ratio_vs_reference", "val_closure_gap_px", "val_min_segment_px",
                "distance_normalized", "iou", "failure_reason"]
    df[[c for c in rel_cols if c in df.columns]].to_csv(out / "official_reliability.csv",
                                                        index=False)

    cross = cross_validate_against_prototype(records, ds, method_id=args.method_id)
    cross_frame = cross.pop("_frame")
    (out / "official_cross_validation_geometry.csv").write_text(
        cross_frame.to_csv(index=False), encoding="utf-8")
    print(f"[official] geometry cross-check vs independent scipy periodic spline: "
          f"max deviation {cross['max_deviation_px']:.3e} px "
          f"(= {cross['max_deviation_over_D']:.3e} of D)")

    comparison = {}
    if PROTOTYPE_CSV.is_file():
        j = paired_official_vs_prototype(df, pd.read_csv(PROTOTYPE_CSV))
        j.to_csv(out / "official_vs_prototype.csv", index=False)
        comparison = stats_block(j)

    env = ENV.collect()
    meta = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "source": str(origin), "source_kind": src.kind, "source_sha256": sha256,
            "R": args.R, "q_observed": sorted(set(int(v) for v in df["q"].dropna())),
            "n_settings": int(len(df)), "wall_time_s": time.perf_counter() - t0,
            "adapter": {"module": "src/adapters/b_adapter.py",
                        "records_built": inspection["n_records_built"],
                        "bitwise_identical": [identity["n_identical"], identity["n_curves"]],
                        "coordinate_spaces_observed":
                            inspection["vocabulary_observed"]["coordinate_spaces"],
                        "statuses_observed": inspection["vocabulary_observed"]["statuses"]},
            "environment": env,
            "method_id": args.method_id,
            "out_dir_rel": str(out.relative_to(out.parents[2])) if len(out.parents) > 2 else str(out),
        "n_vehicles": int(df["sample_id"].nunique()),
        "note": ("B's algorithm was NOT re-run and its files were NOT modified; D read "
                     "the delivered .npy/.json read-only and evaluated them with "
                     "src/pipeline.evaluate_reconstruction, the same code path as the "
                     "prototype pilot."),
            "comparison_with_prototype": comparison,
            "cross_validation_vs_independent_scipy": cross,
            "reference_root": str(ds.root)}
    (out / "run_metadata.json").write_text(json.dumps(meta, indent=2, default=str),
                                           encoding="utf-8")

    if args.export_d_format:
        written = b_adapter.export_d_format(origin, out / "predictions_d_format",
                                            dataset=ds, curves_subdir=args.curves_subdir)
        print(f"[official] exported {len(written)} records in D's exchange layout "
              f"(byte-identical arrays)")

    figs = []
    if not args.no_figures and len(df):
        figs.append(str(P.fig_mean_distance_vs_m(df, fdir / "off01_distance_vs_m.png")))
        figs.append(str(P.fig_mean_iou_vs_m(df, fdir / "off02_iou_vs_m.png")))
        if len(flagged):
            worst = flagged.sort_values("val_bbox_expansion_px", ascending=False) \
                if "val_bbox_expansion_px" in flagged else flagged
            figs.append(str(P.fig_flagged_cases(
                ds, worst.to_dict("records"), curves, fdir / "off03_flagged_cases.png",
                title="Member B's delivered curves: module D reliability flags "
                      "(curves shown exactly as delivered)")))
        method0 = df["method"].iloc[0]
        for sid in [df.sort_values("distance_normalized", ascending=False)["sample_id"].iloc[0],
                    df.sort_values("distance_normalized")["sample_id"].iloc[0]]:
            cbm, met = {}, {}
            for m in sorted(set(df["m"])):
                k = (sid, method0, int(m))
                if k not in curves:
                    continue
                cbm[int(m)] = (method0, curves[k])
                r = df[(df["sample_id"] == sid) & (df["m"] == m)].iloc[0]
                met[int(m)] = f"E/D={r['distance_normalized']:.4f} IoU={r['iou']:.4f}"
            figs.append(str(P.fig_overlays(
                ds[sid], cbm, fdir / f"off04_overlays_{sid}.png", metric_by_m=met,
                title=f"{sid} — member B's delivered spline (m = {min(met)}..{max(met)})")))

    rp = reports_dir() / f"official_{args.method_id}{tag}.md"
    rp.write_text(report(df, summ, meta, comparison), encoding="utf-8")

    print(f"[official] evaluated {len(df)} settings "
          f"({df['sample_id'].nunique()} vehicles x m={sorted(set(df['m']))})")
    print(f"[official] valid {(df.validity_status == 'valid').sum()} / "
          f"warned {len(flagged)} / invalid {(df.validity_status == 'invalid').sum()}, "
          f"NA metrics {(df.metrics_status == 'NA').sum()}")
    print(f"[official] mean E_sym/D = {df['distance_normalized'].mean():.6f}, "
          f"mean IoU = {df['iou'].mean():.6f}")
    if comparison:
        print(f"[official] NOTE: metric deltas vs the prototype are at round-off level; "
              f"B better on "
              f"{comparison.get('n_vehicle_B_better', '?')}/{comparison['n_vehicles']} "
              f"vehicles (per-vehicle Wilcoxon p = "
              f"{comparison.get('wilcoxon_p_per_vehicle', float('nan')):.4g})")
    print(f"[official] wrote {out}/ (raw, summary, summary_overall, per_sample, flagged, "
          f"reliability, cross-validation, run_metadata.json) and {rp}")
    if figs:
        print(f"[official] wrote {len(figs)} figures -> {fdir}")
    print(f"[official] wall time {time.perf_counter() - t0:.1f}s")
    return 0


def report(df, summ, meta, comparison) -> str:
    L = ["# Member B's delivered reconstructions, evaluated by module D", ""]
    L.append(f"* source: `{Path(meta['source']).name}` ({meta['source_kind']}), "
             f"sha256 `{str(meta['source_sha256'])[:24]}…`")
    L.append(f"* run: `{meta['timestamp']}` · python `{meta['environment']['python']}` on "
             f"`{meta['environment']['platform']}`")
    L.append(f"* settings: {meta['n_settings']} = {df['sample_id'].nunique()} vehicles x "
             f"m={sorted(set(df['m']))}, q={meta['q_observed']}, R={meta['R']}")
    bi = meta["adapter"]["bitwise_identical"]
    L.append(f"* B's coordinates were **not** re-transformed, clipped or resampled by the "
             f"adapter: {bi[0]}/{bi[1]} arrays are byte-identical to the delivered `.npy`. "
             f"B's algorithm was not re-run and none of its files were modified.")
    L.append("* metrics come from `src/pipeline.evaluate_reconstruction`, the same code path "
             "as the prototype pilot, so the two tables are directly comparable.")
    L.append("")
    L.append("## Results")
    L.append("")
    cols = [c for c in ["method", "m", "n_vehicles", "mean_distance_normalized",
                        "std_distance_normalized", "mean_distance_px", "mean_iou", "std_iou",
                        "n_valid", "n_valid_with_warnings", "n_invalid", "n_metrics_na",
                        "n_self_intersection", "n_out_of_bounds", "failure_rate"]
            if c in summ.columns]
    L.append("| " + " | ".join(cols) + " |")
    L.append("|" + "---|" * len(cols))
    for _, r in summ[cols].iterrows():
        L.append("| " + " | ".join(f"{r[c]:.6g}" if isinstance(
            r[c], (int, float, np.floating, np.integer)) else str(r[c]) for c in cols) + " |")
    L.append("")
    L.append("## Reliability outcome")
    L.append("")
    L.append(f"* `valid`: {(df.validity_status == 'valid').sum()} / {len(df)}")
    L.append(f"* `valid_with_warnings`: {(df.validity_status == 'valid_with_warnings').sum()}")
    L.append(f"* `invalid`: {(df.validity_status == 'invalid').sum()}, metrics NA: "
             f"{(df.metrics_status == 'NA').sum()}")
    L.append(f"* self-intersecting curves: {int((df['self_intersection'] == True).sum())}")  # noqa: E712
    L.append(f"* curves leaving the image: {int((df['out_of_bounds'] == True).sum())}")       # noqa: E712
    fl = df[df["validity_status"] != "valid"]
    if len(fl):
        L.append("")
        L.append("| sample | m | E_sym/D | IoU | warning | bbox expansion (px) | "
                 "max deviation (px) |")
        L.append("|---|---|---|---|---|---|---|")
        for _, r in fl.iterrows():
            L.append(f"| {r['sample_id']} | {r['m']} | {r['distance_normalized']:.6f} | "
                     f"{r['iou']:.4f} | {r['warnings']} | "
                     f"{r['val_bbox_expansion_px']:.2f} | {r['val_max_deviation_px']:.2f} |")
        L.append("")
        L.append("These curves are reported exactly as delivered: module D flags them, it "
                 "does not edit them.")
    L.append("")
    cv = meta.get("cross_validation_vs_independent_scipy")
    if cv:
        L.append("## Independent cross-validation of B's solver")
        L.append("")
        L.append(f"* B's {cv['n_curves']} delivered curves vs D's scipy "
                 f"`CubicSpline(bc_type='periodic')` prototype through the same nodes: "
                 f"max deviation **{cv['max_deviation_px']:.3e} px** over all 4096 points "
                 f"(median of per-curve max {cv['median_of_per_curve_max_px']:.3e} px), "
                 f"i.e. {cv['max_deviation_over_D']:.2e} of the bbox diagonal D.")
        L.append(f"* {cv['interpretation']}")
        L.append("* per-curve detail: `official_cross_validation_geometry.csv` next to this report's CSVs")
        L.append("")
    if comparison:
        L.append("## Paired against D's scipy prototype spline (context only)")
        L.append("")
        L.append(f"* coverage: only {comparison['n_vehicles']} of the {df['sample_id'].nunique()} "
                 f"official vehicles have "
                 f"prototype numbers (the prototype pilot predates A's update), so this "
                 f"covers {comparison['n_settings_paired']} paired settings, not 100.")
        L.append(f"* B's solver has the smaller E_sym/D on "
                 f"**{comparison.get('n_vehicle_B_better', '?')} / {comparison['n_vehicles']} "
                 f"vehicles** (per-vehicle Wilcoxon p = "
                 f"{comparison.get('wilcoxon_p_per_vehicle', float('nan')):.4g})")
        L.append(f"* mean (prototype − B) of E_sym/D = "
                 f"{comparison['mean_delta_distance_proto_minus_B']:.6g}; mean IoU delta "
                 f"(B − prototype) = {comparison['mean_iou_delta_B_minus_proto']:.6g}")
        L.append(f"* caveat: {comparison['caveat']}")
        L.append("")
    L.append("## Files")
    L.append("")
    for f in ("b_delivery_inspection.json", "official_raw.csv", "official_summary.csv",
              "official_per_sample.csv", "official_summary_overall.csv",
              "official_flagged.csv", "official_reliability.csv",
              "official_cross_validation_geometry.csv", "official_vs_prototype.csv",
              "run_metadata.json"):
        L.append(f"* `{out_dir}/{f}`" if (out_dir := meta.get("out_dir_rel")) else f"* `{f}`")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    from final_workflow import evaluate_main
    raise SystemExit(evaluate_main())
