#!/usr/bin/env python3
"""Which reference contours carry Moore-tracing artefacts, and what do they break?

Separates two different things that both surface as "self-intersection" in dataset QA:

* **retraced whisker** — the tracer walks onto a one-pixel protrusion and back over the same
  pixel edge. Zero enclosed area, so the silhouette and `mask_ext` are untouched (IoU stays
  1.0), but it inflates the perimeter and makes arc length two-valued there;
* **vertex tangency** — the boundary passes the same pixel corner twice without overlapping
  an edge.

Then it measures the consequence that actually matters for reconstruction: the closest pair
of sampling nodes per density. If a whisker makes two nodes nearly coincident, a periodic
cubic interpolant can form a tiny genuine loop, so this script also reports which delivered
reconstructions self-intersect and where.

Writes results/tracing_artefacts.csv and reports/tracing_artefacts.md.
Nothing is excluded and no threshold is changed: this is diagnosis, not filtering.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import SRC                       # noqa: E402
sys.path.insert(0, str(SRC))

from adapters import b_adapter                    # noqa: E402
from curve_validation import (degenerate_backtrack_spikes, self_intersection_info,
                              signed_area)
from data_loader import Dataset, strip_duplicate_endpoint  # noqa: E402
from metrics import polyline_length, point_to_polyline_distance  # noqa: E402
from paths import module_root, reports_dir, results_dir        # noqa: E402
from rasterization import rasterize_curve         # noqa: E402
from metrics import calculate_iou                 # noqa: E402

MS = (16, 32, 64, 128, 256)


def closest_node_pair(xy: np.ndarray) -> float:
    d = np.linalg.norm(xy[:, None, :] - xy[None, :, :], axis=2) + np.eye(len(xy)) * 9e9
    return float(d.min())


def _nearest_whisker_distance(pt, whisker_pts) -> float:
    if not whisker_pts:
        return float("nan")
    w = np.asarray(whisker_pts, dtype=np.float64)
    return float(np.min(np.linalg.norm(w - np.asarray(pt, float), axis=1)))


def crossing_locations(curve: np.ndarray, limit: int = 4) -> list:
    """Pixel location of transverse crossings in a reconstruction (shapely)."""
    try:
        from shapely.geometry import LineString
        from shapely.strtree import STRtree
    except ImportError:                                # pragma: no cover
        return []
    ring = np.vstack([curve, curve[:1]])
    A, B = ring[:-1], ring[1:]
    n = len(A)
    seg = [LineString([A[i], B[i]]) for i in range(n)]
    tree = STRtree(seg)
    out, seen = [], set()
    for i in range(n):
        for jj in tree.query(seg[i]):
            j = int(jj)
            if abs(i - j) <= 1 or {i, j} == {0, n - 1}:
                continue
            key = (min(i, j), max(i, j))
            if key in seen or not seg[i].intersects(seg[j]):
                continue
            seen.add(key)
            it = seg[i].intersection(seg[j])
            if it.geom_type == "Point" and it.length == 0:
                ends = {seg[i].coords[0], seg[i].coords[1],
                        seg[j].coords[0], seg[j].coords[1]}
                if not any(it.equals(Point_(e)) for e in ends for Point_ in [
                        __import__("shapely.geometry", fromlist=["Point"]).Point]):
                    out.append((round(it.x, 3), round(it.y, 3)))
    return out[:limit]


def official_b_source():
    return module_root() / "results/official/B_Periodic_Cubic_Spline/predictions"


def load_official_curves(dataset, source=None):
    """Fail before report generation unless the official 20 x 5 grid is complete."""
    if len(dataset) != 20 or dataset.errors:
        raise ValueError("Official tracing requires 20 authoritative vehicles without load errors")
    origin = Path(source).resolve() if source is not None else official_b_source().resolve()
    records = b_adapter.load_b_predictions(origin, dataset=dataset)
    expected = {(sid, m) for sid in dataset.by_id for m in MS}
    actual = [(r.sample_id, r.m) for r in records]
    if len(records) != 100 or len(set(actual)) != 100 or set(actual) != expected:
        raise ValueError("Official tracing requires exactly 100 unique reconstructions: 20 vehicles x 5 densities; missing, duplicate or unexpected settings")
    for rec in records:
        if rec.method != "B_Periodic_Cubic_Spline" or rec.q != 4096 or rec.coordinate_system != "pixel":
            raise ValueError("Official B metadata method/q/coordinate mismatch")
    return {(r.sample_id, r.m): r.curve_xy for r in records}, origin


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reference-root", default=None)
    ap.add_argument("--b-source", default=None,
                    help="explicit official B predictions directory; default is the package official 100-curve input")
    ap.add_argument("--out-dir", type=Path, help="optional diagnostic output directory (CSV, report and metadata)")
    args = ap.parse_args(argv)

    ds = Dataset(args.reference_root)
    curves, source = load_official_curves(ds, args.b_source)

    rows = []
    for s in ds.samples:
        c = strip_duplicate_endpoint(s.contour)
        spikes = degenerate_backtrack_spikes(c)
        info = self_intersection_info(c)
        per = polyline_length(c)
        retraced = 2.0 * sum(sp["length_px"] for sp in spikes)
        area = abs(signed_area(c))
        iou = calculate_iou(s.mask_ext, rasterize_curve(s.contour, s.image_shape))
        row = {"sample_id": s.sample_id, "n_contour_pts": len(c),
               "perimeter_px": per,
               "retraced_edges": len(spikes),
               "retraced_perimeter_px": retraced,
               "retraced_perimeter_pct": 100.0 * retraced / per,
               "vertex_tangencies": info["n_tangencies"],
               "coincident_overlaps": info.get("n_coincident_overlaps", 0),
               "transverse_crossings_in_contour": info["n_crossings"],
               "whisker_locations": ";".join(
                   f"({sp['from'][0]:.0f},{sp['from'][1]:.0f})->({sp['to'][0]:.0f},{sp['to'][1]:.0f})"
                   for sp in spikes),
               "raster_vs_mask_ext_iou": iou,
               "enclosed_area_px2": area,
               "curve_crossing_locations": []}
        for m in MS:
            xy, _t = s.nodes(m)
            row[f"closest_node_pair_m{m}"] = closest_node_pair(xy)
            key = (s.sample_id, m)
            if key in curves:
                cc = strip_duplicate_endpoint(curves[key])
                ci = self_intersection_info(cc)
                row[f"curve_crossings_m{m}"] = ci["n_crossings"]
                if ci["n_crossings"]:
                    locs = crossing_locations(cc)
                    whiskers = [(sp["from"], sp["to"]) for sp in spikes]
                    whisker_pts = [q for pair in whiskers for q in pair]
                    dists = [_nearest_whisker_distance(l, whisker_pts) for l in locs]
                    row["curve_crossing_locations"].append(
                        {"m": m, "points": locs,
                         "dist_to_whisker_px": [round(d, 2) for d in dists],
                         "closest_node_pair_px": round(closest_node_pair(s.nodes(m)[0]), 4)})
        rows.append(row)
    df = pd.DataFrame(rows)
    flat = df.copy()
    if "curve_crossing_locations" in flat:
        flat["curve_crossing_locations"] = flat["curve_crossing_locations"].map(
        lambda v: " | ".join(f"m={d['m']} at {d['points']} "
                             f"(node pair {d['closest_node_pair_px']}px, "
                             f"{d['dist_to_whisker_px']}px from whisker)"
                             for d in v) if isinstance(v, list) else str(v))
    out_csv = (args.out_dir or results_dir()) / "tracing_artefacts.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    flat.to_csv(out_csv, index=False)

    aff = df[df["retraced_edges"] > 0]
    bad = []
    for _, r in df.iterrows():
        for m in MS:
            if not (r.get(f"curve_crossings_m{m}", 0) or 0):
                continue
            for d in r["curve_crossing_locations"]:
                if d["m"] == m:
                    bad.append((r["sample_id"], m, d["closest_node_pair_px"],
                                d["points"], d["dist_to_whisker_px"]))

    L = ["# Tracing artefacts in A's reference contours", ""]
    L.append(f"* dataset: `{ds.root}` · {len(ds)} samples · densities {list(MS)}")
    L.append(f"* full table: `results/{out_csv.name}` · diagnosis only: no sample was "
             f"excluded and no QA tolerance was changed")
    L.append("")
    L.append("## Samples carrying a retraced whisker")
    L.append("")
    if len(aff) == 0:
        L.append("None.")
    else:
        L.append("| sample | retraced edges | fake perimeter | % of perimeter | "
                 "vertex tangencies | coincident overlaps | transverse crossings | "
                 "raster vs mask_ext IoU | location |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for _, r in aff.iterrows():
            L.append(f"| `{r['sample_id']}` | {r['retraced_edges']} | "
                     f"{r['retraced_perimeter_px']:.3f} px | "
                     f"{r['retraced_perimeter_pct']:.2f}% | {r['vertex_tangencies']} | "
                     f"{r['coincident_overlaps']} | "
                     f"{r['transverse_crossings_in_contour']} | "
                     f"{r['raster_vs_mask_ext_iou']:.6f} | {r['whisker_locations']} |")
    L.append("")
    L.append("## Effect on the sampling nodes (closest pair of nodes, px)")
    L.append("")
    L.append("| sample | " + " | ".join(f"m={m}" for m in MS) + " |")
    L.append("|---|" + "---|" * len(MS))
    for _, r in df.iterrows():
        vals = [r[f"closest_node_pair_m{m}"] for m in MS]
        flag = " **(near-coincident)**" if min(vals) < 0.2 else ""
        cell = " | ".join(f"{v:.3f}" for v in vals)
        L.append(f"| `{r['sample_id']}` | {cell} |{flag}" if not flag
                 else f"| `{r['sample_id']}` | {cell} | ← closest pair {min(vals):.4f} px")
    L.append("")
    L.append("## Does it propagate into the reconstructions?")
    L.append("")
    if curves:
        L.append(f"* reconstructions checked: {len(curves)} (member B's delivered curves)")
        if bad:
            L.append("* **settings whose reconstruction self-intersects:**")
            L.append("")
            L.append("  | sample | m | closest node pair (px) | crossing point (px) | "
                      "distance from the whisker (px) |")
            L.append("  |---|---|---|---|---|")
            for sid, m, d, pts, dw in bad:
                L.append(f"  | `{sid}` | {m} | {d:.4f} | {pts} | {dw} |")
            L.append("")
            L.append("  Two different mechanisms, told apart by the last two columns: a "
                      "crossing **at** the whisker with a near-coincident knot pair is the "
                      "whisker itself (the spline is asked to pass through two knots that are "
                      "microscopically apart), whereas a crossing some distance away with "
                      "normal knot spacing is local ringing next to a sharp pixel step - a "
                      "property of the interpolant on a staircase contour, which the whisker "
                      "may or may not have provoked. D reports both as `self_crossing` and "
                      "keeps the metrics either way.")
            L.append("")
        else:
            L.append("* no reconstruction self-intersects")
    else:
        L.append("* skipped (--no-curves or no B delivery found)")
    L.append("")
    L.append("## Reading")
    L.append("")
    L.append("* A retraced whisker encloses no area: the rasterised contour still equals "
             "`mask_ext` exactly (IoU column), so the **silhouette geometry is not wrong**.")
    L.append("* What it does change is the *parametrisation*: the whisker adds perimeter that "
             "bounds nothing, so arc-length position becomes two-valued there and the equal "
             "arc-length nodes can land on top of each other.")
    L.append("* The diagnostic that decides whether this matters is the closest pair of "
             "sampling nodes: a whisker only harms an interpolant when it drives two knots "
             "towards coincidence, because a cubic spline through near-duplicate knots can "
             "ring and form a tiny loop.")
    p = (args.out_dir or reports_dir()) / "tracing_artefacts.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    L.insert(3, f"* official B source: `{source}`; grid validation: 20 vehicles x 5 densities = 100 unique settings (no archive fallback)")
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    metadata = {"official_b_source": str(source), "reference_root": str(ds.root),
                "n_vehicles": len(ds), "m_values": list(MS), "n_reconstructions": len(curves),
                "complete_unique_grid": True,
                "self_crossing_settings": [{"sample_id": sid, "m": int(m)} for sid, m, *_ in bad],
                "input_sha256": {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                                 for f in sorted(source.glob("*")) if f.is_file()}}
    (out_csv.parent / "tracing_artefacts_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"[artefacts] {len(aff)}/{len(ds)} contours carry a retraced whisker; "
          f"{len(bad)} reconstruction settings self-intersect")
    for sid, m, d, pts, dw in bad:
        print(f"[artefacts]   {sid} m={m}: loop at {pts}, {dw}px from the whisker, "
              f"closest node pair {d:.4f}px")
    print(f"[artefacts] wrote {out_csv}\n[artefacts] wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
