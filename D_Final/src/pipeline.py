"""One evaluation step: reference contour + reconstructed curve -> metric row.

Ordering is part of the contract: the incoming curve is resolved to ORIGINAL PIXEL
coordinates **before** anything is measured or validated, because A's reference contour,
``mask_ext`` and image size are all pixel-space objects.


Shared by the pilot experiment, the stability check and the B/E integration path, so a
number produced by any of them is produced by exactly the same code.
"""
from __future__ import annotations

import time

import numpy as np

try:
    from .curve_validation import validate_curve
    from .data_loader import (bbox_of, denormalize, strip_duplicate_endpoint)
    from .metrics import calculate_iou, symmetric_contour_distance
    from .rasterization import rasterize_curve
except ImportError:
    from curve_validation import validate_curve
    from data_loader import bbox_of, denormalize, strip_duplicate_endpoint
    from metrics import calculate_iou, symmetric_contour_distance
    from rasterization import rasterize_curve

DEFAULT_Q = 4096
DEFAULT_R = 2048
COORD_PIXEL = "pixel"
COORD_NORMALIZED = "normalized"

NA_FIELDS = ("distance_px", "distance_normalized", "max_deviation_px", "iou",
             "raster_area", "mean_ref_to_pred_px", "mean_pred_to_ref_px")

__all__ = ["evaluate_reconstruction", "resolve_to_pixel", "DEFAULT_Q", "DEFAULT_R"]


def resolve_to_pixel(curve_xy, coordinate_system: str, transform: dict) -> np.ndarray:
    """Move a reconstructed curve into ORIGINAL IMAGE PIXEL coordinates.

    ``coordinate_system`` is mandatory (``'pixel'`` or ``'normalized'``): module D never
    infers it. Normalised curves are inverted with the sample's full-precision
    ``transform.json`` values, x = x_norm * D + x_c, y = y_norm * D + y_c.
    """
    curve = np.asarray(curve_xy, dtype=np.float64)
    cs = str(coordinate_system).strip().lower()
    if cs in (COORD_PIXEL, "pix", "image", "px"):
        return curve
    if cs in (COORD_NORMALIZED, "norm", "normalized"):
        return denormalize(curve, transform)
    raise ValueError(
        f"unknown coordinate_system '{coordinate_system}'. Expected 'pixel' or "
        "'normalized' — module D does not guess the space of an incoming curve.")


def evaluate_reconstruction(sample, curve_xy, method: str, m: int,
                            q: int | None = None, R: int = DEFAULT_R,
                            coordinate_system: str = COORD_PIXEL,
                            validate_kw: dict | None = None) -> dict:
    """Distance + IoU + reliability flags for one reconstruction of one sample.

    Pipeline order: structure check -> ``resolve_to_pixel`` -> ``validate_curve`` ->
    symmetric contour distance -> rasterise -> IoU. Distance, IoU and every validation
    diagnostic are therefore computed on the *same* pixel-space curve, so a producer that
    declares ``coordinate_system='normalized'`` gets identical numbers to one that sends
    the same geometry in pixel coordinates.
    

    Returns a flat dict ready for CSV. If a metric is not computable it is recorded as
    ``None`` (written as an empty cell / ``NA``) together with ``failure_reason``;
    nothing is silently dropped.
    """
    t0 = time.perf_counter()
    curve = np.asarray(curve_xy, dtype=np.float64)
    if q is None:
        q = int(curve.shape[0]) if curve.ndim == 2 else None
    row = {
        "sample_id": sample.sample_id, "method": method, "m": int(m),
        "q": int(q) if q is not None else None, "R": int(R),
        "n_curve_points": int(curve.shape[0]) if curve.ndim == 2 else None,
        "coordinate_system": coordinate_system, "evaluated_in": COORD_PIXEL,
    }
    row.update({k: None for k in NA_FIELDS})

    # ---- 1. structure, then coordinates, then geometry --------------------- #
    # Reliability checks and metrics are only meaningful in ONE space, and A's
    # reference contour, mask_ext and image size are all pixel-space. Resolving first
    # therefore is not cosmetic: validating a normalised curve against a pixel-space
    # reference compares areas, bounding boxes and deviations that differ by D^2 and D
    # and reports bogus warnings.
    if curve.ndim != 2 or curve.shape[1] != 2:
        row["validity_status"] = "invalid"
        row["failure_reason"] = f"curve_xy must be (q, 2), got {curve.shape}"
        row["reliability_warning"] = True
        row["metrics_status"] = "NA"
        return row

    try:
        pix = resolve_to_pixel(curve, coordinate_system, sample.transform)
    except Exception as exc:
        row["validity_status"] = "invalid"
        row["failure_reason"] = f"coordinate_resolution_failed: {type(exc).__name__}: {exc}"
        row["reliability_warning"] = True
        row["metrics_status"] = "NA"
        return row
    row["evaluated_in"] = COORD_PIXEL     # every number below is in pixel space

    if not np.isfinite(pix).all():
        nbad = int(np.count_nonzero(~np.isfinite(pix)))
        row["validity_status"] = "invalid"
        row["failure_reason"] = f"non_finite_coordinates:{nbad}"
        row["reliability_warning"] = True
        row["metrics_status"] = "NA"
        return row

    # ---- 2. reliability validation, in pixel space -------------------------- #
    v = validate_curve(pix, image_shape=sample.image_shape,
                       reference_curve=sample.contour, D=sample.D,
                       **(validate_kw or {}))
    row.update({f"val_{k}": val for k, val in v.to_row().items()})
    row["validity_status"] = v.status
    row["self_intersection"] = v.self_intersection
    row["out_of_bounds"] = v.out_of_bounds
    row["reliability_warning"] = v.reliability_warning
    row["warnings"] = v.warnings
    row["failure_reason"] = v.failure_reason

    ok = False
    if v.distance_computable:
        try:
            d = symmetric_contour_distance(sample.contour, pix, D=sample.D, R=R)
            row["distance_px"] = d["distance_px"]
            row["distance_normalized"] = d["distance_normalized"]
            row["max_deviation_px"] = d["max_deviation_px"]
            row["mean_ref_to_pred_px"] = d["mean_ref_to_pred_px"]
            row["mean_pred_to_ref_px"] = d["mean_pred_to_ref_px"]
            ok = True
        except Exception as exc:
            row["failure_reason"] = row["failure_reason"] or f"distance_failed: {exc}"
    else:
        row["failure_reason"] = row["failure_reason"] or "distance_not_computable"

    if v.iou_computable:
        try:
            mask = rasterize_curve(pix, sample.image_shape)
            row["iou"] = calculate_iou(sample.mask_ext, mask)
            row["raster_area"] = int(mask.sum())
            row["reference_area"] = int(sample.mask_ext.sum())
            ok = True
        except Exception as exc:
            row["failure_reason"] = row["failure_reason"] or f"rasterize_failed: {exc}"
    else:
        row["failure_reason"] = row["failure_reason"] or "iou_not_computable"

    row["metrics_status"] = "ok" if ok else "NA"
    row["eval_time_s"] = time.perf_counter() - t0
    row["_curve_pixel"] = pix          # caller pops it; not part of the CSV row
    return row
