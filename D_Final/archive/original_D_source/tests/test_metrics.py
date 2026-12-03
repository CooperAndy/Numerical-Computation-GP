"""Unit tests for IoU and the symmetric contour distance (module D, spec section 4-5)."""
import numpy as np
import pytest

from metrics import (calculate_iou, iou_details, point_to_segment_distance,
                     point_to_polyline_distance, polyline_length,
                     resample_closed_curve_arclength, symmetric_contour_distance)


# --------------------------------------------------------------------------- #
# IoU
# --------------------------------------------------------------------------- #
def test_iou_mask_with_itself_is_one():
    m = np.zeros((20, 30), dtype=bool)
    m[3:12, 5:22] = True
    m[0, 0] = True
    assert calculate_iou(m, m) == pytest.approx(1.0)


def test_iou_disjoint_masks_is_zero():
    a = np.zeros((10, 10), dtype=bool)
    b = np.zeros((10, 10), dtype=bool)
    a[0:3, :] = True
    b[7:10, :] = True
    assert calculate_iou(a, b) == 0.0


def test_iou_partial_overlap_matches_analytic_value():
    # 6x4 block and 6x4 block shifted by 2 columns -> intersection 6x2, union 6x6
    a = np.zeros((10, 10), dtype=bool)
    a[2:8, 1:5] = True          # 6 rows x 4 cols = 24 px
    b = np.zeros((10, 10), dtype=bool)
    b[2:8, 3:7] = True          # shifted by 2 -> overlap 6x2 = 12 px
    iou = calculate_iou(a, b)
    assert iou == pytest.approx(12 / 36)
    d = iou_details(a, b)
    assert (d["intersection"], d["union"]) == (12, 36)
    assert 0.0 <= iou <= 1.0


def test_iou_accepts_0_255_uint8_and_boolean_alike():
    a = np.zeros((5, 5), dtype=np.uint8)
    a[1:4, 1:4] = 255
    b = a.astype(bool)
    assert calculate_iou(a, b) == pytest.approx(1.0)


def test_iou_shape_mismatch_raises_informative_error():
    a = np.zeros((4, 5), dtype=bool)
    b = np.zeros((5, 5), dtype=bool)
    with pytest.raises(ValueError, match="shapes differ"):
        calculate_iou(a, b)
    with pytest.raises(ValueError, match="do NOT resize"):
        calculate_iou(a, b)


def test_iou_empty_mask_cases():
    empty = np.zeros((6, 6), dtype=bool)
    full = np.ones((6, 6), dtype=bool)
    assert calculate_iou(empty, empty) == 1.0          # defined: identical everywhere
    assert calculate_iou(full, empty) == 0.0
    assert calculate_iou(empty, full) == 0.0
    assert iou_details(empty, empty)["both_empty"] is True
    assert iou_details(empty, empty)["union"] == 0
    # a single-pixel overlap of two 1-pixel masks
    a = np.zeros((3, 3), dtype=bool)
    b = np.zeros((3, 3), dtype=bool)
    a[1, 1] = b[1, 1] = True
    assert calculate_iou(a, b) == pytest.approx(1.0)
    b2 = np.zeros((3, 3), dtype=bool)
    b2[1, 1] = b2[2, 2] = True
    assert calculate_iou(a, b2) == pytest.approx(0.5)


def test_iou_rejects_non_finite_float_mask():
    a = np.zeros((3, 3))
    a[0, 0] = np.nan
    with pytest.raises(ValueError, match="NaN/inf"):
        calculate_iou(a, np.zeros((3, 3)))


def test_iou_rejects_wrong_dimensionality():
    with pytest.raises(ValueError, match="2-D mask"):
        calculate_iou(np.zeros((3, 3, 3)), np.zeros((3, 3, 3)))


# --------------------------------------------------------------------------- #
# point-to-segment / polyline
# --------------------------------------------------------------------------- #
def test_point_to_segment_perpendicular_and_endpoint_cases():
    d = point_to_segment_distance([[5.0, 3.0], [12.0, 0.0], [-4.0, 0.0]],
                                  [[0.0, 0.0]], [[10.0, 0.0]])
    assert d[:, 0] == pytest.approx([3.0, 2.0, 4.0])   # perpendicular, past-right, past-left


def test_point_to_segment_zero_length_is_safe():
    # degenerate segment [(1,1),(1,1)] must degrade to plain point distance
    d = point_to_segment_distance([[3.0, 4.0], [0.0, 0.0]], [[1.0, 1.0]], [[1.0, 1.0]])
    assert np.isfinite(d).all()
    assert d[:, 0] == pytest.approx([np.hypot(2.0, 3.0), np.hypot(1.0, 1.0)])


def test_closing_segment_is_included_in_polyline_distance():
    # point on the closing edge of the square (between last and first vertex)
    sq = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])
    pt = [[0.0, 5.0]]
    closed = point_to_polyline_distance(pt, sq, closed=True)[0]
    open_ = point_to_polyline_distance(pt, sq, closed=False)[0]
    assert closed == pytest.approx(0.0)
    # without the closing edge the left side is unreachable: nearest is vertex (0,0)
    assert open_ == pytest.approx(5.0)


def test_point_to_polyline_uses_segment_not_nearest_vertex():
    # nearest vertex is 5 away, the segment passes 1 px below the point
    poly = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]])
    assert point_to_polyline_distance([[5.0, 1.0]], poly, closed=False)[0] == pytest.approx(1.0)


# --------------------------------------------------------------------------- #
# arc-length resampling
# --------------------------------------------------------------------------- #
def test_resample_is_arc_length_equidistant(square):
    # on a polygon whose resampled neighbours can share a straight edge, equal arc
    # spacing must show up as exactly equal chord spacing
    rs = resample_closed_curve_arclength(square, 64)
    steps = np.hypot(*np.diff(np.vstack([rs, rs[:1]]), axis=0).T)
    assert steps == pytest.approx([40.0 / 64.0] * 64, abs=1e-12)
    assert rs.shape == (64, 2)
    assert not np.array_equal(rs[0], rs[-1])            # no duplicated endpoint
    # a non-uniformly parameterised smooth loop: equal arc spacing, and the chord/arc
    # difference is bounded by curvature, so step lengths agree to ~0.2 %
    th = np.linspace(0, 2 * np.pi, 301, endpoint=False)
    rad = 50.0 * (1.0 + 0.15 * np.sin(3 * th))
    loop = np.column_stack([rad * np.cos(th), rad * np.sin(th)])
    r2 = resample_closed_curve_arclength(loop, 240)
    s2 = np.hypot(*np.diff(np.vstack([r2, r2[:1]]), axis=0).T)
    assert s2.max() / s2.min() < 1.02
    assert polyline_length(r2, closed=True) == pytest.approx(
        polyline_length(loop, closed=True), rel=1e-3)


def test_resample_matches_uniform_parameter_on_a_circle(circle_factory):
    c = circle_factory(radius=37.0, n=512)
    rs = resample_closed_curve_arclength(c, 64)
    radii = np.hypot(*(rs - rs.mean(0)).T)
    assert radii == pytest.approx([37.0] * 64, abs=1e-9)
    ang = np.diff(np.arctan2(rs[:, 1], rs[:, 0]))
    assert np.nanmax(np.abs(np.unwrap(ang) - np.unwrap(ang).mean())) < 1e-9


def test_resample_ignores_duplicated_endpoint(square):
    a = resample_closed_curve_arclength(square, 64)
    b = resample_closed_curve_arclength(np.vstack([square, square[:1]]), 64)
    assert np.allclose(a, b, atol=1e-12)


def test_resample_rejects_non_finite():
    with pytest.raises(ValueError, match="NaN/inf"):
        resample_closed_curve_arclength(np.array([[0, 0], [np.nan, 1], [1, 1.0]]), 8)


def test_polyline_length_closed_includes_closing_edge(square):
    assert polyline_length(square, closed=True) == pytest.approx(40.0)


# --------------------------------------------------------------------------- #
# symmetric contour distance
# --------------------------------------------------------------------------- #
def _rand_loop(seed, n=300, r=50.0):
    rng = np.random.default_rng(seed)
    th = np.sort(rng.uniform(0, 2 * np.pi, n))
    rad = r * (1 + 0.25 * rng.normal(size=n))
    return np.column_stack([rad * np.cos(th), rad * np.sin(th)])


def test_distance_of_curve_to_itself_is_zero(circle_factory):
    c = circle_factory(radius=40.0)
    out = symmetric_contour_distance(c, c.copy(), D=100.0, R=512)
    assert out["distance_px"] == pytest.approx(0.0, abs=1e-12)
    assert out["distance_normalized"] == pytest.approx(0.0, abs=1e-12)
    assert out["max_deviation_px"] == pytest.approx(0.0, abs=1e-12)


def test_distance_is_symmetric(circle_factory):
    a = circle_factory(radius=60.0)
    b = circle_factory(radius=45.0, centre=(7.0, -3.0))
    d1 = symmetric_contour_distance(a, b, D=120.0, R=512)
    d2 = symmetric_contour_distance(b, a, D=120.0, R=512)
    assert d1["distance_px"] == pytest.approx(d2["distance_px"], rel=1e-12)
    # also for an irregular pair
    x, y = _rand_loop(1), _rand_loop(2)
    assert (symmetric_contour_distance(x, y, D=100.0, R=256)["distance_px"]
            == pytest.approx(symmetric_contour_distance(y, x, D=100.0, R=256)["distance_px"],
                             rel=1e-12))


def test_orientation_reversal_does_not_change_distance(circle_factory):
    a = circle_factory(radius=55.0, n=700)
    b = circle_factory(radius=48.0, n=700, centre=(4.0, 2.0))
    d0 = symmetric_contour_distance(a, b, D=100.0, R=512)["distance_px"]
    d1 = symmetric_contour_distance(a[::-1].copy(), b, D=100.0, R=512)["distance_px"]
    d2 = symmetric_contour_distance(a, b[::-1].copy(), D=100.0, R=512)["distance_px"]
    d3 = symmetric_contour_distance(a[::-1].copy(), b[::-1].copy(), D=100.0, R=512)["distance_px"]
    # Reversal moves the seam, so the R arc-length evaluation grid is phase-shifted;
    # invariance therefore holds up to that discretisation (< 1e-4 px here), exactly.
    assert d1 == pytest.approx(d0, abs=1e-4)
    assert d2 == pytest.approx(d0, abs=1e-4)
    assert d3 == pytest.approx(d0, abs=1e-4)


def test_known_concentric_circle_displacement(circle_factory):
    """Two concentric circles 10 px apart -> E_sym = 10 px (analytic expectation)."""
    big = circle_factory(radius=100.0, n=4096)
    small = circle_factory(radius=90.0, n=4096)
    out = symmetric_contour_distance(big, small, D=200.0, R=2048)
    assert out["distance_px"] == pytest.approx(10.0, abs=5e-3)
    assert out["distance_normalized"] == pytest.approx(10.0 / 200.0, abs=2.5e-5)
    # both directions agree, since the radial gap is the same from both sides
    assert out["mean_ref_to_pred_px"] == pytest.approx(out["mean_pred_to_ref_px"], abs=1e-2)


def test_normalisation_divides_by_D_exactly_once(circle_factory):
    a = circle_factory(radius=50.0)
    b = circle_factory(radius=44.0)
    out = symmetric_contour_distance(a, b, D=8.0, R=512)
    assert out["distance_normalized"] == pytest.approx(out["distance_px"] / 8.0, rel=1e-12)
    assert out["distance_px"] == pytest.approx(6.0, abs=1e-2)


def test_normalised_distance_is_scale_invariant(circle_factory):
    a = circle_factory(radius=50.0, n=2000)
    b = circle_factory(radius=43.0, n=2000)
    base = symmetric_contour_distance(a, b, D=100.0, R=1024)
    for s in (0.01, 3.7, 128.0):
        out = symmetric_contour_distance(a * s, b * s, D=100.0 * s, R=1024)
        assert out["distance_normalized"] == pytest.approx(base["distance_normalized"],
                                                           rel=1e-9)


def test_seam_rotation_does_not_change_distance(square):
    """Cyclic relabelling of the start point must not move the metric (seam safety)."""
    shifted = np.roll(square, 2, axis=0)
    mid = np.vstack([square, [0.0, 5.0]])     # vertex inserted ON the closing edge
    d = symmetric_contour_distance(square, shifted, D=14.14, R=512)["distance_px"]
    assert d == pytest.approx(0.0, abs=1e-12)
    assert symmetric_contour_distance(square, mid, D=14.14, R=512)["distance_px"] \
        == pytest.approx(0.0, abs=1e-12)


def test_degenerate_segments_produce_no_nan_or_inf():
    dup = np.array([[0.0, 0.0], [0.0, 0.0], [10.0, 0.0], [10.0, 0.0], [5.0, 8.0]])
    out = symmetric_contour_distance(dup, dup.copy(), D=12.0, R=256)
    assert np.isfinite(out["distance_px"]) and np.isfinite(out["distance_normalized"])
    assert out["distance_px"] == pytest.approx(0.0, abs=1e-12)
    # collapsed reference (single repeated point) must stay finite
    point = np.repeat([[2.0, 3.0]], 5, axis=0)
    tri = np.array([[0.0, 0.0], [4.0, 0.0], [0.0, 4.0]])
    out2 = symmetric_contour_distance(point, tri, D=5.0, R=128)
    assert np.isfinite(out2["distance_px"])
    # zero-length closing segment (curve already closed)
    closed = np.vstack([tri, tri[:1]])
    out3 = symmetric_contour_distance(tri, closed, D=5.0, R=128)
    assert out3["distance_px"] == pytest.approx(0.0, abs=1e-12)


def test_distance_requires_positive_D(circle_factory):
    c = circle_factory(radius=10.0)
    for bad in (0.0, -3.0, np.nan):
        with pytest.raises(ValueError, match="positive and finite"):
            symmetric_contour_distance(c, c.copy(), D=bad, R=64)


def test_chunking_does_not_change_results(circle_factory):
    a = circle_factory(radius=60.0, n=1500)
    b = circle_factory(radius=52.0, n=1500, centre=(3.0, 3.0))
    full = symmetric_contour_distance(a, b, D=120.0, R=512, chunk=10 ** 6)["distance_px"]
    small = symmetric_contour_distance(a, b, D=120.0, R=512, chunk=7)["distance_px"]
    assert full == pytest.approx(small, rel=1e-12)


def test_metric_reacts_to_local_defect(circle_factory):
    """A 6-px bump on a small arc must raise the metric while IoU-style totals stay sane."""
    c = circle_factory(radius=80.0, n=4096)
    d = c.copy()
    idx = slice(100, 100 + 41)
    d[idx] *= 1.075                      # local radial displacement
    out = symmetric_contour_distance(c, d, D=160.0, R=2048)
    base = symmetric_contour_distance(c, c.copy(), D=160.0, R=2048)
    affected_fraction = 41 / 4096
    expected_mean = affected_fraction * 6.0 / 2.0        # one-sided share of a 6 px bump
    assert out["distance_px"] > base["distance_px"] + expected_mean
    assert out["distance_px"] < base["distance_px"] + 6.0
    assert out["max_deviation_px"] > 5.0
