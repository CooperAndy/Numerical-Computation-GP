"""Evaluate all official B/E prediction files through member D's unchanged pipeline."""

from __future__ import annotations

import argparse
import csv
import importlib
import json
import sys
from pathlib import Path


def load_d_modules(d_root: Path):
    src = str((d_root / "src").resolve())
    if src not in sys.path:
        sys.path.insert(0, src)
    return importlib.import_module("data_loader"), importlib.import_module("integration")


def evaluate(d_root: Path, reference_root: Path, predictions: Path, output: Path, R: int):
    data_loader, integration = load_d_modules(d_root)
    dataset = data_loader.Dataset(reference_root)
    if len(dataset) != 20 or dataset.errors:
        raise ValueError(f"expected 20 valid samples; loaded={len(dataset)}, errors={dataset.errors}")
    records = integration.load_prediction_dir(predictions)
    if len(records) != 200:
        raise ValueError(f"expected 200 official predictions, found {len(records)}")
    rows = []
    for record in records:
        evaluated = record.evaluate(dataset, R=R)
        # D exposes an internal pixel-curve array for in-process plotting. Geometry is
        # already preserved in the prediction .npy files, so it does not belong in CSV.
        rows.append({key: value for key, value in evaluated.items()
                     if not key.startswith("_")})
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    output.mkdir(parents=True, exist_ok=True)
    with (output / "vehicle_raw.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    methods = sorted({row["method"] for row in rows})
    summary = {
        "sample_count": len({row["sample_id"] for row in rows}),
        "case_count": len(rows),
        "methods": methods,
        "m_values": sorted({int(row["m"]) for row in rows}),
        "q_values": sorted({int(row["q"]) for row in rows}),
        "R": int(R),
        "validity_counts": {
            status: sum(row.get("validity_status") == status for row in rows)
            for status in sorted({row.get("validity_status") for row in rows})
        },
        "metrics_na_count": sum(row.get("metrics_status") == "NA" for row in rows),
    }
    (output / "evaluation_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--d-root", type=Path, required=True)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--R", type=int, default=2048)
    args = parser.parse_args(argv)
    summary = evaluate(
        args.d_root, args.reference_root, args.predictions, args.output, args.R
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
