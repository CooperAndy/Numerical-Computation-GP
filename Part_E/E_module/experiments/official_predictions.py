"""Generate all official B/E vehicle predictions from A's frozen reference_v2."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from src.adapters import (
    METHOD_B,
    METHOD_E,
    load_b_api,
    reconstruct_b,
    reconstruct_e,
    save_prediction,
)


def included_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [row for row in csv.DictReader(stream) if row["include_status"] == "included"]


def generate(a_root: Path, b_root: Path, output: Path, m_values, q: int) -> dict:
    references = included_rows(a_root / "reference_v2" / "manifest.csv")
    if len(references) != 20:
        raise ValueError(f"official run requires exactly 20 included samples, found {len(references)}")
    b_api = load_b_api(b_root)
    node_dir = a_root / "reference_v2" / "nodes"
    records = []
    for row in references:
        sample_id = row["sample_id"]
        key = Path(row["contour_path"]).stem.removesuffix("_contour")
        transform = json.loads((node_dir / f"{key}_transform.json").read_text(encoding="utf-8"))
        centre = np.array([transform["x_c"], transform["y_c"]], dtype=np.float64)
        diagonal = float(transform["D"])
        for m in m_values:
            t = np.load(node_dir / f"{key}_nodes_t_m{m}.npy", allow_pickle=False)
            pixel_nodes = np.load(node_dir / f"{key}_nodes_xy_m{m}.npy", allow_pickle=False)
            normalized_nodes = (pixel_nodes - centre) / diagonal
            b_curve = reconstruct_b(normalized_nodes, t, q, b_api) * diagonal + centre
            e_curve = reconstruct_e(normalized_nodes, t, q) * diagonal + centre
            for method, curve in ((METHOD_B, b_curve), (METHOD_E, e_curve)):
                npy, side = save_prediction(
                    output,
                    sample_id=sample_id,
                    method=method,
                    m=m,
                    curve_xy=curve,
                    q=q,
                    notes="normalized fit, converted back to original image pixels",
                )
                records.append({"sample_id": sample_id, "method": method, "m": m,
                                "npy": npy.name, "json": side.name})
    summary = {
        "sample_count": len(references),
        "m_values": list(m_values),
        "method_count": 2,
        "case_count": len(records),
        "q": int(q),
        "methods": [METHOD_B, METHOD_E],
        "records": records,
    }
    (output / "generation_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a-root", type=Path, required=True)
    parser.add_argument("--b-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--m-values", default="16,32,64,128,256")
    parser.add_argument("--q", type=int, default=4096)
    args = parser.parse_args(argv)
    m_values = tuple(int(value) for value in args.m_values.split(","))
    summary = generate(args.a_root, args.b_root, args.output, m_values, args.q)
    print(f"generated {summary['case_count']} official predictions in {args.output}")


if __name__ == "__main__":
    main()
