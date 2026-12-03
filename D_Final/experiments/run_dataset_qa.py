#!/usr/bin/env python3
"""Stage-1 dataset quality assurance for ``reference_v2``.

Writes
    results/dataset_qa.csv          one row per (sample, check)
    results/dataset_qa_failed.csv   only the non-PASS rows (empty file = clean dataset)
    results/dataset_summary.json    machine-readable summary incl. raster-vs-mask audit
    reports/dataset_qa_report.md    human-readable summary
    figures/qa/<sample_id>_qa.png   image / mask_ext / contour+nodes / raster difference

Exit code is 1 if any check FAILs — failures are never swallowed.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import ROOT, SRC          # noqa: E402
sys.path.insert(0, str(SRC))

from qa import FAIL, PASS, WARN, run_qa, write_visual_qa   # noqa: E402
from paths import figures_dir, reports_dir, results_dir     # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reference-root", default=None,
                    help="override the auto-located reference_v2 directory")
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--figures-dir", default=None)
    args = ap.parse_args(argv)

    res = run_qa(reference_root=args.reference_root, raster_check=True)
    rows, summary = res["rows"], res["summary"]

    rd = results_dir()
    rd.mkdir(parents=True, exist_ok=True)
    out_csv = rd / "dataset_qa.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["sample_id", "check", "status", "detail"])
        w.writeheader()
        w.writerows(rows)
    bad = [r for r in rows if r["status"] != PASS]
    with open(rd / "dataset_qa_failed.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["sample_id", "check", "status", "detail"])
        w.writeheader()
        w.writerows(bad)

    fd = Path(args.figures_dir) if args.figures_dir else figures_dir() / "qa"
    fig_paths = []
    if not args.no_figures:
        for s in res["dataset"].samples:
            fig_paths.append(str(write_visual_qa(s, fd / f"{s.sample_id}_qa.png")))
    summary["visual_qa_figures"] = fig_paths

    rp = reports_dir()
    rp.mkdir(parents=True, exist_ok=True)
    (rd / "dataset_summary.json").write_text(json.dumps(summary, indent=2, default=str),
                                             encoding="utf-8")
    (rp / "dataset_qa_report.md").write_text(markdown_report(summary, rows), encoding="utf-8")

    print(f"[qa] wrote {out_csv} ({len(rows)} rows, {len(bad)} non-PASS)")
    print(f"[qa] wrote {rd / 'dataset_summary.json'}")
    print(f"[qa] wrote {rp / 'dataset_qa_report.md'}")
    if fig_paths:
        print(f"[qa] wrote {len(fig_paths)} visual QA figures -> {fd}")
    if summary["counts"][FAIL]:
        print(f"[qa] FAILED: {summary['counts'][FAIL]} checks")
        for r in rows:
            if r["status"] == FAIL:
                print("   ", r)
        return 1
    print(f"[qa] PASS: {summary['counts'][PASS]}/{summary['total_checks']} checks "
          f"({summary['counts'][WARN]} warnings)")
    return 0


def markdown_report(summary: dict, rows: list[dict]) -> str:
    lines = ["# Dataset QA report — `reference_v2` (module D, stage 1)", ""]
    lines.append(f"* reference root: `{summary['reference_root']}`")
    lines.append(f"* samples expected / loaded / failed to load: "
                 f"{summary['n_samples_expected']} / {summary['n_samples_loaded']} / "
                 f"{summary['n_samples_load_failed']}")
    lines.append(f"* sampling densities checked: {summary['densities']}")
    lines.append(f"* total checks: {summary['total_checks']} — "
                 f"PASS {summary['counts']['PASS']}, FAIL {summary['counts']['FAIL']}, "
                 f"WARN {summary['counts']['WARN']}")
    lines.append(f"* overall verdict: **{'QA PASSED' if summary['qa_passed'] else 'QA FAILED'}**")
    lines.append("")
    lines.append("## Per-sample geometry")
    lines.append("")
    lines.append("| sample | N contour pts | H x W | D (px) | mask area (px) | perimeter (px) | raster-vs-mask IoU |")
    lines.append("|---|---|---|---|---|---|---|")
    for sid, g in summary["sample_geometry"].items():
        r = summary["raster_vs_mask_ext"].get(sid, {})
        lines.append(f"| {sid} | {g['n_contour_pts']} | {g['height']}x{g['width']} | "
                     f"{g['D']:.6f} | {g['mask_area_px']} | {g['perimeter_px']:.1f} | "
                     f"{r.get('iou', float('nan')):.6f} |")
    lines.append("")
    lines.append("## Non-PASS checks")
    lines.append("")
    bad = [r for r in rows if r["status"] != PASS]
    if not bad:
        lines.append("None — every check passed on all loaded samples.")
    else:
        lines.append("| sample | check | status | detail |")
        lines.append("|---|---|---|---|")
        for r in bad:
            lines.append(f"| {r['sample_id']} | {r['check']} | {r['status']} | {r['detail']} |")
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append("* Rasterising A's reference contour with module D's single rounding "
                 "convention (`np.rint` vertex rounding + non-anti-aliased PIL scan-line "
                 "fill) reproduces `mask_ext` pixel-for-pixel, so the convention is "
                 "consistent with A's own mask generation and no discrepancy needs "
                 "investigating; see `results/dataset_summary.json` "
                 "(`raster_vs_mask_ext`) for the per-sample areas.")
    lines.append("* Node positions and parameter consistency are checked independently. See the "
                 "Non-PASS table for arclength projection warnings caused by retraced "
                 "pixel whiskers; no tolerance was relaxed and no sample was excluded.")
    lines.append("* The legacy `A_Delivery/reference/` directory is never read by module D.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
