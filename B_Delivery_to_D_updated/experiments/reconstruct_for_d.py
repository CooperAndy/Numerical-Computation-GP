"""Reconstruct every included vehicle contour and regenerate the B-to-D checks.

Substantial AI assistance: OpenAI Codex helped develop this delivery script.
"""

import argparse
import csv
import json
import platform
from pathlib import Path

import numpy as np

from src.linear_system import lu_factor
from src.periodic_spline import (
    _evaluate_piece,
    assemble_periodic_system,
    fit_periodic_spline,
)


NODE_COUNTS = (16, 32, 64, 128, 256)
QUERY_COUNT = 4096
ROOT = Path(__file__).resolve().parents[1]


def read_manifest(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {row["sample_id"]: row for row in csv.DictReader(stream)
                if row["include_status"] == "included"}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def validate_fit(spline, knots, points):
    matrix, rhs, _, _ = assemble_periodic_system(knots, points)
    factors = lu_factor(matrix)
    lower = np.eye(knots.size) + np.tril(factors.packed, -1)
    upper = np.triu(factors.packed)
    matrix_norm = np.linalg.norm(matrix, np.inf)
    factor_error = np.linalg.norm(matrix[factors.permutation] - lower @ upper, np.inf)
    second = spline.second_derivatives
    residual = np.max(np.abs(matrix @ second - rhs), axis=0)
    scale = matrix_norm * np.max(np.abs(second), axis=0) + np.max(np.abs(rhs), axis=0)
    active = scale > 0
    eta = residual[active] / scale[active]
    node_error = np.max(np.linalg.norm(spline.evaluate(knots) - points, axis=1))
    if (factor_error > 1e-12 * matrix_norm or np.any(eta > 1e-12)
            or np.any(residual[~active] != 0) or node_error > 1e-10):
        raise ValueError("PA=LU, coefficient system, or interpolation check failed")

    all_joins, seam = [], []
    for order in range(3):
        left = _evaluate_piece(spline.coefficients, spline.widths, order)
        right = _evaluate_piece(np.roll(spline.coefficients, -1, axis=0), 0, order)
        difference = np.abs(left - right)
        allowed = 1e-10 if order == 0 else (
            1e-10 + 1e-8 * np.maximum(1, np.maximum(np.abs(left), np.abs(right)))
        )
        if not np.all(difference <= allowed):
            raise ValueError(f"C{order} continuity check failed")
        all_joins.append(float(difference.max()))
        seam.append(float(difference[-1].max()))

    return {
        "pa_minus_lu_inf": float(factor_error),
        "pa_minus_lu_relative_inf": float(factor_error / matrix_norm),
        "coefficient_residual_inf_xy": residual.tolist(),
        "backward_error_xy": [float(r / s) if s > 0 else None for r, s in zip(residual, scale)],
        "max_node_error_normalized": float(node_error),
        "all_joins_c0_c1_c2_max_component": all_joins,
        "seam_c0_c1_c2_max_component": seam,
        "status": "passed",
    }


def reconstruct_case(data, reference, sample, m, node_dir, curve_dir, query):
    stem = Path(reference["contour_path"]).name.removesuffix("_contour.npy")
    prefix = f"{stem}_nodes"
    t_name = f"{prefix}_t_m{m}.npy"
    xy_name = f"{prefix}_xy_m{m}.npy"
    t = np.load(node_dir / t_name, allow_pickle=False)
    xy = np.load(node_dir / xy_name, allow_pickle=False)
    if xy.shape != (m, 2) or not np.array_equal(t, np.arange(m) / m):
        raise ValueError("input nodes do not match the expected uniform t grid")
    transform_name = f"{stem}_transform.json"
    transform = json.loads((node_dir / transform_name).read_text(encoding="utf-8-sig"))
    center = np.array([transform["x_c"], transform["y_c"]])
    diagonal = float(transform["D"])
    if not np.isfinite(diagonal) or diagonal <= 0 or not np.all(np.isfinite(center)):
        raise ValueError("invalid normalization transform")

    points = (xy - center) / diagonal
    spline = fit_periodic_spline(t, points)
    checks = validate_fit(spline, t, points)
    curve = spline.evaluate(query) * diagonal + center
    if curve.shape != (QUERY_COUNT, 2) or not np.all(np.isfinite(curve)):
        raise ValueError("invalid reconstruction")

    name = f"{sample}_m{m}"
    np.save(curve_dir / f"{name}.npy", curve, allow_pickle=False)
    metadata = {
        "sample_id": sample,
        "vehicle_group_id": data["vehicle_group_id"],
        "method": "periodic_cubic_spline",
        "solver": spline.solver,
        "m": m,
        "q": QUERY_COUNT,
        "period": 1.0,
        "query_grid": {"start": 0.0, "stop": 1.0, "endpoint": False, "formula": "t_j = j / q"},
        "curve_file": f"{name}.npy",
        "shape": list(curve.shape),
        "dtype": str(curve.dtype),
        "coordinate_space": "original_image_pixels",
        "coordinate_order": ["x", "y"],
        "origin_and_axes": "top-left origin, x rightward, y downward",
        "close_last_to_first": True,
        "duplicate_endpoint": False,
        "transform": transform,
        "node_t_path_in_reference_v2": f"nodes/{t_name}",
        "node_xy_path_in_reference_v2": f"nodes/{xy_name}",
        "transform_path_in_reference_v2": f"nodes/{transform_name}",
        "source_image_path_in_a_delivery": data["image_path"],
        "reference_contour_path_in_reference_v2": reference["contour_path"],
        "reference_mask_path_in_reference_v2": reference["mask_ext_path"],
        "validation": checks,
    }
    write_json(curve_dir / f"{name}.json", metadata)
    return {"sample_id": sample, "m": m, "metadata": f"curves/{name}.json", **checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a-delivery", type=Path, default=ROOT / "A_Delivery")
    parser.add_argument("--output", type=Path, default=ROOT / "reproduced")
    args = parser.parse_args()
    reference_root = args.a_delivery / "reference_v2"
    samples = read_manifest(args.a_delivery / "manifest.csv")
    references = read_manifest(reference_root / "manifest.csv")
    if not samples or samples.keys() != references.keys():
        raise ValueError("A's two manifests must list the same included samples")
    curve_dir = args.output / "curves"
    curve_dir.mkdir(parents=True, exist_ok=True)
    query = np.arange(QUERY_COUNT, dtype=np.float64) / QUERY_COUNT
    cases = []
    for sample, data in samples.items():
        for m in NODE_COUNTS:
            try:
                case = reconstruct_case(
                    data, references[sample], sample, m, reference_root / "nodes", curve_dir, query
                )
            except (ValueError, OSError, FloatingPointError, np.linalg.LinAlgError) as error:
                raise RuntimeError(f"{sample}, m={m}: {error}") from error
            cases.append(case)
    write_json(args.output / "validation_summary.json", {
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
        "sample_count": len(samples),
        "node_counts": list(NODE_COUNTS),
        "case_count": len(cases),
        "query_count": QUERY_COUNT,
        "cases": cases,
    })
    print(f"{len(cases)} reconstructions and validation records written to {args.output}")


if __name__ == "__main__":
    main()
