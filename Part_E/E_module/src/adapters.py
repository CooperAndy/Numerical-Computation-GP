"""Adapters and on-disk exchange helpers for official B/E predictions."""

from __future__ import annotations

import importlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

from .baseline import reconstruct_periodic_linear

METHOD_B = "B_Periodic_Cubic_Spline"
METHOD_E = "E_Periodic_Linear"


def load_b_api(b_root: str | Path):
    """Load B's untouched src package under an isolated package name."""
    src_dir = Path(b_root).resolve() / "src"
    init_file = src_dir / "__init__.py"
    spline_file = src_dir / "periodic_spline.py"
    linear_file = src_dir / "linear_system.py"
    if not (init_file.is_file() and spline_file.is_file() and linear_file.is_file()):
        raise FileNotFoundError(f"B root does not contain the expected src files: {b_root}")
    package_name = "_official_member_b_src"
    if package_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            package_name, init_file, submodule_search_locations=[str(src_dir)]
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load B package from {src_dir}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[package_name] = module
        spec.loader.exec_module(module)
    return importlib.import_module(f"{package_name}.periodic_spline")


def load_d_api(d_root: str | Path):
    """Load D's data loader and evaluation pipeline without editing D's package."""
    src_dir = Path(d_root).resolve() / "src"
    init_file = src_dir / "__init__.py"
    required = ("data_loader.py", "pipeline.py", "metrics.py", "rasterization.py")
    if not init_file.is_file() or any(not (src_dir / name).is_file() for name in required):
        raise FileNotFoundError(f"D root does not contain the expected src files: {d_root}")
    package_name = "_official_member_d_src"
    if package_name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            package_name, init_file, submodule_search_locations=[str(src_dir)]
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load D package from {src_dir}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[package_name] = module
        spec.loader.exec_module(module)
    data_loader = importlib.import_module(f"{package_name}.data_loader")
    pipeline = importlib.import_module(f"{package_name}.pipeline")
    return data_loader, pipeline


def reconstruct_b(nodes_xy, nodes_t, q: int, b_api) -> np.ndarray:
    spline = b_api.fit_periodic_spline(nodes_t, nodes_xy)
    query = np.arange(int(q), dtype=np.float64) / float(q)
    curve = np.asarray(spline.evaluate(query), dtype=np.float64)
    if curve.shape != (int(q), 2):
        raise ValueError(f"B produced {curve.shape}, expected {(int(q), 2)}")
    return curve


def reconstruct_e(nodes_xy, nodes_t, q: int) -> np.ndarray:
    return reconstruct_periodic_linear(nodes_xy, nodes_t, q)


def save_prediction(
    output_dir: str | Path,
    *,
    sample_id: str,
    method: str,
    m: int,
    curve_xy,
    q: int,
    notes: str = "",
) -> tuple[Path, Path]:
    """Save a curve and the exact sidecar fields required by module D."""
    curve = np.asarray(curve_xy, dtype=np.float64)
    if curve.shape != (int(q), 2) or not np.all(np.isfinite(curve)):
        raise ValueError("curve must be finite float64 with shape (q, 2)")
    if np.array_equal(curve[0], curve[-1]):
        raise ValueError("official output must not duplicate the periodic endpoint")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{sample_id}__{method}__m{int(m)}"
    npy = out / f"{stem}.npy"
    sidecar = out / f"{stem}.json"
    np.save(npy, curve, allow_pickle=False)
    metadata = {
        "sample_id": sample_id,
        "method": method,
        "m": int(m),
        "q": int(q),
        "coordinate_system": "pixel",
        "status": "ok",
        "notes": notes,
        "dtype": "float64",
        "shape": [int(q), 2],
        "endpoint_duplicated": False,
    }
    sidecar.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return npy, sidecar
