"""Curve -> filled binary mask, using ONE rounding convention for every method.

Pixel convention (documented, fixed, applied identically to the reference contour and
to both reconstruction families):

* a curve vertex ``(x, y)`` in pixel coordinates is mapped to pixel index
  ``(round-half-even(x), round-half-even(y))`` via ``np.rint``;
* the closed polygon is scan-line filled with PIL, which is NOT anti-aliased on an
  ``L``/``1`` mode image, so output is strictly {0, 255} (or boolean). PIL's fill is
  boundary-INCLUSIVE on both ends, so an axis-aligned integer square spanning 10..40
  fills 31 x 31 pixels; the same rule is applied to the reference contour (where it
  reproduces A's ``mask_ext`` exactly) and to every reconstruction, which is what keeps
  IoU comparable between methods;
* masks are produced at the ORIGINAL image size — never resized, never smoothed;
* coordinates outside the image are clipped by the rasteriser, and the reference mask
  itself is never modified.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

try:
    from .data_loader import strip_duplicate_endpoint
except ImportError:
    from data_loader import strip_duplicate_endpoint

__all__ = ["rasterize_curve", "rasterize_curve_uint8", "rasterize_many",
           "raster_vs_mask_report"]

# Coordinates beyond this magnitude indicate a broken transform, not a legal curve.
MAX_ABS_COORD = 1.0e6


def _validated_integer_polygon(curve_xy, image_shape):
    curve = np.asarray(curve_xy, dtype=np.float64)
    if curve.ndim != 2 or curve.shape[1] != 2:
        raise ValueError(f"curve_xy must be (q, 2), got {curve.shape}")
    if curve.shape[0] < 3:
        raise ValueError(f"need >= 3 points to enclose an area, got {curve.shape[0]}")
    if not np.isfinite(curve).all():
        bad = int(np.count_nonzero(~np.isfinite(curve)))
        raise ValueError(f"curve_xy has {bad} non-finite coordinates; "
                         "rasterisation refuses to guess a fill for NaN geometry")
    h, w = int(image_shape[0]), int(image_shape[1])
    if h <= 0 or w <= 0:
        raise ValueError(f"image_shape must be (height>0, width>0), got {image_shape}")
    span = max(h, w)
    if np.abs(curve).max() > MAX_ABS_COORD * max(1.0, span):
        raise ValueError(
            f"curve coordinates reach {np.abs(curve).max():.3g} px on a {w}x{h} image — "
            "this is almost certainly a coordinate-system / inverse-transform error "
            "(module D will not silently clip it).")
    closed = curve.shape[0] > 1 and np.array_equal(curve[0], curve[-1])
    pts = curve[:-1] if closed else curve
    rint = np.rint(pts)                     # round-half-to-even, single convention
    return [(float(x), float(y)) for x, y in rint], (h, w)


def rasterize_curve_uint8(curve_xy, image_shape) -> np.ndarray:
    """Filled closed curve as uint8 mask {0, 255}, shape == image_shape (H, W)."""
    poly, (h, w) = _validated_integer_polygon(curve_xy, image_shape)
    img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(img).polygon(poly, fill=255, outline=None)
    return np.array(img, dtype=np.uint8)


def rasterize_curve(curve_xy, image_shape) -> np.ndarray:
    """Filled closed curve as a BOOLEAN mask (True = inside), shape == image_shape."""
    return rasterize_curve_uint8(curve_xy, image_shape) > 0


def rasterize_many(curves, image_shape) -> np.ndarray:
    return np.stack([rasterize_curve(c, image_shape) for c in curves])


def _points_inside_polygon(pixels: np.ndarray, curve_xy) -> np.ndarray:
    """Vectorised even-odd test: are pixel centres (col, row) inside the polygon?"""
    x = pixels[:, 0].astype(np.float64)
    y = pixels[:, 1].astype(np.float64)
    c = np.asarray(curve_xy, dtype=np.float64)
    inside = np.zeros(x.shape[0], dtype=bool)
    n = c.shape[0]
    for i in range(n):
        x1, y1 = c[i]
        x2, y2 = c[(i + 1) % n]
        if y1 == y2:
            continue
        # half-open edge rule: y in [min, max)
        cond = (y >= min(y1, y2)) & (y < max(y1, y2))
        xint = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
        inside ^= cond & (x < xint)
    return inside


def raster_vs_mask_report(curve_xy, reference_mask) -> dict:
    """Diagnose a rasterised contour against A's ``mask_ext`` (no mask is ever altered).

    ``mask_side`` / ``raster_side`` split the disagreement so a systematic half-pixel
    boundary offset can be told apart from a genuine topological difference.
    """
    mask = np.asarray(reference_mask) != 0
    h, w = mask.shape
    ras = rasterize_curve(curve_xy, mask.shape)
    inter = int(np.count_nonzero(ras & mask))
    union = int(np.count_nonzero(ras | mask))
    ys, xs = np.nonzero(mask ^ ras)
    mismatch = xs.size
    yy, xx = np.mgrid[0:h, 0:w]
    pts = np.column_stack([xx.ravel(), yy.ravel()]).astype(np.float64)
    inside_poly = _points_inside_polygon(pts, strip_duplicate_endpoint(
        np.asarray(curve_xy, dtype=np.float64))).reshape(h, w)
    # boundary-adjacency of mismatched pixels (offset-type error signature)
    edge = mask ^ np.roll(mask, 1, 0)
    edge |= mask ^ np.roll(mask, -1, 0)
    edge |= mask ^ np.roll(mask, 1, 1)
    edge |= mask ^ np.roll(mask, -1, 1)
    near_edge = np.zeros_like(edge)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near_edge |= np.roll(np.roll(edge, dy, 0), dx, 1)
    return {
        "iou": inter / union if union else float("nan"),
        "mask_area": int(mask.sum()),
        "raster_area": int(ras.sum()),
        "area_ratio_raster_over_mask": ras.sum() / max(1, int(mask.sum())),
        "mismatch_pixels": int(mismatch),
        "mismatch_fraction": mismatch / (h * w),
        "mismatch_near_boundary_fraction":
            float(near_edge[ys, xs].mean()) if mismatch else float("nan"),
        "raster_only_area": int(np.count_nonzero(ras & ~mask)),
        "mask_only_area": int(np.count_nonzero(mask & ~ras)),
        "fractional_fill_vs_centre_test": float(ras.sum()) / max(1, int(inside_poly.sum())),
    }
