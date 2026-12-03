"""Rebuild member E's official figures only from saved CSV evidence."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path

MPL_CACHE = Path(__file__).resolve().parents[1] / ".mplconfig"
MPL_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPL_CACHE))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


LABELS = {
    "B_Periodic_Cubic_Spline": "Periodic cubic spline",
    "E_Periodic_Linear": "Periodic linear baseline",
}
COLORS = {
    "B_Periodic_Cubic_Spline": "#2367B1",
    "E_Periodic_Linear": "#D05A35",
}
MARKERS = {
    "B_Periodic_Cubic_Spline": "o",
    "E_Periodic_Linear": "s",
}


def read_csv(path: Path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def finish(path: Path):
    plt.grid(True, which="both", alpha=0.25)
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(path, dpi=220, bbox_inches="tight")
    plt.close()


def plot_vehicle(summary_path: Path, output: Path):
    rows = read_csv(summary_path)
    for metric, ylabel, filename in (
        ("mean_distance_normalized", "Mean normalized contour distance",
         "fig01_vehicle_distance_vs_m.png"),
        ("mean_iou", "Mean IoU", "fig02_vehicle_iou_vs_m.png"),
    ):
        plt.figure(figsize=(6.4, 4.2))
        for method in LABELS:
            group = sorted((row for row in rows if row["method"] == method),
                           key=lambda row: int(row["m"]))
            ms = [int(row["m"]) for row in group]
            plt.plot(ms,
                     [float(row[metric]) for row in group],
                     marker=MARKERS[method], color=COLORS[method], linewidth=2,
                     label=LABELS[method])
        plt.xscale("log", base=2)
        plt.xticks(ms, [str(value) for value in ms])
        if metric == "mean_distance_normalized":
            plt.yscale("log")
        plt.xlabel("Number of interpolation nodes, m")
        plt.ylabel(ylabel)
        plt.title("Official 20-vehicle reconstruction")
        finish(output / filename)


def plot_timing(timing_path: Path, output: Path):
    rows = read_csv(timing_path)
    wanted = {
        "B_Periodic_Cubic_Spline": "spline_fit_and_evaluate",
        "E_Periodic_Linear": "linear_fit_and_evaluate",
    }
    plt.figure(figsize=(6.4, 4.2))
    for method, stage in wanted.items():
        group = sorted((row for row in rows
                        if row["stage"] == stage and int(row["q"]) == 16384),
                       key=lambda row: int(row["m"]))
        ms = [int(row["m"]) for row in group]
        plt.plot(ms,
                 [float(row["median_ns"]) / 1e6 for row in group],
                 marker=MARKERS[method], color=COLORS[method], linewidth=2,
                 label=LABELS[method])
    plt.xscale("log", base=2)
    plt.xticks(ms, [str(value) for value in ms])
    plt.yscale("log")
    plt.xlabel("Number of interpolation nodes, m")
    plt.ylabel("Median fit + evaluation time (ms), q=16384")
    plt.title("Controlled core timing (20 repetitions)")
    finish(output / "fig03_core_time_vs_m.png")


def plot_analytic(accuracy_path: Path, timing_path: Path, output: Path):
    accuracy = read_csv(accuracy_path)
    timing = read_csv(timing_path)
    stage_by_method = {
        "B_Periodic_Cubic_Spline": "spline_fit_and_evaluate",
        "E_Periodic_Linear": "linear_fit_and_evaluate",
    }
    time_lookup = {
        (row["stage"], int(row["m"])): float(row["median_ns"]) / 1e6
        for row in timing if int(row["q"]) == 16384
    }
    plt.figure(figsize=(6.4, 4.2))
    for method in LABELS:
        group = sorted((row for row in accuracy if row["method"] == method),
                       key=lambda row: int(row["m"]))
        ms = [int(row["m"]) for row in group]
        plt.plot(ms,
                 [float(row["max_position_error"]) for row in group],
                 marker=MARKERS[method], color=COLORS[method], linewidth=2,
                 label=LABELS[method])
    plt.xscale("log", base=2)
    plt.xticks(ms, [str(value) for value in ms])
    plt.yscale("log")
    plt.xlabel("Number of interpolation nodes, m")
    plt.ylabel("Maximum position error")
    plt.title("Controlled smooth ellipse")
    finish(output / "fig04_analytic_error_vs_m.png")

    plt.figure(figsize=(6.4, 4.2))
    for method, stage in stage_by_method.items():
        group = sorted((row for row in accuracy if row["method"] == method),
                       key=lambda row: int(row["m"]))
        plt.plot([time_lookup[(stage, int(row["m"]))] for row in group],
                 [float(row["max_position_error"]) for row in group],
                 marker=MARKERS[method], color=COLORS[method], linewidth=2,
                 label=LABELS[method])
    plt.xscale("log")
    plt.yscale("log")
    plt.xlabel("Median fit + evaluation time (ms), q=16384")
    plt.ylabel("Maximum position error")
    plt.title("Accuracy-cost tradeoff on smooth ellipse")
    finish(output / "fig05_analytic_error_vs_time.png")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vehicle-summary", type=Path, required=True)
    parser.add_argument("--timing-summary", type=Path, required=True)
    parser.add_argument("--analytic", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    plot_vehicle(args.vehicle_summary, args.output)
    plot_timing(args.timing_summary, args.output)
    plot_analytic(args.analytic, args.timing_summary, args.output)
    print(f"wrote five figures to {args.output}")


if __name__ == "__main__":
    main()
