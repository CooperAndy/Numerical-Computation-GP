"""Tests for the two isolated prototype reconstructions (spec section 7)."""
import numpy as np
import pytest

from data_loader import normalize, strip_duplicate_endpoint
from prototype_methods import (DEFAULT_Q, METHOD_LINEAR, METHOD_TEMP_SPLINE,
                              PROTOTYPE_METHODS, evaluate_output_grid,
                              periodic_linear_interpolation, reconstruct,
                              scipy_available, temp_scipy_periodic_cubic_spline)


@pytest.fixture(params=[16, 64, 256])
def nodes(dataset, request):
    xy, t = dataset.samples[0].nodes(request.param)
    return xy, t, request.param


@pytest.mark.parametrize("method", PROTOTYPE_METHODS)
def test_output_contract(method, nodes, sample):
    xy, t, m = nodes
    curve = reconstruct(method, xy, t, q=4096)
    assert curve.shape == (4096, 2)
    assert np.isfinite(curve).all()
    assert not np.array_equal(curve[0], curve[-1]), "endpoint must NOT be duplicated"
    assert curve.dtype == np.float64


@pytest.mark.parametrize("method", PROTOTYPE_METHODS)
def test_methods_interpolate_their_own_nodes(method, nodes):
    from scipy.spatial import cKDTree
    xy, t, m = nodes
    curve = reconstruct(method, xy, t, q=8192)
    d, _ = cKDTree(curve).query(xy)
    assert d.max() < 1e-9, f"{method} does not pass through its nodes"


@pytest.mark.parametrize("method", PROTOTYPE_METHODS)
def test_seam_between_last_and_first_node_is_closed(method, nodes):
    """The periodic wrap must be smooth, not a visible step at t=1."""
    xy, t, m = nodes
    curve = reconstruct(method, xy, t, q=16384)
    step = np.hypot(*(curve[1] - curve[0]))
    wrap = np.hypot(*(curve[0] - curve[-1]))
    # q * step ~ perimeter, so wrap must be of the same order as an ordinary step
    assert wrap < 3.0 * step * (16384 / (16384 / m)) ** 0          # generous, catches breaks
    assert wrap < 20 * step


def test_linear_interpolation_is_affine_between_two_nodes():
    # synthetic 4-node square with non-uniform t -> exact chord interpolation
    xy = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])
    t = np.array([0.0, 0.2, 0.5, 0.8])
    curve = periodic_linear_interpolation(xy, t, q=1000)
    ts = evaluate_output_grid(1000)
    for i in range(4):
        j = (i + 1) % 4
        t0, t1 = t[i], (t[j] if j else 1.0)
        sel = (ts >= t0) & (ts <= t1)
        w = (ts[sel] - t0) / (t1 - t0)
        expected = xy[i] * (1 - w[:, None]) + xy[j] * w[:, None]
        assert np.allclose(curve[sel], expected, atol=1e-9), f"segment {i}->{j}"


def test_cyclic_shift_of_the_node_origin_preserves_geometry(nodes):
    """Rotating which node is called 'first' only re-phases the loop, never reshapes it.

    Compared with an exact point-to-polyline distance: the arc-length *resampling* used by
    the E_sym metric necessarily cuts corners slightly, which would put a discretisation
    floor (~1e-4 px here) under a resampled comparison.
    """
    from metrics import point_to_polyline_distance
    xy, t, m = nodes
    for method in PROTOTYPE_METHODS:
        a = reconstruct(method, xy, t, q=4096)
        for k in (1, m // 2, m - 1):
            phase = (t - t[k]) % 1.0
            order = np.argsort(phase)
            b = reconstruct(method, xy[order], phase[order], q=4096)
            d1 = point_to_polyline_distance(a, b, closed=True).max()
            d2 = point_to_polyline_distance(b, a, closed=True).max()
            assert max(d1, d2) < 1e-9, (method, k, d1, d2)


def test_linear_output_is_a_subset_of_the_reference_polygon_edges(nodes):
    from metrics import point_to_polyline_distance
    xy, t, m = nodes
    curve = periodic_linear_interpolation(xy, t, q=1024)
    # every linear-interpolated point must lie exactly on the node polygon
    assert point_to_polyline_distance(curve, xy, closed=True).max() < 1e-9


@pytest.mark.skipif(not scipy_available(), reason="scipy not installed")
def test_spline_is_smoother_than_linear(nodes):
    xy, t, m = nodes
    for method in PROTOTYPE_METHODS:
        c = reconstruct(method, xy, t, q=4096)
        d2 = np.diff(c, 2, axis=0)
        if method == METHOD_TEMP_SPLINE:
            curv_spl = np.abs(np.diff(d2, axis=0)).max()
        else:
            curv_lin = np.abs(np.diff(d2, axis=0)).max()
    assert curv_spl < curv_lin


def _second_differences(curve):
    closed = np.vstack([curve, curve[:1]])
    return np.linalg.norm(np.diff(closed, 2, axis=0), axis=1)


@pytest.mark.skipif(not scipy_available(), reason="scipy not installed")
def test_spline_is_c1_across_the_seam(nodes):
    """bc_type='periodic' must give a seam no worse than any interior point."""
    xy, t, m = nodes
    c = temp_scipy_periodic_cubic_spline(xy, t, q=m * 64)
    d2 = _second_differences(c)
    seam = d2[-1]                              # the wrap-around second difference
    assert seam <= 1.5 * d2[:-1].max()


@pytest.mark.skipif(not scipy_available(), reason="scipy not installed")
@pytest.mark.parametrize("m", [16, 32, 64, 128, 256])
def test_spline_tracks_a_circle_far_better_than_the_chord_polyline(m):
    """Same nodes on a circle: the chord polyline falls short by R*(1-cos(pi/m))."""
    th = np.linspace(0.0, 2 * np.pi, m, endpoint=False)
    R = 50.0
    xy = np.column_stack([R * np.cos(th), R * np.sin(th)])
    t = np.arange(m) / m
    q = 4096
    ts = evaluate_output_grid(q)
    exact = np.column_stack([R * np.cos(2 * np.pi * ts), R * np.sin(2 * np.pi * ts)])
    out = {}
    for method in PROTOTYPE_METHODS:
        c = reconstruct(method, xy, t, q=q)
        out[method] = np.abs(np.hypot(*c.T) - R).max()
    assert out[METHOD_LINEAR] == pytest.approx(R * (1 - np.cos(np.pi / m)), rel=0.05)
    assert out[METHOD_TEMP_SPLINE] < 0.05 * out[METHOD_LINEAR]


def test_output_grid_is_uniform_and_excludes_the_endpoint():
    ts = evaluate_output_grid(8)
    assert ts.shape == (8,) and ts[0] == 0.0 and ts[-1] == pytest.approx(7 / 8)
    assert np.allclose(np.diff(ts), 1 / 8)
    with pytest.raises(ValueError, match="q must be"):
        evaluate_output_grid(2)


@pytest.mark.parametrize("bad_xy,bad_t,match", [
    (np.zeros((2, 2)), np.array([0.0, 0.5]), "at least 3 nodes"),
    (np.zeros((4, 3)), np.arange(4) / 4.0, r"nodes_xy must be \(m, 2\)"),
    (np.zeros((4, 2)), np.array([0.0, 0.25, 0.5, 0.5]), "strictly increasing"),
    (np.zeros((4, 2)), np.array([0.0, 0.25, 0.5, 1.0]), r"\[0, 1\)"),
    (np.zeros((4, 2)), np.array([-0.1, 0.25, 0.5, 0.75]), r"\[0, 1\)"),

    (np.full((4, 2), np.nan), np.arange(4) / 4.0, "NaN/inf"),
])
def test_bad_nodes_are_rejected(bad_xy, bad_t, match):
    for fn in (periodic_linear_interpolation, temp_scipy_periodic_cubic_spline):
        with pytest.raises(ValueError, match=match):
            fn(bad_xy, bad_t, q=64)


def test_unknown_method_raises_with_guidance(nodes):
    xy, t, m = nodes
    with pytest.raises(KeyError, match="register_method"):
        reconstruct("B_Periodic_Cubic_Spline", xy, t, q=64)


def test_methods_are_space_agnostic_and_labelled(sample):
    """Running in normalised coordinates must give the pixel result after inversion."""
    from data_loader import denormalize
    xy, t = sample.nodes(32)
    for method in PROTOTYPE_METHODS:
        direct = reconstruct(method, xy, t, q=1024)
        norm = reconstruct(method, normalize(xy, sample.transform), t, q=1024)
        back = denormalize(norm, sample.transform)
        assert np.allclose(direct, back, atol=1e-8), method
    assert METHOD_TEMP_SPLINE.startswith("TEMP_"), "the scipy spline must stay labelled"
    assert METHOD_TEMP_SPLINE == "TEMP_SciPy_Periodic_Spline"
    assert METHOD_LINEAR == "D_LIN_Periodic_Linear"
    assert DEFAULT_Q == 4096
