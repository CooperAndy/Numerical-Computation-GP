"""Official periodic piecewise-linear baseline owned by member E.

The implementation mirrors the public contract of member B's periodic spline:
knots are distinct and strictly increasing over one unit period, the first point
is supplied once, and vector queries must be nondecreasing.  Official output
grids use q distinct values on [0, 1), so the endpoint is never duplicated.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _validate_inputs(knots, points) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    t = np.asarray(knots)
    xy = np.asarray(points)
    if t.ndim != 1 or t.size < 3 or t.dtype.kind not in "iuf":
        raise ValueError("knots must be a real vector with at least three entries")
    if xy.shape != (t.size, 2) or xy.dtype.kind not in "iuf":
        raise ValueError("points must be real with shape (m, 2)")
    t = t.astype(np.float64, copy=False)
    xy = xy.astype(np.float64, copy=False)
    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(xy)):
        raise ValueError("knots and points must be finite")
    if not (0.0 <= t[0] < 1.0 and t[-1] < t[0] + 1.0):
        raise ValueError("knots must start in [0, 1) and omit the periodic endpoint")
    if np.any(t[1:] <= t[:-1]):
        raise ValueError("knots must be strictly increasing")
    following = np.roll(xy, -1, axis=0)
    if np.any(np.all(xy == following, axis=1)):
        raise ValueError("consecutive points, including the closing pair, must differ")
    widths = np.diff(np.append(t, t[0] + 1.0))
    return t, xy, widths


@dataclass(frozen=True)
class PeriodicLinear:
    """A fitted periodic piecewise-linear parametric curve."""

    knots: np.ndarray
    points: np.ndarray
    widths: np.ndarray
    method: str = "E_Periodic_Linear"

    def evaluate(self, query):
        """Evaluate at a scalar or finite nondecreasing vector of parameters.

        For an official sorted grid contained in one period, interval discovery
        is a monotone scan with O(m + q) work.  Queries spanning a wrap boundary
        use searchsorted as a correctness fallback and are not used in timing.
        """
        values = np.asarray(query)
        if values.ndim > 1 or values.dtype.kind not in "iuf":
            raise ValueError("query must be a real scalar or vector")
        scalar = values.ndim == 0
        wrapped = np.atleast_1d(values).astype(np.float64)
        if not np.all(np.isfinite(wrapped)) or np.any(wrapped[1:] < wrapped[:-1]):
            raise ValueError("queries must be finite and nondecreasing")
        if wrapped.size == 0:
            return np.empty((0, 2), dtype=np.float64)

        start = float(self.knots[0])
        end = start + 1.0
        at_end = wrapped == end
        outside = (wrapped < start) | (wrapped > end)
        wrapped[outside] = (wrapped[outside] - start) % 1.0 + start
        wrapped[at_end | (wrapped >= end)] = start

        if np.any(wrapped[1:] < wrapped[:-1]):
            intervals = np.searchsorted(self.knots, wrapped, side="right") - 1
            intervals %= self.knots.size
        else:
            intervals = np.empty(wrapped.size, dtype=np.intp)
            segment = 0
            for index, value in enumerate(wrapped):
                while segment + 1 < self.knots.size and value >= self.knots[segment + 1]:
                    segment += 1
                intervals[index] = segment

        alpha = (wrapped - self.knots[intervals]) / self.widths[intervals]
        left = self.points[intervals]
        right = self.points[(intervals + 1) % self.points.shape[0]]
        result = left + alpha[:, None] * (right - left)
        return result[0] if scalar else result


def fit_periodic_linear(knots, points) -> PeriodicLinear:
    """Validate and store the periodic linear interpolant in O(m) space."""
    t, xy, widths = _validate_inputs(knots, points)
    return PeriodicLinear(t.copy(), xy.copy(), widths)


def reconstruct_periodic_linear(nodes_xy, nodes_t, q: int = 4096) -> np.ndarray:
    """Return q distinct points on [0, 1) for the official D interface."""
    if int(q) != q or int(q) < 3:
        raise ValueError("q must be an integer of at least three")
    t = np.asarray(nodes_t, dtype=np.float64)
    if t.ndim != 1 or t.size == 0 or t[0] != 0.0:
        raise ValueError("official reconstruction requires nodes_t[0] == 0")
    curve = fit_periodic_linear(t, nodes_xy)
    query = np.arange(int(q), dtype=np.float64) / float(q)
    return curve.evaluate(query)
