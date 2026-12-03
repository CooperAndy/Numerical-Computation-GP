"""Create inspectable official summaries from D's 200-row vehicle table."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path


def mean(values):
    return statistics.fmean(values)


def sd(values):
    return statistics.stdev(values) if len(values) > 1 else 0.0


def read_rows(path: Path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row["m"] = int(row["m"])
        row["distance_normalized"] = float(row["distance_normalized"])
        row["iou"] = float(row["iou"])
    return rows


def write_csv(path: Path, rows: list[dict]):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(raw_path: Path, output: Path):
    rows = read_rows(raw_path)
    if len(rows) != 200:
        raise ValueError(f"expected 200 rows, found {len(rows)}")
    grouped = defaultdict(list)
    by_case = {}
    for row in rows:
        grouped[(row["method"], row["m"])].append(row)
        by_case[(row["sample_id"], row["m"], row["method"])] = row

    summary = []
    for (method, m), group in sorted(grouped.items()):
        distances = [row["distance_normalized"] for row in group]
        ious = [row["iou"] for row in group]
        summary.append({
            "method": method,
            "m": m,
            "n_vehicles": len(group),
            "mean_distance_normalized": mean(distances),
            "sd_distance_normalized": sd(distances),
            "median_distance_normalized": statistics.median(distances),
            "mean_iou": mean(ious),
            "sd_iou": sd(ious),
            "min_iou": min(ious),
            "warning_count": sum(row["validity_status"] != "valid" for row in group),
            "self_intersection_count": sum(row["self_intersection"] == "True" for row in group),
            "out_of_bounds_count": sum(row["out_of_bounds"] == "True" for row in group),
        })

    paired = []
    samples = sorted({row["sample_id"] for row in rows})
    ms = sorted({row["m"] for row in rows})
    b_name = "B_Periodic_Cubic_Spline"
    e_name = "E_Periodic_Linear"
    for m in ms:
        distance_advantage = []
        iou_advantage = []
        for sample in samples:
            b = by_case[(sample, m, b_name)]
            e = by_case[(sample, m, e_name)]
            distance_advantage.append(e["distance_normalized"] - b["distance_normalized"])
            iou_advantage.append(b["iou"] - e["iou"])
        paired.append({
            "m": m,
            "n_vehicles": len(samples),
            "mean_linear_minus_spline_distance": mean(distance_advantage),
            "median_linear_minus_spline_distance": statistics.median(distance_advantage),
            "n_spline_better_distance": sum(value > 0 for value in distance_advantage),
            "n_linear_better_distance": sum(value < 0 for value in distance_advantage),
            "mean_spline_minus_linear_iou": mean(iou_advantage),
            "n_spline_better_iou": sum(value > 0 for value in iou_advantage),
            "n_linear_better_iou": sum(value < 0 for value in iou_advantage),
        })

    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "vehicle_summary.csv", summary)
    write_csv(output / "paired_summary.csv", paired)
    machine_summary = {
        "case_count": len(rows),
        "sample_count": len(samples),
        "methods": sorted({row["method"] for row in rows}),
        "m_values": ms,
        "warning_count": sum(row["validity_status"] != "valid" for row in rows),
        "metrics_na_count": sum(row["metrics_status"] == "NA" for row in rows),
        "summary_file": "vehicle_summary.csv",
        "paired_file": "paired_summary.csv",
    }
    (output / "official_summary.json").write_text(
        json.dumps(machine_summary, indent=2) + "\n", encoding="utf-8"
    )
    return machine_summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(summarize(args.raw, args.output), indent=2))


if __name__ == "__main__":
    main()
