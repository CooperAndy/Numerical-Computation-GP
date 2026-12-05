"""Stage-by-stage timing on the official 20-vehicle B/E experiment."""

from __future__ import annotations

import argparse
import csv
import gc
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from src.adapters import METHOD_B, METHOD_E, load_b_api, load_d_api, save_prediction
from src.baseline import fit_periodic_linear


STAGE_FIELDS = (
    "read_inputs_ns",
    "preprocess_ns",
    "fit_total_ns",
    "evaluate_ns",
    "output_ns",
    "metrics_ns",
    "producer_total_ns",
    "end_to_end_total_ns",
)

DETAIL_FIELDS = (
    "fit_system_ns",
    "fit_factor_ns",
    "fit_solve_ns",
    "fit_coefficients_ns",
)


def timed_value(fn):
    start = time.perf_counter_ns()
    value = fn()
    return value, time.perf_counter_ns() - start


def percentile(values, p: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), p))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load_case(sample, m: int):
    node_dir = sample.root / "nodes"
    transform = json.loads(
        (node_dir / f"{sample.key}_transform.json").read_text(encoding="utf-8")
    )
    nodes_t = np.load(node_dir / f"{sample.key}_nodes_t_m{m}.npy", allow_pickle=False)
    nodes_xy = np.load(node_dir / f"{sample.key}_nodes_xy_m{m}.npy", allow_pickle=False)
    return transform, nodes_t, nodes_xy


def preprocess_case(loaded):
    transform, nodes_t, nodes_xy = loaded
    centre = np.array([transform["x_c"], transform["y_c"]], dtype=np.float64)
    diagonal = float(transform["D"])
    normalized = (np.asarray(nodes_xy, dtype=np.float64) - centre) / diagonal
    return np.asarray(nodes_t, dtype=np.float64), normalized, centre, diagonal


def fit_b_detailed(b_api, nodes_t, normalized_nodes):
    detail = {}
    assembled, detail["fit_system_ns"] = timed_value(
        lambda: b_api.assemble_periodic_system(nodes_t, normalized_nodes)
    )
    matrix, rhs, widths, slopes = assembled
    factors, detail["fit_factor_ns"] = timed_value(lambda: b_api.lu_factor(matrix))
    second, detail["fit_solve_ns"] = timed_value(lambda: b_api.lu_solve(factors, rhs))

    def finish_fit():
        coefficients = b_api.build_coefficients(normalized_nodes, widths, slopes, second)
        return b_api.PeriodicSpline(
            np.asarray(nodes_t, dtype=np.float64), widths, coefficients, second
        )

    model, detail["fit_coefficients_ns"] = timed_value(finish_fit)
    detail["fit_total_ns"] = sum(detail.values())
    return model, detail


def fit_method(method: str, b_api, nodes_t, normalized_nodes):
    if method == METHOD_B:
        return fit_b_detailed(b_api, nodes_t, normalized_nodes)
    if method == METHOD_E:
        model, elapsed = timed_value(
            lambda: fit_periodic_linear(nodes_t, normalized_nodes)
        )
        detail = {name: None for name in DETAIL_FIELDS}
        detail["fit_total_ns"] = elapsed
        return model, detail
    raise ValueError(f"unsupported method: {method}")


def evaluate_model(model, centre, diagonal: float, q: int):
    query = np.arange(int(q), dtype=np.float64) / float(q)
    return np.asarray(model.evaluate(query), dtype=np.float64) * diagonal + centre


def benchmark_repeat(sample, method: str, m: int, q: int, R: int, repeat: int,
                     b_api, d_pipeline, output_dir: Path) -> dict:
    loaded, read_ns = timed_value(lambda: load_case(sample, m))
    prepared, preprocess_ns = timed_value(lambda: preprocess_case(loaded))
    nodes_t, normalized_nodes, centre, diagonal = prepared
    model, fit_detail = fit_method(method, b_api, nodes_t, normalized_nodes)
    curve, evaluate_ns = timed_value(
        lambda: evaluate_model(model, centre, diagonal, q)
    )
    _, output_ns = timed_value(
        lambda: save_prediction(
            output_dir,
            sample_id=sample.sample_id,
            method=method,
            m=m,
            curve_xy=curve,
            q=q,
            notes="vehicle timing run; normalized fit converted to pixels",
        )
    )

    metric_row, metrics_ns = timed_value(
        lambda: d_pipeline.evaluate_reconstruction(
            sample,
            curve,
            method=method,
            m=m,
            q=q,
            R=R,
            coordinate_system="pixel",
        )
    )
    metric_row.pop("_curve_pixel", None)
    producer_total = (
        read_ns + preprocess_ns + fit_detail["fit_total_ns"] + evaluate_ns + output_ns
    )
    return {
        "sample_id": sample.sample_id,
        "method": method,
        "m": int(m),
        "q": int(q),
        "R": int(R),
        "repeat": int(repeat),
        "read_inputs_ns": read_ns,
        "preprocess_ns": preprocess_ns,
        **{name: fit_detail.get(name) for name in DETAIL_FIELDS},
        "fit_total_ns": fit_detail["fit_total_ns"],
        "evaluate_ns": evaluate_ns,
        "output_ns": output_ns,
        "metrics_ns": metrics_ns,
        "producer_total_ns": producer_total,
        "end_to_end_total_ns": producer_total + metrics_ns,
        "distance_normalized": metric_row.get("distance_normalized"),
        "iou": metric_row.get("iou"),
        "validity_status": metric_row.get("validity_status"),
        "metrics_status": metric_row.get("metrics_status"),
    }


def build_summary(raw: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, int], list[dict]] = {}
    for row in raw:
        grouped.setdefault((str(row["method"]), int(row["m"])), []).append(row)
    summary = []
    for (method, m), rows in sorted(grouped.items()):
        sample_ids = sorted({str(row["sample_id"]) for row in rows})
        repeats = sorted({int(row["repeat"]) for row in rows})
        per_sample_distance = []
        per_sample_iou = []
        for sample_id in sample_ids:
            sample_rows = [row for row in rows if row["sample_id"] == sample_id]
            per_sample_distance.append(
                statistics.median(float(row["distance_normalized"]) for row in sample_rows)
            )
            per_sample_iou.append(
                statistics.median(float(row["iou"]) for row in sample_rows)
            )
        item = {
            "method": method,
            "m": m,
            "q": int(rows[0]["q"]),
            "R": int(rows[0]["R"]),
            "n_vehicles": len(sample_ids),
            "n_repeats": len(repeats),
            "n_runs": len(rows),
            "mean_distance_normalized": statistics.fmean(per_sample_distance),
            "mean_iou": statistics.fmean(per_sample_iou),
        }
        for field in STAGE_FIELDS:
            values_ms = [float(row[field]) / 1e6 for row in rows]
            stem = field.removesuffix("_ns")
            item[f"median_{stem}_ms"] = statistics.median(values_ms)
            if field in ("producer_total_ns", "end_to_end_total_ns"):
                item[f"q1_{stem}_ms"] = percentile(values_ms, 25)
                item[f"q3_{stem}_ms"] = percentile(values_ms, 75)
        summary.append(item)
    return summary


def validate_raw(raw: list[dict], sample_count: int, m_values, repeats: int):
    expected = sample_count * len(tuple(m_values)) * 2 * int(repeats)
    if len(raw) != expected:
        raise ValueError(f"expected {expected} timing runs, found {len(raw)}")
    keys = [
        (row["sample_id"], row["method"], int(row["m"]), int(row["repeat"]))
        for row in raw
    ]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate vehicle timing keys detected")
    if any(row["metrics_status"] != "ok" for row in raw):
        raise ValueError("one or more D metric runs failed")


def run(config_path: Path, a_root: Path, b_root: Path, d_root: Path, output: Path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    m_values = tuple(int(value) for value in config["m_values"])
    q = int(config["vehicle_q"])
    R = int(config["R"])
    repeats = int(config.get("vehicle_repeats", 3))
    b_api = load_b_api(b_root)
    d_data, d_pipeline = load_d_api(d_root)
    dataset = d_data.Dataset(a_root / "reference_v2", ms=m_values)
    if len(dataset) != 20 or dataset.errors:
        raise ValueError(
            f"official timing requires 20 valid vehicles; loaded={len(dataset)}, "
            f"errors={dataset.errors}"
        )

    raw = []
    enabled = gc.isenabled()
    gc.disable()
    try:
        with tempfile.TemporaryDirectory(prefix="e_vehicle_timing_") as directory:
            temp_output = Path(directory)
            total_cases = len(dataset) * len(m_values) * 2
            completed = 0
            for sample in dataset:
                for m in m_values:
                    for method in (METHOD_B, METHOD_E):
                        for repeat in range(1, repeats + 1):
                            raw.append(
                                benchmark_repeat(
                                    sample, method, m, q, R, repeat,
                                    b_api, d_pipeline, temp_output,
                                )
                            )
                        completed += 1
                        if completed % 20 == 0 or completed == total_cases:
                            print(f"[vehicle timing] {completed}/{total_cases} settings", flush=True)
    finally:
        if enabled:
            gc.enable()

    validate_raw(raw, len(dataset), m_values, repeats)
    summary = build_summary(raw)
    output.mkdir(parents=True, exist_ok=True)
    raw_fields = [
        "sample_id", "method", "m", "q", "R", "repeat",
        "read_inputs_ns", "preprocess_ns", *DETAIL_FIELDS, "fit_total_ns",
        "evaluate_ns", "output_ns", "metrics_ns", "producer_total_ns",
        "end_to_end_total_ns", "distance_normalized", "iou",
        "validity_status", "metrics_status",
    ]
    write_csv(output / "vehicle_timing_raw.csv", raw, raw_fields)
    write_csv(output / "vehicle_timing_summary.csv", summary, list(summary[0]))
    environment = {
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "numpy": np.__version__,
        "timer": "time.perf_counter_ns",
        "garbage_collection_during_measurement": "disabled",
        "vehicle_count": len(dataset),
        "m_values": list(m_values),
        "q": q,
        "R": R,
        "repeats": repeats,
        "read_note": "input files are read repeatedly; operating-system file cache is not cleared",
        "metric_note": "D's unchanged evaluate_reconstruction pipeline is timed in-process",
    }
    (output / "vehicle_timing_environment.json").write_text(
        json.dumps(environment, indent=2) + "\n", encoding="utf-8"
    )
    return {"raw_rows": len(raw), "summary_rows": len(summary), "output": str(output)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--a-root", type=Path, required=True)
    parser.add_argument("--b-root", type=Path, required=True)
    parser.add_argument("--d-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.config, args.a_root, args.b_root, args.d_root, args.output), indent=2))


if __name__ == "__main__":
    main()
