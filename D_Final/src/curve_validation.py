"""Reliability checks for reconstructed curves (module D).

Nothing here discards a curve. A problematic curve is still measured whenever the metric
is computable; it is only flagged, so the pilot table can carry a reliability warning and
report a failure rate separately.

Conventions
-----------
* The vertex list is interpreted as a CLOSED loop: an open point list simply contributes a
  closing edge from its last point back to its first (so a duplicated final point and a
  non-duplicated one describe the same loop).
* Only a closing edge that is grossly out of proportion with the curve's own typical step
  length is treated as suspicious (that is what a genuinely broken seam looks like).
* Signed area uses the shoelace formula in image coordinates, where y grows DOWNWARD: a
  vertex list that runs counter-clockwise on screen therefore has negative signed area.
  Only |area| is used for decisions.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

try:
    from .data_loader import bbox_of, strip_duplicate_endpoint
    from .metrics import point_to_polyline_distance
except ImportError:
    from data_loader import bbox_of, strip_duplicate_endpoint
    from metrics import point_to_polyline_distance

try:
    from shapely.geometry import LineString, Point
    from shapely.strtree import STRtree
    _HAVE_SHAPELY = True
except ImportError:                                     # pragma: no cover
    _HAVE_SHAPELY = False

STATUS_VALID = "valid"
STATUS_WARN = "valid_with_warnings"
STATUS_INVALID = "invalid"

__all__ = ["CurveValidation", "validate_curve", "has_self_intersection",
           "self_intersection_info", "signed_area", "STATUS_VALID", "STATUS_WARN",
           "STATUS_INVALID"]


# --------------------------------------------------------------------------- #
# self-intersection
# --------------------------------------------------------------------------- #
def _segments_cross(p1, p2, p3, p4, eps=1e-12):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    if ((d1 > eps and d2 < -eps) or (d1 < -eps and d2 > eps)) and \
       ((d3 > eps and d4 < -eps) or (d3 < -eps and d4 > eps)):
        return "cross"
    def on_seg(a, b, c):
        return (min(a[0], b[0]) - eps <= c[0] <= max(a[0], b[0]) + eps and
                min(a[1], b[1]) - eps <= c[1] <= max(a[1], b[1]) + eps)
    if all(abs(d) <= eps for d in (d1, d2, d3, d4)):
        # fully collinear: overlapping runs (a Moore backtrack) rather than a crossing
        if (on_seg(p3, p4, p1) and on_seg(p3, p4, p2)) or \
           (on_seg(p1, p2, p3) and on_seg(p1, p2, p4)) or \
           any(on_seg(p3, p4, q) and on_seg(p1, p2, q) for q in (p1, p2, p3, p4)):
            return "overlap"
        return None
    for d, pt in ((d1, p1), (d2, p2), (d3, p3), (d4, p4)):
        if abs(d) <= eps and on_seg(p3, p4, pt) and on_seg(p1, p2, pt):
            return "touch"
    return None


def _self_intersection_grid(curve: np.ndarray) -> dict:
    """Shapely-free fallback: uniform grid over segments, only nearby pairs tested."""
    n = curve.shape[0]
    out = {"self_intersection": False, "n_crossings": 0, "n_tangencies": 0,
           "n_coincident_overlaps": 0, "detector": "grid"}
    if n < 4:
        return out
    # (a) repeated vertex (non-consecutive) = tangency, the Moore-tracing artefact case
    uniq, counts = np.unique(np.round(curve, 9), axis=0, return_counts=True)
    out["n_tangencies"] += int(np.count_nonzero(counts > 1))
    # (b) proper crossings, found through a uniform grid
    x0, y0, x1, y1 = bbox_of(curve)
    side = max(int(np.ceil(np.sqrt(n))), 4)
    cw = max((x1 - x0) / side, 1e-12)
    ch = max((y1 - y0) / side, 1e-12)
    a, b = curve, np.roll(curve, -1, axis=0)
    grid: dict[tuple[int, int], list[int]] = {}
    for i in range(n):
        cx0 = int(np.clip((a[i, 0] - x0) / cw, 0, side - 1))
        cy0 = int(np.clip((a[i, 1] - y0) / ch, 0, side - 1))
        cx1 = int(np.clip((b[i, 0] - x0) / cw, 0, side - 1))
        cy1 = int(np.clip((b[i, 1] - y0) / ch, 0, side - 1))
        for cx in range(min(cx0, cx1), max(cx0, cx1) + 1):
            for cy in range(min(cy0, cy1), max(cy0, cy1) + 1):
                grid.setdefault((cx, cy), []).append(i)
    pts = [tuple(p) for p in curve]
    seen = set()
    for (cx, cy), ids in grid.items():
        for i in ids:
            for j in ids:
                if j <= i:
                    continue
                diff = j - i
                if diff == 1 or (i == 0 and j == n - 1) or (i, j) in seen:
                    continue
                seen.add((i, j))
                kind = _segments_cross(pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n])
                if kind == "cross":
                    out["n_crossings"] += 1
                elif kind == "overlap":
                    out["n_coincident_overlaps"] += 1
                elif kind == "touch":
                    out["n_tangencies"] += 1
    out["self_intersection"] = bool(out["n_crossings"] or out["n_tangencies"]
                                    or out["n_coincident_overlaps"])
    return out


def self_intersection_info(curve: np.ndarray) -> dict:
    """Classify a closed loop: proper crossings vs shared-vertex tangencies.

    Shapely's ``is_simple`` treats both as non-simple; the counts are separated because a
    tangency (typical of pixel-level Moore tracing) leaves the enclosed region well
    defined, while a crossing does not.
    """
    curve = np.asarray(curve, dtype=np.float64)
    if curve.shape[0] < 4:
        return {"self_intersection": False, "n_crossings": 0, "n_tangencies": 0,
                "detector": "trivial"}
    if not _HAVE_SHAPELY:                                  # pragma: no cover
        return _self_intersection_grid(curve)
    ring = np.vstack([curve, curve[:1]])
    if LineString(ring).is_simple:
        return {"self_intersection": False, "n_crossings": 0, "n_tangencies": 0,
                "n_coincident_overlaps": 0, "detector": "shapely"}
    a, b = ring[:-1], ring[1:]
    seg = [LineString([a[i], b[i]]) for i in range(len(a))]
    tree = STRtree(seg)
    seen, cross, touch, overlap = set(), 0, 0, 0
    n = len(seg)
    for i in range(n):
        g = seg[i]
        for jj in tree.query(g):
            j = int(jj)
            if abs(i - j) <= 1 or {i, j} == {0, n - 1}:
                continue
            key = (min(i, j), max(i, j))
            if key in seen or not g.intersects(seg[j]):
                continue
            seen.add(key)
            it = g.intersection(seg[j])
            ends = {Point(g.coords[0]), Point(g.coords[1]),
                    Point(seg[j].coords[0]), Point(seg[j].coords[1])}
            if it.is_empty:
                continue
            if it.geom_type == "Point" and any(it.equals(e) for e in ends):
                touch += 1            # two visits to the same pixel corner
            elif it.length > 0:
                overlap += 1          # coincident run: same edge walked twice (backtrack)
            else:
                cross += 1            # genuine transverse crossing
    return {"self_intersection": bool(cross or touch or overlap), "n_crossings": cross,
            "n_tangencies": touch, "n_coincident_overlaps": overlap,
            "detector": "shapely"}


def has_self_intersection(curve: np.ndarray) -> bool:
    return bool(self_intersection_info(curve)["self_intersection"])


def degenerate_backtrack_spikes(curve: np.ndarray) -> list:
    """Find zero-area 'whiskers' left by 8-neighbour boundary tracing.

    A Moore tracer that steps onto a one-pixel protrusion walks out and then straight back,
    producing a directed edge ``(a -> b)`` whose reverse ``(b -> a)`` also occurs in the loop.
    Such a run encloses no area and cannot change the silhouette, but it

    * inflates the perimeter (and therefore every arc-length derived quantity), and
    * makes arc-length position ambiguous: two branches pass through identical points, so
      "the node at t" is well defined in space but not along the parameter.

    That is exactly the signature of a self-intersection flag with an unchanged
    rasterisation (IoU = 1.0 against ``mask_ext``), so it is reported as a tracing artefact
    rather than a geometry error.

    Returns one entry per retraced edge: its endpoints, length and index.
    """
    c = np.asarray(curve, dtype=np.float64)
    n = c.shape[0]
    if n < 3:
        return []
    key = {}
    for i in range(n):
        a, b = c[i], c[(i + 1) % n]
        if np.array_equal(a, b):
            continue                       # a duplicate point, reported by another check
        key.setdefault((a.tobytes(), b.tobytes()), []).append(i)
    out = []
    for i in range(n):
        a, b = c[i], c[(i + 1) % n]
        for j in key.get((b.tobytes(), a.tobytes()), []):
            # every occurrence of a directed edge's exact reverse is degenerate: a real
            # closed boundary never immediately doubles back over the same pixel edge.
            # report each unordered pair once (i < j) so lengths are not double counted.
            if j <= i:
                continue
            out.append({"index": i, "from": tuple(float(x) for x in a),
                        "to": tuple(float(x) for x in b),
                        "retraced_at_index": int(j),
                        "length_px": float(np.hypot(*(b - a)))})
    return out


def retraced_perimeter_px(curve: np.ndarray) -> float:
    """Extra perimeter the whisker adds: the edge is walked twice but bounds no area."""
    return float(2.0 * sum(sp["length_px"] for sp in degenerate_backtrack_spikes(curve)))


def signed_area(curve: np.ndarray) -> float:
    x, y = curve[:, 0], curve[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


# --------------------------------------------------------------------------- #
# main entry point
# --------------------------------------------------------------------------- #
@dataclass
class CurveValidation:
    status: str = STATUS_VALID
    valid: bool = True
    warnings: list = field(default_factory=list)
    failures: list = field(default_factory=list)
    self_intersection: bool | None = None
    n_crossings: int | None = None
    n_tangencies: int | None = None
    n_coincident_overlaps: int | None = None
    n_backtrack_spikes: int | None = None
    backtrack_spikes: list = field(default_factory=list)
    out_of_bounds: bool | None = None
    area: float | None = None
    signed_area: float | None = None
    bbox: tuple | None = None
    n_points: int | None = None
    explicit_duplicate_endpoint: bool | None = None
    closure_gap_px: float | None = None
    closing_edge_px: float | None = None
    closure_is_suspicious: bool = False
    n_duplicate_consecutive: int | None = None
    n_short_segments: int | None = None
    min_segment_px: float | None = None
    max_segment_px: float | None = None
    bbox_expansion_px: float | None = None
    max_deviation_px: float | None = None
    area_ratio: float | None = None
    failure_reason: str | None = None
    distance_computable: bool = True
    iou_computable: bool = True
    notes: list = field(default_factory=list)

    @property
    def metrics_computable(self) -> bool:
        return self.distance_computable and self.iou_computable

    @property
    def reliability_warning(self) -> bool:
        return bool(self.warnings) or not self.valid

    def to_row(self) -> dict:
        return {
            "validity_status": self.status,
            "self_intersection": self.self_intersection,
            "n_crossings": self.n_crossings,
            "n_tangencies": self.n_tangencies,
            "n_coincident_overlaps": self.n_coincident_overlaps,
            "n_backtrack_spikes": self.n_backtrack_spikes,
            "out_of_bounds": self.out_of_bounds,
            "area_px2": self.area,
            "signed_area_px2": self.signed_area,
            "bbox_xmin": None if self.bbox is None else self.bbox[0],
            "bbox_ymin": None if self.bbox is None else self.bbox[1],
            "bbox_xmax": None if self.bbox is None else self.bbox[2],
            "bbox_ymax": None if self.bbox is None else self.bbox[3],
            "closure_gap_px": self.closure_gap_px,
            "closing_edge_px": self.closing_edge_px,
            "closure_is_suspicious": self.closure_is_suspicious,
            "n_duplicate_consecutive": self.n_duplicate_consecutive,
            "n_short_segments": self.n_short_segments,
            "min_segment_px": self.min_segment_px,
            "bbox_expansion_px": self.bbox_expansion_px,
            "max_deviation_px": self.max_deviation_px,
            "area_ratio_vs_reference": self.area_ratio,
            "explicit_duplicate_endpoint": self.explicit_duplicate_endpoint,
            "reliability_warning": self.reliability_warning,
            "warnings": ";".join(self.warnings),
            "distance_computable": self.distance_computable,
            "iou_computable": self.iou_computable,
            "failure_reason": self.failure_reason,
        }


def validate_curve(curve_xy, image_shape=None, reference_curve=None, D=None,
                   nodes_xy=None, check_self_intersection: bool = True,
                   duplicate_tol: float = 1e-9, short_seg_tol: float = 1e-6,
                   closure_tol: float = 1e-9, closure_factor: float = 5.0,
                   oob_margin: float = 0.5, max_expansion_frac: float = 0.10,
                   max_deviation_frac: float = 0.10,
                   area_ratio_range=(0.60, 1.60)) -> CurveValidation:
    """Run every reliability check the available metadata allows.

    Returns a :class:`CurveValidation`. Geometric pathologies are described, never
    raised: the only exceptions are structurally unusable inputs (bad shape, < 3 points,
    non-finite coordinates), which are reported as ``status='invalid'`` with a
    ``failure_reason`` and ``distance_computable = iou_computable = False``.
    """
    v = CurveValidation()
    c = np.asarray(curve_xy, dtype=np.float64)
    if c.ndim != 2 or c.shape[1] != 2:
        v.status, v.valid = STATUS_INVALID, False
        v.distance_computable = v.iou_computable = False
        v.failure_reason = f"curve_xy must be (q, 2), got {c.shape}"
        v.warnings.append("bad_shape")
        return v
    v.n_points = int(c.shape[0])
    if c.shape[0] < 3:
        v.status, v.valid = STATUS_INVALID, False
        v.distance_computable = v.iou_computable = False
        v.failure_reason = f"curve has only {c.shape[0]} points (< 3)"
        v.warnings.append("too_few_points")
        return v
    if not np.isfinite(c).all():
        nbad = int(np.count_nonzero(~np.isfinite(c)))
        v.status, v.valid = STATUS_INVALID, False
        v.distance_computable = v.iou_computable = False
        v.warnings.append(f"non_finite_coordinates:{nbad}")
        v.failure_reason = f"{nbad} non-finite coordinate values"
        return v

    if D is None and reference_curve is not None:
        rc = strip_duplicate_endpoint(np.asarray(reference_curve, float))
        D = float(np.hypot(*np.ptp(rc, axis=0)))
    D = float(D) if D and np.isfinite(D) and D > 0 else float("nan")

    v.explicit_duplicate_endpoint = bool(c.shape[0] > 1
                                        and np.max(np.abs(c[0] - c[-1])) <= duplicate_tol)
    v.closure_gap_px = float(np.hypot(*(c[-1] - c[0])))
    open_c = strip_duplicate_endpoint(c)

    # ---- segment statistics ----------------------------------------------- #
    seg = np.diff(np.vstack([open_c, open_c[:1]]), axis=0)
    lengths = np.hypot(seg[:, 0], seg[:, 1])
    interior = lengths[:-1] if lengths.shape[0] > 1 else lengths
    median_step = float(np.median(interior)) if interior.size else float(lengths.max())
    v.closing_edge_px = float(lengths[-1])
    v.n_duplicate_consecutive = int(np.count_nonzero(lengths <= duplicate_tol))
    v.n_short_segments = int(np.count_nonzero(lengths <= short_seg_tol))
    v.min_segment_px = float(lengths.min())
    v.max_segment_px = float(lengths.max())
    if v.n_duplicate_consecutive:
        v.warnings.append(f"duplicate_consecutive_points:{v.n_duplicate_consecutive}")
    if v.n_short_segments > v.n_duplicate_consecutive:
        v.warnings.append(f"extremely_short_segments:{v.n_short_segments}")
    if v.n_short_segments == open_c.shape[0]:
        v.status, v.valid = STATUS_INVALID, False
        v.distance_computable = v.iou_computable = False
        v.failure_reason = "every segment is degenerate (zero-length curve)"
        return v

    # ---- closure ---------------------------------------------------------- #
    if v.closing_edge_px > max(closure_tol, closure_factor * median_step):
        v.closure_is_suspicious = True
        v.warnings.append(f"suspicious_closure_edge_{v.closing_edge_px:.4g}px")

    # ---- area ------------------------------------------------------------- #
    v.signed_area = signed_area(open_c)
    v.area = abs(v.signed_area)

    # ---- self-intersection ------------------------------------------------ #
    if check_self_intersection:
        try:
            info = self_intersection_info(open_c)
            v.self_intersection = info["self_intersection"]
            v.n_crossings = info["n_crossings"]
            v.n_tangencies = info["n_tangencies"]
            v.n_coincident_overlaps = info.get("n_coincident_overlaps", 0)
            v.notes.append(f"detector={info['detector']}")
        except Exception as exc:                     # a checker must never kill a run
            v.self_intersection = None
            v.warnings.append(f"self_intersection_check_failed:{type(exc).__name__}")
        if v.self_intersection:
            if v.n_crossings:
                v.warnings.append(f"self_crossing({v.n_crossings})")
            if v.n_coincident_overlaps:
                v.warnings.append(f"coincident_edge_overlap({v.n_coincident_overlaps})")
            if v.n_tangencies:
                v.warnings.append(f"self_tangency({v.n_tangencies})")

    # ---- Moore backtrack whiskers (zero-area, but they break arc-length uniqueness) --
    v.backtrack_spikes = degenerate_backtrack_spikes(open_c)
    v.n_backtrack_spikes = len(v.backtrack_spikes)
    if v.n_backtrack_spikes:
        px = sum(sp["length_px"] for sp in v.backtrack_spikes)
        v.warnings.append(f"tracing_backtrack({v.n_backtrack_spikes}_edges,_{2 * px:.2f}px)"
                          )

    if v.area <= 1e-9:
        # a collapsed signed area makes a filled region meaningless; the contour
        # distance is still well defined, so only IoU becomes NA
        v.warnings.append("zero_area_polygon")
        v.iou_computable = False

    # ---- bbox, bounds, expansion, deviation ------------------------------- #
    v.bbox = bbox_of(open_c)
    if image_shape is not None:
        h, w = int(image_shape[0]), int(image_shape[1])
        x0, y0, x1, y1 = v.bbox
        v.out_of_bounds = bool(x0 < -oob_margin or y0 < -oob_margin
                               or x1 > w - 1 + oob_margin or y1 > h - 1 + oob_margin)
        if v.out_of_bounds:
            v.warnings.append(f"out_of_image_bounds:x[{x0:.1f},{x1:.1f}]"
                              f"_y[{y0:.1f},{y1:.1f}]_img{w}x{h}")
    else:
        v.out_of_bounds = None

    ref_for_shape = reference_curve if reference_curve is not None else nodes_xy
    if ref_for_shape is not None:
        r = strip_duplicate_endpoint(np.asarray(ref_for_shape, dtype=np.float64))
        rb = bbox_of(r)
        x0, y0, x1, y1 = v.bbox
        v.bbox_expansion_px = float(max(0.0, max(rb[0] - x0, rb[1] - y0,
                                                 x1 - rb[2], y1 - rb[3])))
        if np.isfinite(D) and v.bbox_expansion_px > max_expansion_frac * D:
            v.warnings.append(f"bbox_expansion_{v.bbox_expansion_px:.2f}px")
        ra = abs(signed_area(r))
        if ra > 1e-9:
            v.area_ratio = v.area / ra
            if not (area_ratio_range[0] <= v.area_ratio <= area_ratio_range[1]):
                v.warnings.append(f"area_ratio_{v.area_ratio:.3f}")
        if reference_curve is not None and np.isfinite(D):
            sub = open_c[:: max(1, open_c.shape[0] // 512)]
            v.max_deviation_px = float(point_to_polyline_distance(sub, r, closed=True).max())
            if v.max_deviation_px > max_deviation_frac * D:
                v.warnings.append(f"spline_overshoot_suspected_{v.max_deviation_px:.2f}px")

    # ---- status ----------------------------------------------------------- #
    if v.closure_is_suspicious:
        # a broken seam means the loop is not the intended one, so the metrics of such a
        # curve are kept but the row is marked unreliable (warning), never dropped
        v.notes.append("metrics_of_suspicious_closure_are_flagged_unreliable")
    if not v.warnings:
        v.status, v.valid = STATUS_VALID, True
        v.failure_reason = None
    elif v.distance_computable:
        v.status, v.valid = STATUS_WARN, True
        v.failure_reason = None if v.iou_computable else "area_degenerate_iou_not_meaningful"
    else:
        v.status, v.valid = STATUS_INVALID, False
        v.failure_reason = v.failure_reason or "not_measurable"
    return v
