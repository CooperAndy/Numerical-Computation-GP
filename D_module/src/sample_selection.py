"""Objective, data-driven selection of representative vehicles (stability check).

The rule is published here so the three vehicles used by the stability experiment are
reproducible and are not chosen by eye.
"""
from __future__ import annotations

import numpy as np

try:
    from .data_loader import strip_duplicate_endpoint
    from .metrics import polyline_length
except ImportError:
    from data_loader import strip_duplicate_endpoint
    from metrics import polyline_length

__all__ = ["complexity_metrics", "select_representative_samples"]


def complexity_metrics(sample) -> dict:
    """Geometric complexity of a reference contour, in original pixel coordinates."""
    c = strip_duplicate_endpoint(sample.contour)
    seg = np.diff(np.vstack([c, c[:1]]), axis=0)
    ang = np.arctan2(seg[:, 1], seg[:, 0])
    turn = np.angle(np.exp(1j * (np.roll(ang, -1) - ang)))       # signed turn per vertex
    x0, y0, x1, y1 = c.min(0)[0], c.min(0)[1], c.max(0)[0], c.max(0)[1]
    h = max(y1 - y0, 1e-9)
    per = polyline_length(c)
    D = sample.D
    # "undercarriage" = lower 30% of the silhouette (image y grows downward), where the
    # wheel arches / sill produce sharp concave corners.
    lower = c[:, 1] > (y0 + 0.70 * h)
    return {
        "n_vertices": int(c.shape[0]),
        "mean_edge_px": float(per / c.shape[0]),
        "corner_count_ge_30deg": int(np.count_nonzero(np.abs(turn) >= np.deg2rad(30))),
        "corner_density_per_100px": float(np.count_nonzero(np.abs(turn) >= np.deg2rad(30))
                                          / per * 100.0),
        "max_abs_turn_deg": float(np.rad2deg(np.abs(turn).max())),
        "lower_region_vertex_share": float(lower.mean()),
        "lower_region_corners": int(np.count_nonzero(np.abs(turn)[lower] >= np.deg2rad(30))),
        "concave_turn_sum_deg": float(np.rad2deg(np.abs(turn[turn > 0]).sum())),
        "circularity": float(4 * np.pi * int(sample.mask_ext.sum()) / (per * per)),
        "arc_length_steps_per_D": float(c.shape[0] / D),
    }


def select_representative_samples(samples, k: int = 3,
                                  weights: dict | None = None) -> list:
    """Rank by corner density + undercarriage corners + concavity, take the top ``k``.

    Sharp corners and wheel-arch concavities are exactly what limits a cubic spline's
    geometric accuracy and stresses the seam handling, so they are the informative cases
    for an evaluation-density check.
    """
    weights = weights or {"corner_density_per_100px": 1.0,
                          "lower_region_corners": 1.0,
                          "concave_turn_sum_deg": 0.5}
    scored = []
    for s in samples:
        cm = complexity_metrics(s)
        score = sum(w * cm[key] for key, w in weights.items())
        scored.append((score, s, cm))
    scored.sort(key=lambda t: -t[0])
    return [s for _, s, _ in scored[:k]]
