"""Operation counts and reproducible microbenchmarks for official B/E methods."""

from __future__ import annotations

import argparse
import csv
import gc
import json
import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from src.adapters import load_b_api
from src.baseline import fit_periodic_linear


def operation_counts(m: int) -> dict[str, int]:
    """Exact arithmetic counts for B's current scalar loop structure."""
    m = int(m)
    if m < 1:
        raise ValueError("m must be positive")
    return {
        "m": m,
        "lu_elimination_arithmetic": (4 * m**3 - 3 * m**2 - m) // 6,
        "pivot_comparisons": m * (m - 1) // 2,
        "two_rhs_triangular_arithmetic": 4 * m**2 - 2 * m,
        "dense_matrix_entries": m**2,
    }


def ellipse_nodes(m: int) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(m, dtype=np.float64) / float(m)
    angle = 2.0 * np.pi * t
    return t, np.column_stack((2.0 * np.cos(angle), np.sin(angle)))


def timed_repetitions(fn, warmups: int, repeats: int) -> list[int]:
    for _ in range(warmups):
        fn()
    samples = []
    enabled = gc.isenabled()
    gc.disable()
    try:
        for _ in range(repeats):
            start = time.perf_counter_ns()
            fn()
            samples.append(time.perf_counter_ns() - start)
    finally:
        if enabled:
            gc.enable()
    return samples


def percentile(values, p: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), p))


def summarize(values: list[int]) -> dict[str, float]:
    return {
        "median_ns": float(statistics.median(values)),
        "q1_ns": percentile(values, 25),
        "q3_ns": percentile(values, 75),
        "iqr_ns": percentile(values, 75) - percentile(values, 25),
    }


def benchmark_case(b_api, m: int, q: int, warmups: int, repeats: int):
    t, points = ellipse_nodes(m)
    query = np.arange(q, dtype=np.float64) / float(q)
    matrix, rhs, widths, slopes = b_api.assemble_periodic_system(t, points)
    factors = b_api.lu_factor(matrix)
    second = b_api.lu_solve(factors, rhs)
    spline = b_api.fit_periodic_spline(t, points)
    linear = fit_periodic_linear(t, points)
    stages = {
        "spline_system": lambda: b_api.assemble_periodic_system(t, points),
        "spline_lu": lambda: b_api.lu_factor(matrix),
        "spline_two_rhs_solve": lambda: b_api.lu_solve(factors, rhs),
        "spline_coefficients": lambda: b_api.build_coefficients(points, widths, slopes, second),
        "spline_fit_total": lambda: b_api.fit_periodic_spline(t, points),
        "spline_evaluate": lambda: spline.evaluate(query),
        "spline_fit_and_evaluate": lambda: b_api.fit_periodic_spline(t, points).evaluate(query),
        "linear_fit": lambda: fit_periodic_linear(t, points),
        "linear_evaluate": lambda: linear.evaluate(query),
        "linear_fit_and_evaluate": lambda: fit_periodic_linear(t, points).evaluate(query),
    }
    rows = []
    for stage, fn in stages.items():
        for repeat, elapsed in enumerate(timed_repetitions(fn, warmups, repeats), start=1):
            rows.append({"m": m, "q": q, "stage": stage, "repeat": repeat,
                         "elapsed_ns": elapsed})
    return rows


def benchmark_cases(config: dict) -> list[tuple[int, int]]:
    """Return the requested (m, q) cells once, preserving scan order."""
    analytic_q = int(config["analytic_q"])
    fixed_m = int(config["q_scan_fixed_m"])
    requested = [(int(m), analytic_q) for m in config["m_values"]]
    requested.extend((fixed_m, int(q)) for q in config["q_values"])
    return list(dict.fromkeys(requested))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(config_path: Path, b_root: Path, output: Path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    b_api = load_b_api(b_root)
    warmups = int(config["warmups"])
    repeats = int(config["repeats"])
    raw = []
    for m, q in benchmark_cases(config):
        raw.extend(benchmark_case(b_api, m, q, warmups, repeats))

    grouped = {}
    for row in raw:
        grouped.setdefault((row["m"], row["q"], row["stage"]), []).append(row["elapsed_ns"])
    summary = []
    for (m, q, stage), values in sorted(grouped.items()):
        summary.append({"m": m, "q": q, "stage": stage, **summarize(values)})

    counts = [operation_counts(int(m)) for m in config["m_values"]]
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "timing_raw.csv", raw, ["m", "q", "stage", "repeat", "elapsed_ns"])
    write_csv(output / "timing_summary.csv", summary,
              ["m", "q", "stage", "median_ns", "q1_ns", "q3_ns", "iqr_ns"])
    write_csv(output / "operation_counts.csv", counts, list(counts[0]))
    environment = {
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "numpy": np.__version__,
        "timer": "time.perf_counter_ns",
        "garbage_collection_during_measurement": "disabled",
        "warmups": warmups,
        "repeats": repeats,
        "allocation_note": "timed functions include their normal output-array allocations",
    }
    (output / "environment.json").write_text(
        json.dumps(environment, indent=2) + "\n", encoding="utf-8"
    )
    return {"raw_rows": len(raw), "summary_rows": len(summary), "output": str(output)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--b-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = run(args.config, args.b_root, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
