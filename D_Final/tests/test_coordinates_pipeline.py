"""Selected scientific coordinate and failure-handling regressions, unchanged from D_Final."""
import json

import numpy as np

import pytest

import paths

from data_loader import Dataset, normalize, strip_duplicate_endpoint as strip_dup

from integration import (PredictionRecord, available_methods, evaluate_predictions,
                         load_prediction_dir, register_method, reconstruct,
                         unregister_method, SCHEMA_DOC)

from metrics import calculate_iou, symmetric_contour_distance

from pipeline import evaluate_reconstruction, resolve_to_pixel

from prototype_methods import METHOD_LINEAR, METHOD_TEMP_SPLINE, PROTOTYPE_METHODS

from rasterization import rasterize_curve

def test_perfect_reconstruction_scores_ideally(sample):
    """Feeding A's own contour back through the pipeline must give IoU 1, distance 0."""
    row = evaluate_reconstruction(sample, sample.contour, method="SELF_TEST", m=16,
                                  q=sample.contour.shape[0], R=2048)
    assert row["iou"] == pytest.approx(1.0)
    assert row["distance_px"] == pytest.approx(0.0, abs=1e-12)
    assert row["distance_normalized"] == pytest.approx(0.0, abs=1e-12)
    assert row["validity_status"] == "valid"
    assert row["metrics_status"] == "ok"
    assert row["q"] == sample.contour.shape[0]

def test_coordinate_system_is_respected_not_assumed(sample):
    xy, t = sample.nodes(32)
    from prototype_methods import reconstruct as pre
    curve = pre(METHOD_TEMP_SPLINE, xy, t, q=1024)
    pixel = evaluate_reconstruction(sample, curve, "M", 32, q=1024, R=1024)
    norm = evaluate_reconstruction(sample, normalize(curve, sample.transform), "M", 32,
                                  q=1024, R=1024, coordinate_system="normalized")
    assert pixel["distance_normalized"] == pytest.approx(norm["distance_normalized"],
                                                        rel=1e-12)
    assert pixel["iou"] == pytest.approx(norm["iou"], rel=1e-9)
    with pytest.raises(ValueError, match="does not guess"):
        resolve_to_pixel(curve, "unknown", sample.transform)
    with pytest.raises(ValueError, match="does not guess"):
        resolve_to_pixel(curve, "pixel_or_normalized_maybe", sample.transform)

def test_broken_curve_is_recorded_as_na_not_dropped(sample):
    bad = sample.contour.copy()
    bad[10, 0] = np.nan
    row = evaluate_reconstruction(sample, bad, "M", 32, q=bad.shape[0], R=512)
    assert row["metrics_status"] == "NA"
    assert row["validity_status"] == "invalid"
    assert row["distance_px"] is None and row["iou"] is None
    assert row["failure_reason"].startswith("non_finite_coordinates")
    # and a curve that is measurable but unreliable keeps its numbers
    wiggly = sample.contour + np.random.default_rng(0).normal(0, 0.4,
                                                             sample.contour.shape)
    row2 = evaluate_reconstruction(sample, wiggly, "M", 32, q=len(wiggly), R=512)
    assert row2["metrics_status"] == "ok"
    assert row2["distance_px"] is not None and row2["iou"] is not None

@pytest.mark.parametrize("sample_index", [0, 4, 9])
def test_pixel_and_normalized_inputs_agree_on_every_field(dataset, sample_index):
    """Same geometry, two declared spaces -> identical validation and metrics.

    Before the fix, validate_curve() saw the NORMALISED array while being handed a
    pixel-space reference contour, mask and image size, so area, bbox expansion,
    max deviation and the out-of-bounds flag were computed in mixed units.
    """
    s = dataset.samples[sample_index]
    base = evaluate_reconstruction(s, s.contour, "M", 64, q=len(s.contour), R=1024,
                                   coordinate_system="pixel")
    nrm = evaluate_reconstruction(s, normalize(s.contour, s.transform), "M", 64,
                                  q=len(s.contour), R=1024,
                                  coordinate_system="normalized")
    _assert_rows_equal(base, nrm, s.sample_id)
    # a perfect reconstruction must still be perfect from the normalised side
    assert nrm["iou"] == pytest.approx(1.0)
    assert nrm["distance_px"] == pytest.approx(0.0, abs=1e-12)
    assert nrm["val_area_px2"] == pytest.approx(float(s.mask_ext.sum()), rel=0.05)
    assert nrm["evaluated_in"] == "pixel"

def test_unresolved_normalised_curve_would_have_been_mislabelled_valid(dataset):
    """The bug's signature: a pixel-sized area is only possible after inversion."""
    s = dataset.samples[3]
    nrm = normalize(s.contour, s.transform)
    # area of the raw normalised array is ~1/D^2 of the true pixel area (~0.02 px^2)
    from curve_validation import signed_area
    assert abs(signed_area(strip_dup(nrm))) < 1.0 < s.transform["D"] ** 2
    row = evaluate_reconstruction(s, nrm, "M", 64, q=len(nrm), R=512,
                                  coordinate_system="normalized")
    assert row["val_area_px2"] > 1000.0          # measured in pixels, not in 1/D^2 units

def test_normalised_reconstruction_matches_its_pixel_twin(dataset):
    """Same check with a real reconstruction (not a copy of the reference) as input."""
    from prototype_methods import METHOD_TEMP_SPLINE, reconstruct
    s = dataset.samples[7]
    xy, t = s.nodes(32)
    curve = reconstruct(METHOD_TEMP_SPLINE, xy, t, q=2048)
    a = evaluate_reconstruction(s, curve, "M", 32, q=2048, R=1024,
                                coordinate_system="pixel")
    b = evaluate_reconstruction(s, normalize(curve, s.transform), "M", 32, q=2048, R=1024,
                                coordinate_system="normalized")
    _assert_rows_equal(a, b, "reconstruction")
    assert 0.0 < b["iou"] < 1.0 and b["distance_px"] > 0.0

def test_bad_structure_and_unresolvable_space_are_na_not_silently_valid(dataset):
    s = dataset.samples[0]
    bad_shape = evaluate_reconstruction(s, np.zeros((10, 3)), "M", 16, q=10)
    assert bad_shape["metrics_status"] == "NA"
    assert bad_shape["validity_status"] == "invalid"
    assert "curve_xy must be" in bad_shape["failure_reason"]
    bad_space = evaluate_reconstruction(s, s.contour, "M", 16, q=len(s.contour),
                                        coordinate_system="metres")
    assert bad_space["metrics_status"] == "NA"
    assert "coordinate_resolution_failed" in bad_space["failure_reason"]
    nan_norm = normalize(s.contour, s.transform).copy()
    nan_norm[3, 0] = np.nan
    bad_fin = evaluate_reconstruction(s, nan_norm, "M", 16, q=len(nan_norm),
                                      coordinate_system="normalized")
    assert bad_fin["failure_reason"] == "non_finite_coordinates:1"
    assert bad_fin["metrics_status"] == "NA"

def test_failed_status_is_scored_as_na_with_the_producer_reason(dataset):
    s = dataset.samples[0]
    assert s is not None
    rec = PredictionRecord(s.sample_id, "B_Periodic_Cubic_Spline", 16,
                           np.full((4096, 2), np.nan), 4096, "pixel", "failed",
                           notes="LU factorisation singular at m=16")
    row = rec.evaluate(dataset, R=512)
    assert row["metrics_status"] == "NA"
    assert row["validity_status"] == "invalid"
    assert row["distance_px"] is None and row["iou"] is None
    assert "producer_status=failed" in row["failure_reason"]
    assert "singular" in row["failure_reason"]
    with pytest.raises(ValueError, match="non-finite coordinates with status='ok'"):
        PredictionRecord(s.sample_id, "X", 16, np.full((8, 2), np.inf), 8, "pixel", "ok")


def _assert_rows_equal(a: dict, b: dict, what: str) -> None:
    assert a["validity_status"] == b["validity_status"], (what, "status")
    assert a["self_intersection"] == b["self_intersection"], (what, "self_intersection")
    assert a["out_of_bounds"] == b["out_of_bounds"], (what, "out_of_bounds")
    assert a["warnings"] == b["warnings"], (what, a["warnings"], b["warnings"])
    assert a["failure_reason"] == b["failure_reason"], (what, "failure_reason")
    assert a["distance_px"] == pytest.approx(b["distance_px"], rel=1e-12, abs=1e-15)
    assert a["distance_normalized"] == pytest.approx(b["distance_normalized"], rel=1e-12)
    assert a["iou"] == pytest.approx(b["iou"], rel=1e-12)
    assert a["raster_area"] == b["raster_area"]
    for key in ("area_px2", "signed_area_px2", "bbox_expansion_px", "closure_gap_px",
                "closing_edge_px", "max_deviation_px", "min_segment_px",
                "area_ratio_vs_reference"):
        va, vb = a[f"val_{key}"], b[f"val_{key}"]
        if isinstance(va, (int, float)) and va is not None:
            assert va == pytest.approx(vb, rel=1e-9, abs=1e-12), (key, va, vb)
        else:
            assert va == vb, (key, va, vb)
    for key in ("bbox_xmin", "bbox_ymin", "bbox_xmax", "bbox_ymax"):
        assert a[f"val_{key}"] == pytest.approx(b[f"val_{key}"], abs=1e-9), key
