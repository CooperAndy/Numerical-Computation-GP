"""Periodic parametric cubic splines for normalized closed contours.

Substantial AI assistance: OpenAI Codex helped derive the periodic extension
of Chapter 4 (§4.3) and implement its matrix assembly and polynomial evaluator.
"""

from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from .linear_system import lu_factor, lu_solve


def assemble_periodic_system(t, points):
    """Return (A, rhs, widths, slopes) for period 1 and m distinct, ordered knots.

    t has shape (m,), starts in [0, 1), and spans less than one period.
    points has shape (m, 2). Supply the first contour point only once.
    """
    t = np.asarray(t)
    points = np.asarray(points)
    if t.ndim != 1 or t.size < 4 or t.dtype.kind not in "iuf":
        raise ValueError("t must be a real vector with at least four knots")
    if points.shape != (t.size, 2) or points.dtype.kind not in "iuf":
        raise ValueError("points must be real with shape (m, 2)")
    t = t.astype(np.float64, copy=False)
    points = points.astype(np.float64, copy=False)
    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(points)):
        raise ValueError("knots and points must be finite")
    if not (0.0 <= t[0] < 1.0 and t[-1] < t[0] + 1.0):
        raise ValueError("start in [0, 1) and omit the endpoint t[0] + 1")
    if np.any(t[1:] <= t[:-1]):
        raise ValueError("knots must be strictly increasing")

    rows = np.arange(t.size)
    prev = np.roll(rows, 1)
    following = np.roll(rows, -1)
    if np.any(np.all(points == points[following], axis=1)):
        raise ValueError("consecutive contour points including the closing pair must differ")

    widths = np.diff(np.append(t, t[0] + 1.0))
    matrix = np.zeros((t.size, t.size), dtype=np.float64)
    matrix[rows, prev] = widths[prev]
    matrix[rows, rows] = 2.0 * (widths[prev] + widths)
    matrix[rows, following] = widths
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        slopes = (points[following] - points) / widths[:, None]
        rhs = 6.0 * (slopes - slopes[prev])
    return matrix, rhs, widths, slopes


def build_coefficients(points, widths, slopes, second_derivatives):
    """Return (m, 4, 2) coefficients in ascending powers of t - t_i.

    Use the widths and slopes from assemble_periodic_system and the solved
    (m, 2) array of second derivatives.
    """
    following = np.roll(second_derivatives, -1, axis=0)
    h = widths[:, None]
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        linear = slopes - (h / 6.0) * (2.0 * second_derivatives + following)
        quadratic = second_derivatives / 2.0
        cubic = (following - second_derivatives) / (6.0 * h)
    return np.stack((points, linear, quadratic, cubic), axis=1)


def _evaluate_piece(coefficients, offset, derivative):
    """Evaluate raw local coefficients at offsets, including either endpoint."""
    a, b, c, d = np.moveaxis(coefficients, -2, 0)
    u = np.asarray(offset)[..., None]
    if derivative == 0:
        return ((d * u + c) * u + b) * u + a
    if derivative == 1:
        return ((3.0 * d) * u + 2.0 * c) * u + b
    return (6.0 * d) * u + 2.0 * c


@dataclass(frozen=True)
class PeriodicSpline:
    knots: np.ndarray
    widths: np.ndarray
    coefficients: np.ndarray
    second_derivatives: np.ndarray
    solver: ClassVar[str] = "dense_palu_partial_pivot"

    def evaluate(self, query, derivative=0):
        """Evaluate C, C', or C'' at finite nondecreasing parameters.

        A scalar returns (2,). A vector returns (q, 2). Queries are periodic.
        """
        if derivative not in (0, 1, 2):
            raise ValueError("derivative must be 0, 1, or 2")
        query = np.asarray(query)
        if query.ndim > 1 or query.dtype.kind not in "iuf":
            raise ValueError("query must be a real scalar or vector")
        scalar = query.ndim == 0
        wrapped = np.atleast_1d(query).astype(np.float64)
        if not np.all(np.isfinite(wrapped)) or np.any(wrapped[1:] < wrapped[:-1]):
            raise ValueError("queries must be finite and nondecreasing")

        start = self.knots[0]
        end = start + 1.0
        at_end = wrapped == end
        outside = (wrapped < start) | (wrapped > end)
        wrapped[outside] = (wrapped[outside] - start) % 1.0 + start
        wrapped[at_end | (wrapped >= end)] = start

        if np.any(wrapped[1:] < wrapped[:-1]):
            # A query spanning the seam can lose its order after wrapping.
            intervals = np.searchsorted(self.knots, wrapped, side="right") - 1
        else:
            intervals = np.empty(wrapped.size, dtype=np.intp)
            segment = 0
            for i, value in enumerate(wrapped):
                while segment + 1 < self.knots.size and value >= self.knots[segment + 1]:
                    segment += 1
                intervals[i] = segment

        with np.errstate(over="raise", invalid="raise"):
            result = _evaluate_piece(
                self.coefficients[intervals], wrapped - self.knots[intervals], derivative
            )
        return result[0] if scalar else result


def fit_periodic_spline(t, points):
    """Fit both coordinates with one dense factorization and two RHS columns."""
    matrix, rhs, widths, slopes = assemble_periodic_system(t, points)
    second_derivatives = lu_solve(lu_factor(matrix), rhs)
    points = np.asarray(points, dtype=np.float64)
    coefficients = build_coefficients(points, widths, slopes, second_derivatives)
    return PeriodicSpline(np.array(t, dtype=np.float64), widths, coefficients, second_derivatives)
