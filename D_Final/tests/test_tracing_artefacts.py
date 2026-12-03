"""Regression tests for the Moore-tracing artefacts found in A's 20-vehicle update.

These pin down the *conclusion* of the tud_354072-sml investigation, so a future change
cannot quietly re-label a genuine geometry defect as a harmless artefact:

* a retraced whisker (edge walked out and back) is detected and reported;
* it is a WARN, not a FAIL, because the enclosed region is provably unchanged;
* a genuine transverse crossing still FAILS - the classification was sharpened, not
  softened;
* the affected sample is never excluded, and its metrics are still produced.
"""
import numpy as np
import pytest

import paths
from curve_validation import (degenerate_backtrack_spikes, has_self_intersection,
                              retraced_perimeter_px, self_intersection_info,
                              validate_curve)
from data_loader import Dataset, strip_duplicate_endpoint
from metrics import calculate_iou
from pipeline import evaluate_reconstruction
from qa import FAIL, PASS, WARN, check_sample
from rasterization import rasterize_curve

ARTEFACT_SAMPLES = {"tud_29036-sml", "tud_354072-sml"}


@pytest.fixture(scope="module")
def ds():
    return Dataset()


# --------------------------------------------------------------------------- #
# detector behaviour, on synthetic geometry with no ambiguity
# --------------------------------------------------------------------------- #
def test_detector_finds_an_out_and_back_step():
    # square whose top edge walks out to a protrusion and straight back
    c = np.array([[0., 0.], [10., 0.], [11., 0.], [10., 0.],      # <- retraced edge
                  [10., 10.], [0., 10.]])
    sp = degenerate_backtrack_spikes(c)
    assert len(sp) == 1
    assert sp[0]["length_px"] == pytest.approx(1.0)
    assert retraced_perimeter_px(c) == pytest.approx(2.0)


def test_detector_is_quiet_on_clean_loops():
    sq = np.array([[0., 0.], [10., 0.], [10., 10.], [0., 10.]])
    assert degenerate_backtrack_spikes(sq) == []
    th = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    circle = np.column_stack([np.cos(th), np.sin(th)]) * 20 + 50
    assert degenerate_backtrack_spikes(circle) == []


def test_transverse_crossing_is_not_confused_with_a_whisker():
    bow = np.array([[0., 0.], [10., 10.], [10., 0.], [0., 10.]])
    info = self_intersection_info(bow)
    assert info["n_crossings"] == 1 and info["n_coincident_overlaps"] == 0
    assert degenerate_backtrack_spikes(bow) == []
    assert has_self_intersection(bow) is True


# --------------------------------------------------------------------------- #
# the real delivery
# --------------------------------------------------------------------------- #
def test_exactly_two_of_twenty_contours_carry_a_whisker(ds):
    assert len(ds.samples) == 20
    found = {s.sample_id for s in ds.samples
             if degenerate_backtrack_spikes(strip_duplicate_endpoint(s.contour))}
    assert found == ARTEFACT_SAMPLES


def test_whisker_samples_have_no_transverse_crossing(ds):
    """The scary '1 crossing' label was a coincident overlap; area and fill are fine."""
    for sid in ARTEFACT_SAMPLES:
        s = ds[sid]
        info = self_intersection_info(strip_duplicate_endpoint(s.contour))
        assert info["n_crossings"] == 0, (sid, info)
        assert info["self_intersection"] is True          # still flagged
        assert info["n_tangencies"] > 0
        # region unambiguous: rasterising the contour reproduces A's mask exactly
        assert calculate_iou(s.mask_ext, rasterize_curve(s.contour, s.image_shape)) \
            == pytest.approx(1.0)


def test_qa_warns_but_does_not_fail_on_the_artefact(ds):
    for sid in ARTEFACT_SAMPLES:
        rows = check_sample(ds[sid])
        by = {r["check"]: r["status"] for r in rows}
        assert by["contour_no_tracing_backtrack"] == WARN
        assert by["contour_is_simple_closed_curve"] == WARN
        assert all(r["status"] != FAIL for r in rows), \
            [r for r in rows if r["status"] == FAIL]
        assert by["contour_closed"] == PASS and by["contour_finite"] == PASS


def test_arc_length_warning_is_explained_not_suppressed(ds):
    """354072 keeps its WARN (tolerance untouched) but the detail now names the cause."""
    rows = check_sample(ds["tud_354072-sml"])
    arc = [r for r in rows if r["check"].startswith("nodes_t_matches_arclength")]
    warned = [r for r in arc if r["status"] == WARN]
    assert {r["check"] for r in warned} == {
        "nodes_t_matches_arclength_m64", "nodes_t_matches_arclength_m128",
        "nodes_t_matches_arclength_m256"}
    for r in warned:
        assert "two-valued" in r["detail"] and "tracing artefact" in r["detail"]
        # node positions themselves are exact: that check still passes
    on = [r for r in rows if r["check"].startswith("nodes_on_contour")]
    assert all(r["status"] == PASS for r in on)
    # and the clean sample has no such warning
    assert not [r for r in check_sample(ds["tud_29000-sml"])
                if r["check"].startswith("nodes_t_matches_arclength")
                and r["status"] != PASS]


def test_artefact_sample_stays_in_the_evaluation_and_stays_flagged(ds):
    """No silent exclusion, no threshold change: the row is measured and marked."""
    s = ds["tud_354072-sml"]
    from adapters.b_adapter import load_b_predictions
    src = paths.module_root() / "results/official/B_Periodic_Cubic_Spline/predictions"
    if not src.is_dir():
        pytest.skip("regenerated B output not present")
    recs = {r.m: r for r in load_b_predictions(src, dataset=ds)
            if r.sample_id == s.sample_id}
    assert set(recs) == {16, 32, 64, 128, 256}
    crossing_densities = []
    for m, rec in recs.items():
        row = rec.evaluate(ds, R=512)
        assert row["metrics_status"] == "ok"
        assert np.isfinite(row["distance_normalized"]) and 0.0 < row["iou"] < 1.0
        if row["self_intersection"]:
            crossing_densities.append(m)
    assert crossing_densities, "the whisker is expected to leave at least one flagged grid"
    # the loop at m=256 sits on the whisker and coincides with a near-duplicate knot pair
    xy, _t = s.nodes(256)
    d = np.linalg.norm(xy[:, None] - xy[None, :], axis=2) + np.eye(256) * 9e9
    assert d.min() < 0.1


def test_validation_row_carries_the_new_diagnostic_fields(ds):
    s = ds["tud_354072-sml"]
    v = validate_curve(s.contour, image_shape=s.image_shape,
                       reference_curve=s.contour, D=s.D)
    row = v.to_row()
    assert row["n_coincident_overlaps"] >= 1
    assert row["n_crossings"] == 0
    assert row["n_backtrack_spikes"] == 2
    assert any(w.startswith("tracing_backtrack") for w in v.warnings)
    assert v.valid is True and v.status == "valid_with_warnings"
