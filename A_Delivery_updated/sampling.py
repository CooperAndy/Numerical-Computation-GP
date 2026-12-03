"""Equal-arc-length sampling and reversible contour normalization."""

from __future__ import annotations

import numpy as np


def equal_arc_length_nodes(contour: np.ndarray, m: int) -> tuple[np.ndarray, np.ndarray]:
    """Return ``m`` samples on a closed polyline and parameters in ``[0, 1)``."""
    if m <= 0:
        raise ValueError("m must be positive")
    curve = np.asarray(contour, dtype=np.float64)
    if curve.ndim != 2 or curve.shape[1] != 2 or len(curve) < 3:
        raise ValueError("contour must have shape (N, 2) with N >= 3")
    if not np.array_equal(curve[0], curve[-1]):
        curve = np.vstack([curve, curve[0]])
    lengths = np.linalg.norm(np.diff(curve, axis=0), axis=1)
    keep = np.r_[True, lengths > 0]
    curve = curve[keep]
    lengths = np.linalg.norm(np.diff(curve, axis=0), axis=1)
    cumulative = np.r_[0.0, np.cumsum(lengths)]
    perimeter = float(cumulative[-1])
    if perimeter <= 0:
        raise ValueError("contour perimeter is zero")
    t = np.arange(m, dtype=np.float64) / float(m)
    targets = t * perimeter
    indices = np.searchsorted(cumulative, targets, side="right") - 1
    indices = np.clip(indices, 0, len(lengths) - 1)
    local = (targets - cumulative[indices]) / lengths[indices]
    xy = curve[indices] + local[:, None] * (curve[indices + 1] - curve[indices])
    return xy, t


def transform_from_contour(contour: np.ndarray, width: int, height: int) -> dict:
    """Build the existing bbox-centre/diagonal transform used by reference_v2."""
    curve = np.asarray(contour, dtype=np.float64)
    x0, y0 = curve.min(axis=0)
    x1, y1 = curve.max(axis=0)
    return {
        "x_c": float((x0 + x1) / 2.0),
        "y_c": float((y0 + y1) / 2.0),
        "D": float(np.hypot(x1 - x0, y1 - y0)),
        "width": int(width),
        "height": int(height),
        "bbox": [float(x0), float(y0), float(x1), float(y1)],
        "note": "normalize: (x - x_c)/D , (y - y_c)/D ; inverse: x*D + x_c",
    }


def normalize_xy(xy: np.ndarray, transform: dict) -> np.ndarray:
    centre = np.asarray([transform["x_c"], transform["y_c"]], dtype=np.float64)
    return (np.asarray(xy, dtype=np.float64) - centre) / float(transform["D"])


def inverse_xy(xy_normalized: np.ndarray, transform: dict) -> np.ndarray:
    centre = np.asarray([transform["x_c"], transform["y_c"]], dtype=np.float64)
    return np.asarray(xy_normalized, dtype=np.float64) * float(transform["D"]) + centre
