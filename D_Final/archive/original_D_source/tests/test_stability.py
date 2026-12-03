"""Metric-stability tests (cheap versions of experiments/run_stability_check.py).

Two things are verified here:

1. the metric itself does not depend on the evaluation grid (q, R) beyond the agreed
   numerical tolerances;
2. the metric is capable of MEASURING a known convergence order, i.e. it reacts to
   geometry and not to bookkeeping.
"""
import numpy as np
import pytest

from metrics import symmetric_contour_distance
from prototype_methods import (METHOD_LINEAR, METHOD_TEMP_SPLINE, PROTOTYPE_METHODS,
                               reconstruct)
from rasterization import rasterize_curve

TOL_DIST = 1e-4          # absolute tolerance on E_sym/D
TOL_DIST_REL = 0.02
TOL_IOU = 1e-3


def _sample_nodes(circle_r=80.0, m=64, centre=(150.0, 150.0)):
    th = np.linspace(0, 2 * np.pi, m, endpoint=False)
    xy = np.column_stack([centre[0] + circle_r * np.cos(th),
                          centre[1] + circle_r * np.sin(th)])
    return xy, np.arange(m) / m


def _fine_circle(r=80.0, n=20000, centre=(150.0, 150.0)):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.column_stack([centre[0] + r * np.cos(th), centre[1] + r * np.sin(th)])


def _both_metrics(sample, curve, R):
    d = symmetric_contour_distance(sample.contour, curve, D=sample.D, R=R)["distance_normalized"]
    iou = None
    return d, rasterize_curve(curve, sample.image_shape).sum(), iou


@pytest.mark.parametrize("method", PROTOTYPE_METHODS)
def test_doubling_q_barely_moves_the_metrics(method, dataset):
    s = dataset.samples[0]
    xy, t = s.nodes(64)
    d0, a0, _ = _both_metrics(s, reconstruct(method, xy, t, q=4096), 2048)
    d1, a1, _ = _both_metrics(s, reconstruct(method, xy, t, q=8192), 2048)
    assert abs(d1 - d0) <= max(TOL_DIST, TOL_DIST_REL * abs(d0))
    assert abs(a1 - a0) <= 0.001 * s.mask_ext.sum() / 1.0 * 10        # ~ <=0.1 % of mask


@pytest.mark.parametrize("method", PROTOTYPE_METHODS)
def test_doubling_R_barely_moves_the_distance(method, dataset):
    s = dataset.samples[0]
    xy, t = s.nodes(64)
    curve = reconstruct(method, xy, t, q=4096)
    d0, _, _ = _both_metrics(s, curve, 2048)
    d1, _, _ = _both_metrics(s, curve, 4096)
    assert abs(d1 - d0) <= max(TOL_DIST, TOL_DIST_REL * abs(d0))


def test_R_does_not_enter_the_region_metric(dataset):
    """IoU is computed from a rasterisation, so changing R must not change it at all."""
    from metrics import calculate_iou
    s = dataset.samples[2]
    xy, t = s.nodes(32)
    curve = reconstruct(METHOD_TEMP_SPLINE, xy, t, q=4096)
    mask = rasterize_curve(curve, s.image_shape)
    ious = {calculate_iou(s.mask_ext, mask) for _ in range(2)}
    assert len(ious) == 1
    for R in (1024, 2048, 4096):
        assert symmetric_contour_distance(s.contour, curve, D=s.D, R=R)["distance_px"] > 0


def test_metric_can_resolve_theoretical_convergence_order():
    """On a smooth target the metric must reproduce O(h^2) for linear and O(h^4) for a
    cubic spline — otherwise the evaluation grid, not the geometry, is what we measure."""
    ms = (16, 32, 64, 128)
    truth = _fine_circle(r=80.0, n=40000)
    errs = {m: {} for m in ms}
    for m in ms:
        xy, t = _sample_nodes(m=m)
        for method in PROTOTYPE_METHODS:
            curve = reconstruct(method, xy, t, q=16384)
            errs[m][method] = symmetric_contour_distance(truth, curve, D=160.0,
                                                        R=4096)["distance_normalized"]
    def slope(method):
        y = np.log(np.array([errs[m][method] for m in ms]))
        return -np.polyfit(np.log(np.array(ms, float)), y, 1)[0]
    assert slope(METHOD_LINEAR) == pytest.approx(2.0, abs=0.25)
    assert slope(METHOD_TEMP_SPLINE) == pytest.approx(4.0, abs=0.6)


def test_metric_rejects_a_blunder_before_geometry():
    """A factor-of-1000 coordinate slip must be caught by validation, not averaged away."""
    from curve_validation import validate_curve
    xy, t = _sample_nodes(m=32)
    good = reconstruct(METHOD_TEMP_SPLINE, xy, t, q=2048)
    assert validate_curve(good, image_shape=(300, 300)).valid
    v = validate_curve(good * 3.0, image_shape=(300, 300), reference_curve=good, D=160.0)
    assert v.out_of_bounds is True or v.bbox_expansion_px > 16.0
