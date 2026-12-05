"""Unified entry point for member E validation, predictions, and timing."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run_checked(command):
    subprocess.run(command, cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")

    predictions = sub.add_parser("predictions")
    predictions.add_argument("--a-root", type=Path, required=True)
    predictions.add_argument("--b-root", type=Path, required=True)
    predictions.add_argument("--output", type=Path, default=ROOT / "results" / "predictions")

    cost = sub.add_parser("cost")
    cost.add_argument("--b-root", type=Path, required=True)
    cost.add_argument("--output", type=Path, default=ROOT / "results" / "raw")

    vehicle_timing = sub.add_parser("vehicle-timing")
    vehicle_timing.add_argument("--a-root", type=Path, required=True)
    vehicle_timing.add_argument("--b-root", type=Path, required=True)
    vehicle_timing.add_argument("--d-root", type=Path, required=True)
    vehicle_timing.add_argument("--output", type=Path, default=ROOT / "results" / "raw")

    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("--d-root", type=Path, required=True)
    evaluate.add_argument("--reference-root", type=Path, required=True)
    evaluate.add_argument("--predictions", type=Path,
                          default=ROOT / "results" / "predictions")
    evaluate.add_argument("--output", type=Path,
                          default=ROOT / "results" / "official")
    evaluate.add_argument("--R", type=int, default=2048)

    summarize = sub.add_parser("summarize")
    summarize.add_argument("--raw", type=Path,
                           default=ROOT / "results" / "official" / "vehicle_raw.csv")
    summarize.add_argument("--output", type=Path,
                           default=ROOT / "results" / "official")

    analytic = sub.add_parser("analytic")
    analytic.add_argument("--b-root", type=Path, required=True)
    analytic.add_argument("--output", type=Path,
                          default=ROOT / "results" / "raw" / "analytic_accuracy.csv")

    figures = sub.add_parser("figures")
    figures.add_argument("--output", type=Path,
                         default=ROOT / "results" / "figures")

    args = parser.parse_args()
    if args.command == "validate":
        run_checked([sys.executable, "-m", "unittest", "discover", "-v"])
    elif args.command == "predictions":
        run_checked([
            sys.executable, "-m", "experiments.official_predictions",
            "--a-root", str(args.a_root), "--b-root", str(args.b_root),
            "--output", str(args.output),
        ])
    elif args.command == "cost":
        run_checked([
            sys.executable, "-m", "experiments.cost",
            "--config", str(ROOT / "configs" / "main.json"),
            "--b-root", str(args.b_root), "--output", str(args.output),
        ])
    elif args.command == "vehicle-timing":
        run_checked([
            sys.executable, "-m", "experiments.vehicle_timing",
            "--config", str(ROOT / "configs" / "main.json"),
            "--a-root", str(args.a_root),
            "--b-root", str(args.b_root),
            "--d-root", str(args.d_root),
            "--output", str(args.output),
        ])
    elif args.command == "evaluate":
        run_checked([
            sys.executable, "-m", "experiments.evaluate_official",
            "--d-root", str(args.d_root),
            "--reference-root", str(args.reference_root),
            "--predictions", str(args.predictions),
            "--output", str(args.output), "--R", str(args.R),
        ])
    elif args.command == "summarize":
        run_checked([
            sys.executable, "-m", "experiments.summarize_official",
            "--raw", str(args.raw), "--output", str(args.output),
        ])
    elif args.command == "analytic":
        run_checked([
            sys.executable, "-m", "experiments.analytic_accuracy",
            "--config", str(ROOT / "configs" / "main.json"),
            "--b-root", str(args.b_root), "--output", str(args.output),
        ])
    elif args.command == "figures":
        run_checked([
            sys.executable, "-m", "experiments.plot_results",
            "--vehicle-summary", str(ROOT / "results" / "official" / "vehicle_summary.csv"),
            "--timing-summary", str(ROOT / "results" / "raw" / "timing_summary.csv"),
            "--analytic", str(ROOT / "results" / "raw" / "analytic_accuracy.csv"),
            "--vehicle-timing", str(ROOT / "results" / "raw" / "vehicle_timing_summary.csv"),
            "--output", str(args.output),
        ])


if __name__ == "__main__":
    main()
