"""ISOLATED PROTOTYPE reconstruction methods — pipeline validation only.

These exist so module D can prove its evaluation pipeline end-to-end before member B
delivers the official periodic cubic spline solver and member E delivers the official
periodic piecewise linear baseline. They are *not* replacements for either member's
implementation and every result they produce is written under
``results/pilot/prototype_only/``.

Note that ``D_LIN_Periodic_Linear`` is the same *class* of algorithm as member E's official
deliverable (a periodic piecewise linear baseline). It exists here only as a pipeline
fixture: E owns that baseline, the computational-cost analysis and the integration /
reproducibility work, and its ``E_Periodic_Linear`` implementation replaces this stand-in
when it lands.

Two prototypes share exactly one contract:

    f(nodes_xy (m, 2), nodes_t (m,), q) -> curve_xy (q, 2)

* inputs are the sampling nodes in whatever coordinate space they were given
  (module D's pilot passes ORIGINAL PIXEL coordinates);
* the periodic loop is closed by appending the first node at t = 1;
* the ``q`` output points are sampled at ``linspace(0, 1, q, endpoint=False)``, so the
  endpoint is never duplicated and consecutive evaluation points are ``1/q`` apart.
"""
from __future__ import annotations

import numpy as np

METHOD_LINEAR = "D_LIN_Periodic_Linear"
METHOD_TEMP_SPLINE = "TEMP_SciPy_Periodic_Spline"
PROTOTYPE_METHODS = (METHOD_TEMP_SPLINE, METHOD_LINEAR)

DEFAULT_Q = 4096

__all__ = ["METHOD_LINEAR", "METHOD_TEMP_SPLINE", "PROTOTYPE_METHODS", "DEFAULT_Q",
           "periodic_linear_interpolation", "temp_scipy_periodic_cubic_spline",
           "evaluate_output_grid", "reconstruct", "scipy_available"]


def scipy_available() -> bool:
    try:
        import scipy.interpolate  # noqa: F401
        return True
    except ImportError:                                    # pragma: no cover
        return False


def _check_nodes(nodes_xy, nodes_t) -> tuple[np.ndarray, np.ndarray]:
    xy = np.asarray(nodes_xy, dtype=np.float64)
    t = np.asarray(nodes_t, dtype=np.float64)
    if xy.ndim != 2 or xy.shape[1] != 2:
        raise ValueError(f"nodes_xy must be (m, 2), got {xy.shape}")
    if t.ndim != 1 or t.shape[0] != xy.shape[0]:
        raise ValueError(f"nodes_t must be (m,) with m={xy.shape[0]}, got {t.shape}")
    if xy.shape[0] < 3:
        raise ValueError(f"need at least 3 nodes for a closed loop, got {xy.shape[0]}")
    if not (np.isfinite(xy).all() and np.isfinite(t).all()):
        raise ValueError("nodes contain NaN/inf values")
    if np.any(np.diff(t) <= 0):
        raise ValueError("nodes_t must be strictly increasing")
    if not (t.min() >= -1e-12 and t.max() < 1.0):
        raise ValueError(f"nodes_t must lie in [0, 1), got [{t.min()}, {t.max()}]")
    return xy, t


def evaluate_output_grid(q: int) -> np.ndarray:
    """Uniform periodic evaluation parameters: q points on [0, 1), no duplicated end."""
    if int(q) < 3:
        raise ValueError(f"q must be >= 3, got {q}")
    return np.linspace(0.0, 1.0, int(q), endpoint=False)


def _close_periodic(xy: np.ndarray, t: np.ndarray):
    """Append the first node at t = 1 (the loop closes; node 1 is not re-used as a knot)."""
    return np.vstack([xy, xy[:1]]), np.concatenate([t, [1.0]])


def periodic_linear_interpolation(nodes_xy, nodes_t, q: int = DEFAULT_Q) -> np.ndarray:
    """Periodic piecewise-linear interpolation through the sampling nodes."""
    xy, t = _check_nodes(nodes_xy, nodes_t)
    cx, ct = _close_periodic(xy, t)
    ts = evaluate_output_grid(q)
    return np.column_stack([np.interp(ts, ct, cx[:, 0]),
                            np.interp(ts, ct, cx[:, 1])])


def temp_scipy_periodic_cubic_spline(nodes_xy, nodes_t,
                                     q: int = DEFAULT_Q) -> np.ndarray:
    """TEMPORARY reference spline: ``scipy.interpolate.CubicSpline(bc_type='periodic')``.

    Labelled ``TEMP_SciPy_Periodic_Spline`` everywhere it is used. Member B owns the
    group's self-implemented (LU-based) periodic cubic spline solver; this prototype only
    proves that module D's evaluation pipeline works on a smooth periodic curve. It must
    never be reported as B's solver or compared against it as if it were.
    """
    try:
        from scipy.interpolate import CubicSpline
    except ImportError as exc:                             # pragma: no cover
        raise RuntimeError(
            "SciPy is not installed, so TEMP_SciPy_Periodic_Spline cannot run. "
            "Install scipy (see requirements.txt) or use D_LIN_Periodic_Linear.") from exc
    xy, t = _check_nodes(nodes_xy, nodes_t)
    cx, ct = _close_periodic(xy, t)
    cs = CubicSpline(ct, cx, bc_type="periodic")
    return np.asarray(cs(evaluate_output_grid(q)), dtype=np.float64)


def reconstruct(method: str, nodes_xy, nodes_t, q: int = DEFAULT_Q) -> np.ndarray:
    """Dispatch used by the pilot (and later by member B / E implementations)."""
    if method == METHOD_LINEAR:
        return periodic_linear_interpolation(nodes_xy, nodes_t, q)
    if method == METHOD_TEMP_SPLINE:
        return temp_scipy_periodic_cubic_spline(nodes_xy, nodes_t, q)
    raise KeyError(
        f"unknown method '{method}'. Prototypes: {list(PROTOTYPE_METHODS)}. "
        "Register official member implementations with "
        "src.integration.register_method(method_id, callable).")
