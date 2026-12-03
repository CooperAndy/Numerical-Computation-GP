"""Rasterisation tests (module D, spec section "Rasterization")."""
import numpy as np
import pytest
from PIL import Image

from data_loader import strip_duplicate_endpoint
from metrics import calculate_iou
from rasterization import rasterize_curve, rasterize_curve_uint8, raster_vs_mask_report


def _circle_mask_poly(r=20.0, c=(30.0, 25.0), n=720):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([c[0] + r * np.cos(th), c[1] + r * np.sin(th)])


def test_output_shape_is_the_original_image_and_never_resized():
    m = rasterize_curve(_circle_mask_poly(), (60, 90))
    assert m.shape == (60, 90)                  # exactly the requested image shape
    assert m.dtype == bool                       # binary mask, {False, True}
    u = rasterize_curve_uint8(_circle_mask_poly(), (60, 90))
    assert u.dtype == np.uint8 and set(np.unique(u)).issubset({0, 255})
    assert np.array_equal(u > 0, m)


def test_output_is_strictly_binary_and_not_smoothed():
    m = rasterize_curve_uint8(_circle_mask_poly(), (60, 90))
    assert set(np.unique(m)).issubset({0, 255})


def test_filled_area_convention_is_documented_and_stable():
    """PIL's scan-line fill is BOUNDARY-INCLUSIVE on both ends.

    An axis-aligned integer square spanning 10..40 in x and y therefore fills 31 x 31 =
    961 pixels, not 900. This is a property of the chosen convention, not a bug: it is
    applied identically to the reference contour (where it reproduces A's mask_ext
    pixel-for-pixel, see the next test) and to every reconstruction, which is what makes
    IoU comparable across methods.
    """
    sq = np.array([[10.0, 10.0], [40.0, 10.0], [40.0, 40.0], [10.0, 40.0]])
    m = rasterize_curve(sq, (60, 60))
    assert int(m.sum()) == 31 * 31
    assert m[10:41, 10:41].all() and not m[9, 9]
    c = _circle_mask_poly(r=20.0)
    area = int(rasterize_curve(c, (80, 80)).sum())
    # the inclusive boundary rule over-fills by roughly half the perimeter (2*pi*r/2),
    # so the expected raster area is ~ pi r^2 + pi r, not pi r^2
    assert area == pytest.approx(np.pi * 400.0 + np.pi * 20.0, rel=0.03)


def test_duplicated_endpoint_is_accepted_and_not_double_weighted():
    sq = np.array([[10.0, 10.0], [40.0, 10.0], [40.0, 40.0], [10.0, 40.0]])
    a = rasterize_curve(sq, (60, 60))
    b = rasterize_curve(np.vstack([sq, sq[:1]]), (60, 60))
    assert np.array_equal(a, b)


def test_orientation_reversal_gives_identical_mask():
    c = _circle_mask_poly()
    assert np.array_equal(rasterize_curve(c, (60, 90)), rasterize_curve(c[::-1].copy(), (60, 90)))


def test_curves_leaving_the_image_are_clipped_not_corrupted():
    big = np.array([[-50.0, -40.0], [200.0, -40.0], [200.0, 150.0], [-50.0, 150.0]])
    m = rasterize_curve(big, (60, 90))
    assert m.shape == (60, 90)
    assert m.all()                                  # whole image covered, no wrap-around
    partial = np.array([[-20.0, 10.0], [30.0, 10.0], [30.0, 200.0], [-20.0, 200.0]])
    m2 = rasterize_curve(partial, (60, 90))
    assert int(m2[:, 32:].sum()) == 0            # nothing right of the polygon edge
    assert m2[15:55, :29].all()                  # interior left of it, filled
    assert not m2[0, 0]                          # rows above the polygon stay background
    assert m2.shape == (60, 90)


def test_degenerate_input_raises():
    with pytest.raises(ValueError, match="at least 3|>= 3"):
        rasterize_curve(np.array([[0.0, 0.0], [1.0, 1.0]]), (10, 10))
    with pytest.raises(ValueError, match="non-finite"):
        rasterize_curve(np.array([[0.0, 0.0], [1.0, 0.0], [np.nan, 1.0]]), (10, 10))
    with pytest.raises(ValueError, match=r"curve_xy must be \(q, 2\)"):
        rasterize_curve(np.zeros((5, 3)), (10, 10))
    with pytest.raises(ValueError, match="coordinate-system"):
        rasterize_curve(np.array([[0.0, 0.0], [1e9, 0.0], [0.0, 1e9]]), (10, 10))
    with pytest.raises(ValueError, match="image_shape"):
        rasterize_curve(np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]), (0, 10))


def test_reference_contour_rasterises_to_mask_ext_for_every_sample(dataset):
    """A's contour, rasterised with D's single convention, must reproduce mask_ext.

    This validates that the convention is the same one A's masks were made with. It is a
    consistency check, not a licence to edit the reference mask (which is never touched).
    """
    for s in dataset.samples:
        mask = rasterize_curve(s.contour, s.image_shape)
        assert mask.shape == s.mask_ext.shape
        iou = calculate_iou(s.mask_ext, mask)
        assert iou > 0.98, f"{s.sample_id}: IoU={iou:.4f}"
        assert iou == pytest.approx(1.0), f"{s.sample_id}: expected pixel-exact, got {iou:.6f}"


def test_reference_masks_are_read_only(dataset):
    for s in dataset.samples:
        before = np.array(Image.open(s.mask_path()))
        rasterize_curve(s.contour, s.image_shape)
        assert np.array_equal(before, np.array(Image.open(s.mask_path())))
        assert before.min() in (0,) and before.max() == 255


def test_raster_vs_mask_report_split_is_diagnostic(dataset):
    rep = raster_vs_mask_report(dataset.samples[0].contour, dataset.samples[0].mask_ext)
    assert rep["iou"] == pytest.approx(1.0)
    assert rep["mismatch_pixels"] == 0
    assert rep["raster_only_area"] == 0 and rep["mask_only_area"] == 0
    assert rep["mask_area"] == rep["raster_area"]


def test_raster_vs_report_detects_a_deliberate_offset(dataset):
    """Sanity: the diagnostic must be able to *see* a difference when one exists."""
    s = dataset.samples[0]
    shifted = s.contour + np.array([3.0, 0.0])
    rep = raster_vs_mask_report(shifted, s.mask_ext)
    assert rep["iou"] < 0.98
    assert rep["mismatch_pixels"] > 0
    assert rep["raster_only_area"] > 0 and rep["mask_only_area"] > 0
