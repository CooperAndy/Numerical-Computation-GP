"""Tests for the reliability checker (module D, spec section 6)."""
import numpy as np
import pytest

from curve_validation import (STATUS_INVALID, STATUS_VALID, STATUS_WARN,
                              has_self_intersection, self_intersection_info,
                              signed_area, validate_curve)
from data_loader import strip_duplicate_endpoint

SQUARE = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])


def test_clean_square_is_valid():
    v = validate_curve(SQUARE, image_shape=(20, 20), reference_curve=SQUARE, D=14.14)
    assert v.status == STATUS_VALID and v.valid and not v.warnings
    assert v.self_intersection is False and v.out_of_bounds is False
    assert v.area == pytest.approx(100.0) and v.failure_reason is None


def test_nan_and_inf_are_invalid_and_not_measurable():
    for bad in (np.nan, np.inf):
        c = SQUARE.copy()
        c[2, 1] = bad
        v = validate_curve(c, image_shape=(20, 20))
        assert v.status == STATUS_INVALID and v.valid is False
        assert v.distance_computable is False and v.metrics_computable is False
        assert "non-finite" in v.failure_reason


def test_wrong_shape_and_too_few_points_are_invalid():
    assert validate_curve(np.zeros((4, 3))).status == STATUS_INVALID
    assert validate_curve(np.array([[0.0, 0.0], [1.0, 1.0]])).status == STATUS_INVALID


def test_closure_duplicate_is_accepted_without_warning():
    closed = np.vstack([SQUARE, SQUARE[:1]])
    v = validate_curve(closed, image_shape=(20, 20), reference_curve=SQUARE, D=14.14)
    assert v.status == STATUS_VALID
    assert v.closure_gap_px == pytest.approx(0.0)
    assert v.explicit_duplicate_endpoint is True


def test_open_curve_closing_edge_is_not_flagged():
    # 4 corners of a square with no duplicate endpoint: the loop closes over 10 px,
    # which is an ordinary edge length here, so it must NOT warn.
    v = validate_curve(SQUARE, image_shape=(20, 20), reference_curve=SQUARE, D=14.14)
    assert v.closure_gap_px == pytest.approx(10.0)          # raw seam: last -> first
    assert v.closing_edge_px == pytest.approx(10.0)         # same thing, as an edge length
    assert v.closure_is_suspicious is False
    assert v.explicit_duplicate_endpoint is False


def test_a_genuinely_broken_closure_is_flagged():
    # unit square whose last vertex has been dragged 60 px away: the closing edge is 60x
    # the typical step, which is what a broken seam looks like
    c = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 60.0]])
    v = validate_curve(c, image_shape=(200, 200))
    assert v.closure_is_suspicious is True
    assert v.closing_edge_px == pytest.approx(60.0)
    assert any(w.startswith("suspicious_closure_edge") for w in v.warnings)
    assert v.distance_computable is True          # still measured, just flagged


def test_duplicate_and_short_segments_are_counted():
    c = np.array([[0.0, 0.0], [0.0, 0.0], [10.0, 0.0], [10.0, 0.0 + 1e-12],
                  [10.0, 10.0], [0.0, 10.0]])
    v = validate_curve(c, image_shape=(20, 20))
    assert v.n_duplicate_consecutive == 2
    assert v.n_short_segments >= 2
    assert v.min_segment_px < 1e-6
    assert any("duplicate_consecutive" in w for w in v.warnings)


def test_self_intersection_detected_on_a_bowtie():
    bow = np.array([[0.0, 0.0], [10.0, 10.0], [10.0, 0.0], [0.0, 10.0]])
    assert has_self_intersection(bow) is True
    info = self_intersection_info(bow)
    assert info["n_crossings"] == 1 and info["n_tangencies"] == 0
    v = validate_curve(bow, image_shape=(20, 20))
    assert v.self_intersection is True
    assert any(w.startswith("self_crossing") for w in v.warnings)
    assert v.status == STATUS_WARN          # flagged, but NOT discarded
    # a circle is simple
    th = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    circ = np.column_stack([np.cos(th), np.sin(th)]) * 5 + 6
    assert has_self_intersection(circ) is False


def test_grid_fallback_matches_shapely():
    bow = np.array([[0.0, 0.0], [10.0, 10.0], [10.0, 0.0], [0.0, 10.0]])
    from curve_validation import _self_intersection_grid
    assert _self_intersection_grid(bow)["self_intersection"] is True
    assert _self_intersection_grid(SQUARE)["self_intersection"] is False
    th = np.linspace(0, 2 * np.pi, 400, endpoint=False)
    star = np.column_stack([(3 + np.cos(5 * th)) * np.cos(th),
                            (3 + np.cos(5 * th)) * np.sin(th)]) * 10 + 40
    assert has_self_intersection(star) == _self_intersection_grid(star)["self_intersection"]


def test_out_of_bounds_flag_and_margin():
    c = SQUARE + np.array([-0.4, 0.0])          # 0.4 px left of the image edge
    assert validate_curve(c, image_shape=(20, 20)).out_of_bounds is False
    c2 = SQUARE + np.array([-1.5, 0.0])
    v = validate_curve(c2, image_shape=(20, 20))
    assert v.out_of_bounds is True and any("out_of_image_bounds" in w for w in v.warnings)
    c3 = SQUARE * 2.0                            # reaches x=20 on a 20 px wide image
    assert validate_curve(c3, image_shape=(20, 20)).out_of_bounds is True


def test_bbox_expansion_and_overshoot_are_flagged():
    nodes = np.array([[0.0, 0.0], [40.0, 0.0], [40.0, 40.0], [0.0, 40.0]])
    ref = nodes.copy()
    ok = validate_curve(ref, image_shape=(60, 60), reference_curve=ref, D=56.6)
    assert ok.status == STATUS_VALID
    loop = np.array([[-9.0, -9.0], [49.0, -9.0], [49.0, 49.0], [-9.0, 49.0]])
    v = validate_curve(loop, image_shape=(60, 60), reference_curve=ref, D=56.6)
    assert v.bbox_expansion_px == pytest.approx(9.0)
    assert any("bbox_expansion" in w for w in v.warnings)
    assert any("area_ratio" in w for w in v.warnings)


def test_zero_area_polygon_keeps_distance_but_loses_iou():
    bow = np.array([[0.0, 0.0], [10.0, 10.0], [10.0, 0.0], [0.0, 10.0]])
    v = validate_curve(bow, image_shape=(20, 20))
    assert v.area == pytest.approx(0.0)
    assert v.iou_computable is False and v.distance_computable is True
    assert v.status == STATUS_WARN
    assert v.failure_reason == "area_degenerate_iou_not_meaningful"


def test_signed_area_matches_shoelace_and_orientation():
    # magnitude is 100 for the 10x10 square; reversing the vertex order flips the sign
    assert abs(signed_area(SQUARE)) == pytest.approx(100.0)
    assert signed_area(SQUARE) == pytest.approx(-signed_area(SQUARE[::-1].copy()))
    v = validate_curve(SQUARE[::-1].copy(), image_shape=(20, 20),
                       reference_curve=SQUARE, D=14.14)
    assert v.area == pytest.approx(100.0)                    # magnitude is orientation-free


def test_all_degenerate_curve_is_invalid():
    v = validate_curve(np.repeat([[3.0, 4.0]], 8, axis=0), image_shape=(20, 20))
    assert v.status == STATUS_INVALID
    assert v.distance_computable is False and v.iou_computable is False
    assert "degenerate" in v.failure_reason


def test_validation_never_raises_on_pathological_input():
    rng = np.random.default_rng(0)
    for _ in range(25):
        c = rng.normal(0, 50, (rng.integers(3, 40), 2))
        v = validate_curve(c, image_shape=(30, 30), reference_curve=SQUARE, D=14.14)
        assert v.status in (STATUS_VALID, STATUS_WARN, STATUS_INVALID)
        assert isinstance(v.warnings, list)
        row = v.to_row()
        assert "validity_status" in row and "failure_reason" in row


def test_reference_contours_of_the_real_dataset_are_measurable(dataset):
    """A's contours must be valid and in-bounds; pixel-level tracing artefacts are tolerated.

    Moore tracing on a rasterised silhouette can make the boundary pass through the same
    pixel corner twice, or walk out along a pixel edge and straight back (a zero-area
    whisker). Both are recorded as data characteristics of exactly two samples
    (`tud_29036-sml`, `tud_354072-sml` — see reports/tracing_artefacts.md), never as module D
    bugs, and neither affects distance or IoU: the rasterised contour still reproduces
    `mask_ext` pixel-for-pixel. A GENUINE transverse crossing must still fail this test, and
    the expected-artefact set is pinned exactly, so a new one is loudly discovered rather
    than silently accepted.
    """
    known_artefacts = {"tud_29036-sml", "tud_354072-sml"}
    flagged = []
    for s in dataset.samples:
        v = validate_curve(s.contour, image_shape=s.image_shape,
                           reference_curve=s.contour, D=s.D)
        assert v.valid, f"{s.sample_id}: {v.warnings}"
        assert v.n_crossings == 0, f"{s.sample_id}: reference contour really crosses itself"
        assert v.out_of_bounds is False
        assert v.iou_computable and v.distance_computable
        if v.n_tangencies or v.n_coincident_overlaps or v.n_backtrack_spikes:
            flagged.append(s.sample_id)
    assert set(flagged) == known_artefacts, (sorted(set(flagged) ^ known_artefacts))
