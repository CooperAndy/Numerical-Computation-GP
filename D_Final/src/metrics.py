"""Evaluation metrics for module D: region overlap (IoU) and symmetric contour distance.

Conventions
-----------
* Contours are ``(..., 2)`` arrays of ``(x, y)`` in ORIGINAL IMAGE PIXEL coordinates
  (image y increases downward).
* A contour may be given closed (last point duplicates the first) or open; both are
  treated as the same closed loop and the duplicate endpoint never gets extra weight.
* Distances are computed in pixels and divided by the reference bounding-box diagonal
  ``D`` exactly once.
"""
from __future__ import annotations

import numpy as np

try:
    from .data_loader import strip_duplicate_endpoint
except ImportError:  # flat import
    from data_loader import strip_duplicate_endpoint

__all__ = [
    "calculate_iou", "iou_details",
    "point_to_segment_distance", "point_to_polyline_distance",
    "resample_closed_curve_arclength", "polyline_length",
    "symmetric_contour_distance",
]

DEFAULT_R = 2048
CHUNK_POINTS = 256


# --------------------------------------------------------------------------- #
# IoU
# --------------------------------------------------------------------------- #
def _as_boolean_mask(mask, name: str) -> np.ndarray:
    arr = np.asarray(mask)
    if arr.ndim != 2:
        raise ValueError(f"{name}: expected a 2-D mask, got shape {arr.shape}")
    if arr.dtype.kind == "f" and not np.isfinite(arr).all():
        raise ValueError(f"{name}: mask contains NaN/inf values")
    return arr != 0


def iou_details(reference_mask, predicted_mask) -> dict:
    """Pixel intersection / union plus the raw counts (useful for reporting).

    Both-empty is defined as a perfect match (IoU = 1.0): the two predictions agree
    exactly on every pixel. Exactly one empty mask gives IoU = 0.0.
    """
    a = _as_boolean_mask(reference_mask, "reference_mask")
    b = _as_boolean_mask(predicted_mask, "predicted_mask")
    if a.shape != b.shape:
        raise ValueError(
            f"mask shapes differ: reference_mask {a.shape} vs predicted_mask {b.shape}. "
            "IoU is pixelwise and requires identical dimensions — do NOT resize; "
            "rasterise the reconstruction at the original image size.")
    inter = int(np.count_nonzero(a & b))
    union = int(np.count_nonzero(a | b))
    if union == 0:
        return {"iou": 1.0, "intersection": 0, "union": 0,
                "reference_area": 0, "predicted_area": 0, "both_empty": True}
    return {"iou": inter / union, "intersection": inter, "union": union,
            "reference_area": int(np.count_nonzero(a)),
            "predicted_area": int(np.count_nonzero(b)),
            "both_empty": False}


def calculate_iou(reference_mask, predicted_mask) -> float:
    """IoU = |A ∩ B| / |A ∪ B| over pixels. Returns a float in [0, 1]."""
    return iou_details(reference_mask, predicted_mask)["iou"]


# --------------------------------------------------------------------------- #
# point-to-polyline geometry
# --------------------------------------------------------------------------- #
def point_to_segment_distance(points, seg_a, seg_b) -> np.ndarray:
    """Exact perpendicular/endpoint distances from P points to S segments.

    ``points`` (P, 2); ``seg_a``/``seg_b`` (S, 2) or broadcastable. Returns (P, S).
    Zero-length segments collapse to the point distance (no NaN, no divide-by-zero).
    """
    p = np.atleast_2d(np.asarray(points, dtype=np.float64))
    a = np.atleast_2d(np.asarray(seg_a, dtype=np.float64))
    b = np.atleast_2d(np.asarray(seg_b, dtype=np.float64))
    if a.shape == (1, 2) and b.shape[0] > 1:
        a = np.broadcast_to(a, b.shape)
    if b.shape == (1, 2) and a.shape[0] > 1:
        b = np.broadcast_to(b, a.shape)
    if a.shape != b.shape:
        raise ValueError(f"segment arrays differ: {a.shape} vs {b.shape}")

    v = b - a                                   # (S, 2)
    len2 = np.einsum("ij,ij->i", v, v)          # (S,)
    w = p[:, None, :] - a[None, :, :]           # (P, S, 2)
    # t = clamp(<w,v>/|v|^2, 0, 1); guard degenerate segments by using denom 1 -> t=0 -> proj=a
    safe = np.where(len2 > 0.0, len2, 1.0)
    t = np.clip(np.einsum("psj,sj->ps", w, v) / safe, 0.0, 1.0)
    dx = w[..., 0] - t * v[None, :, 0]
    dy = w[..., 1] - t * v[None, :, 1]
    return np.sqrt(dx * dx + dy * dy)


def polyline_segments(curve: np.ndarray, closed: bool = True):
    """Segment endpoints of a loop. ``curve`` must NOT duplicate its endpoint here."""
    c = np.asarray(curve, dtype=np.float64)
    if c.ndim != 2 or c.shape[1] != 2:
        raise ValueError(f"expected (K, 2) polyline, got {c.shape}")
    if c.shape[0] < 2:
        raise ValueError(f"polyline needs >= 2 points, got {c.shape[0]}")
    a = c
    b = np.roll(c, -1, axis=0)
    if not closed:
        a, b = c[:-1], c[1:]
    return a, b


def point_to_polyline_distance(points, polyline, closed: bool = True,
                               chunk: int = CHUNK_POINTS) -> np.ndarray:
    """Distance from each point to the closest segment of a (closed) polyline.

    Returns (P,) exact segment distances — nearest-vertex distance would overestimate.
    Work is chunked over points so memory stays ~ chunk x K floats.
    """
    pts = np.atleast_2d(np.asarray(points, dtype=np.float64))
    poly = strip_duplicate_endpoint(np.asarray(polyline, dtype=np.float64))
    a, b = polyline_segments(poly, closed=closed)
    out = np.empty(pts.shape[0], dtype=np.float64)
    for lo in range(0, pts.shape[0], chunk):
        hi = min(lo + chunk, pts.shape[0])
        out[lo:hi] = point_to_segment_distance(pts[lo:hi], a, b).min(axis=1)
    return out


# --------------------------------------------------------------------------- #
# arc-length resampling
# --------------------------------------------------------------------------- #
def polyline_length(curve: np.ndarray, closed: bool = True) -> float:
    c = strip_duplicate_endpoint(np.asarray(curve, dtype=np.float64))
    d = np.diff(np.vstack([c, c[:1]]) if closed else c, axis=0)
    return float(np.sqrt((d * d).sum(axis=1)).sum())


def cumulative_arclength(curve: np.ndarray, closed: bool = True):
    c = strip_duplicate_endpoint(np.asarray(curve, dtype=np.float64))
    seq = np.vstack([c, c[:1]]) if closed else c
    seg = np.sqrt((np.diff(seq, axis=0) ** 2).sum(axis=1))
    s = np.concatenate([[0.0], np.cumsum(seg)])
    return s


def resample_closed_curve_arclength(curve, num_points: int = DEFAULT_R,
                                    close: bool = False) -> np.ndarray:
    """R equally spaced BY ARC LENGTH points on a closed curve.

    Uniform *parameter* sampling is deliberately not used: node parameters ``t`` are
    only proportional to arc length, and reconstruction output is non-uniformly spaced,
    so arc-length evaluation points are what makes the metric grid-independent.
    The evaluation points span [0, L) — the seam is included, the duplicate endpoint is not.
    """
    if num_points < 2:
        raise ValueError(f"num_points must be >= 2, got {num_points}")
    c = strip_duplicate_endpoint(np.asarray(curve, dtype=np.float64))
    if not np.isfinite(c).all():
        raise ValueError("cannot resample: curve contains NaN/inf coordinates")
    s = cumulative_arclength(c, closed=True)
    total = float(s[-1])
    if total <= 0.0:                      # fully degenerate curve
        out = np.repeat(c[:1], num_points, axis=0)
        return np.vstack([out, out[:1]]) if close else out
    targets = np.linspace(0.0, total, num_points, endpoint=False)
    # s already terminates at `total`; the closed copy of c has the same N+1 length
    s_full = s
    c_full = np.vstack([c, c[:1]])
    assert s_full.shape[0] == c_full.shape[0]
    xs = np.interp(targets, s_full, c_full[:, 0])
    ys = np.interp(targets, s_full, c_full[:, 1])
    out = np.column_stack([xs, ys])
    return np.vstack([out, out[:1]]) if close else out


# --------------------------------------------------------------------------- #
# symmetric contour distance
# --------------------------------------------------------------------------- #
def symmetric_contour_distance(reference_curve, predicted_curve, D: float,
                               R: int = DEFAULT_R, chunk: int = CHUNK_POINTS,
                               return_points: bool = False) -> dict:
    """Mean symmetric contour error, normalised by the reference bbox diagonal.

        E_sym = 1/(2D) * [ mean_{p in Gamma} d(p, Gamma_hat)
                         + mean_{q in Gamma_hat} d(q, Gamma) ]

    Both evaluation clouds have R arc-length-spaced points; each distance is an exact
    point-to-segment distance against the other loop's polyline (closing segment
    included). Pixel means are divided by D exactly once.
    """
    D = float(D)
    if not np.isfinite(D) or D <= 0.0:
        raise ValueError(f"normalising diagonal D must be positive and finite, got {D}")
    ref = resample_closed_curve_arclength(reference_curve, R)
    pred = resample_closed_curve_arclength(predicted_curve, R)
    d_ref2pred = point_to_polyline_distance(ref, pred, closed=True, chunk=chunk)
    d_pred2ref = point_to_polyline_distance(pred, ref, closed=True, chunk=chunk)
    m1, m2 = float(d_ref2pred.mean()), float(d_pred2ref.mean())
    mean_px = 0.5 * (m1 + m2)
    res = {
        "distance_px": mean_px,
        "distance_normalized": mean_px / D,
        "mean_ref_to_pred_px": m1,
        "mean_pred_to_ref_px": m2,
        "max_ref_to_pred_px": float(d_ref2pred.max()),
        "max_pred_to_ref_px": float(d_pred2ref.max()),
        "max_deviation_px": float(max(d_ref2pred.max(), d_pred2ref.max())),
        "R": int(R), "D": D,
    }
    if return_points:
        res["eval_ref"] = ref
        res["eval_pred"] = pred
        res["d_ref_to_pred"] = d_ref2pred
        res["d_pred_to_ref"] = d_pred2ref
    return res
