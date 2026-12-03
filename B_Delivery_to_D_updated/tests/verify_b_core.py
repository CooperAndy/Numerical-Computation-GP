"""Run E0 with python -m tests.verify_b_core from the project directory.

Substantial AI assistance: OpenAI Codex helped write the checks and reporting.
SciPy is used here only as an independent reference for the fitted spline.
"""

import platform

import numpy as np
import scipy
from scipy.interpolate import CubicSpline

from src.linear_system import lu_factor, lu_solve
from src.periodic_spline import (
    _evaluate_piece,
    assemble_periodic_system,
    fit_periodic_spline,
)


def check_pivoted_lu():
    # Chapter 3, pp. 36–39. The second swap moves existing L multipliers.
    matrix = np.array([[2, 1, 5], [4, 4, -4], [1, 3, 1]], dtype=float)
    rhs = np.array([[5, 4], [0, 12], [6, 7]], dtype=float)
    expected = np.array([[-1, 1], [2, 2], [1, 0]], dtype=float)
    factors = lu_factor(matrix)
    np.testing.assert_array_equal(factors.permutation, [1, 2, 0])
    lower = np.eye(3) + np.tril(factors.packed, -1)
    upper = np.triu(factors.packed)
    solution = lu_solve(factors, rhs)
    np.testing.assert_allclose(solution, expected, atol=1e-12, rtol=0)
    np.testing.assert_allclose(lu_solve(factors, rhs[:, 0]), expected[:, 0],
                               atol=1e-12, rtol=0)
    np.testing.assert_array_equal(matrix, [[2, 1, 5], [4, 4, -4], [1, 3, 1]])
    np.testing.assert_array_equal(rhs, [[5, 4], [0, 12], [6, 7]])
    factor_error = np.linalg.norm(matrix[factors.permutation] - lower @ upper, np.inf)
    residual = np.max(np.abs(matrix @ solution - rhs), axis=0)
    assert factor_error <= 1e-12 and np.all(residual <= 1e-12)
    np.testing.assert_array_equal(lu_solve(lu_factor([[1e-30]]), [2e-30]), [2])
    print(f"LU lecture example: ||PA-LU||inf={factor_error:.3e}, "
          f"RHS residuals=({residual[0]:.3e}, {residual[1]:.3e})")


def check_hand_splines():
    # Chapter 4, p. 41. Check raw evaluation on the first natural spline piece.
    natural_piece = np.array([[3], [-7], [0], [2]], dtype=float)
    for derivative, expected in enumerate((-0.25, -5.5, 6.0)):
        np.testing.assert_array_equal(_evaluate_piece(natural_piece, 0.5, derivative),
                                      [expected])

    # For the periodic diamond, h=1/4 and A has diagonal 1 and neighbors 1/4.
    # Therefore A*points=points, and the right-hand side is -48*points.
    knots = np.arange(4) / 4
    points = np.array([[1, 0], [0, 1], [-1, 0], [0, -1]], dtype=float)
    matrix, rhs, _, _ = assemble_periodic_system(knots, points)
    np.testing.assert_array_equal(
        matrix, [[1, .25, 0, .25], [.25, 1, .25, 0],
                 [0, .25, 1, .25], [.25, 0, .25, 1]]
    )
    np.testing.assert_array_equal(rhs, -48 * points)
    spline = fit_periodic_spline(knots, points)
    np.testing.assert_allclose(spline.second_derivatives, -48 * points,
                               atol=1e-12, rtol=0)
    for derivative, expected in enumerate(([.6875, .6875], [-4.5, 4.5], [-24, -24])):
        np.testing.assert_allclose(spline.evaluate(0.125, derivative), expected,
                                   atol=1e-12, rtol=0)
    print("Hand checks: Chapter 4 natural piece and periodic diamond passed")


def check_curve(name, knots, points):
    spline = fit_periodic_spline(knots, points)
    reference = CubicSpline(np.r_[knots, knots[0] + 1], np.vstack((points, points[0])),
                            axis=0, bc_type="periodic")
    query = knots[0] + (np.arange(4096) + 0.5) / 4096
    values = spline.evaluate(query)
    assert np.all(np.isfinite(values))
    node_error = np.max(np.linalg.norm(spline.evaluate(knots) - points, axis=1))
    reference_error = np.max(np.linalg.norm(values - reference(query), axis=1))
    assert node_error <= 1e-10 and reference_error <= 1e-9
    for derivative in (1, 2):
        np.testing.assert_allclose(spline.evaluate(query, derivative),
                                   reference(query, nu=derivative), atol=1e-9, rtol=1e-8)

    # Take the end of each raw piece and the start of the next raw piece.
    # The last pair crosses the seam. Neither evaluation wraps a parameter.
    all_jumps = []
    seam_jumps = []
    for derivative in range(3):
        left = _evaluate_piece(spline.coefficients, spline.widths, derivative)
        right = _evaluate_piece(np.roll(spline.coefficients, -1, axis=0), 0, derivative)
        jump = np.abs(left - right)
        tolerance = 1e-10 + 1e-8 * np.maximum(1, np.maximum(np.abs(left), np.abs(right)))
        assert np.all(np.isfinite(jump))
        assert np.all(jump <= (1e-10 if derivative == 0 else tolerance))
        all_jumps.append(jump.max())
        seam_jumps.append(jump[-1].max())

    matrix, rhs, _, _ = assemble_periodic_system(knots, points)
    second = spline.second_derivatives
    residual = np.max(np.abs(matrix @ second - rhs), axis=0)
    scale = np.linalg.norm(matrix, np.inf) * np.max(np.abs(second), axis=0)
    scale += np.max(np.abs(rhs), axis=0)
    active = scale != 0
    assert np.all(residual[~active] == 0)
    ratios = residual[active] / scale[active]
    assert np.all(ratios <= 1e-12)
    eta = ", ".join(f"{r/s:.3e}" if s != 0 else "zero system"
                    for r, s in zip(residual, scale))
    print(f"{name} (m={knots.size}): node={node_error:.3e}, SciPy={reference_error:.3e}, "
          f"residual=({residual[0]:.3e}, {residual[1]:.3e}), eta=({eta})")
    print("  all joins C0/C1/C2  " + "  ".join(f"{j:.3e}" for j in all_jumps))
    print("  seam only C0/C1/C2  " + "  ".join(f"{j:.3e}" for j in seam_jumps))


def check_query_and_input_errors():
    t = np.arange(8) / 8
    points = np.c_[np.cos(2 * np.pi * t), np.sin(2 * np.pi * t)]
    spline = fit_periodic_spline(t, points)
    shifted = fit_periodic_spline(t + 0.35, points)
    query = np.array([-1.35, -0.25, 0, 0.1, 0.3, 0.75, 1, 1.5])
    for derivative in range(3):
        expected = np.stack([spline.evaluate(value % 1, derivative) for value in query])
        np.testing.assert_allclose(spline.evaluate(query, derivative), expected,
                                   atol=1e-10, rtol=1e-12)
        np.testing.assert_allclose(shifted.evaluate(query + 0.35, derivative), expected,
                                   atol=1e-10, rtol=1e-12)
    assert spline.evaluate([]).shape == (0, 2)
    assert spline.evaluate(0).shape == (2,)
    shifted_boundary = fit_periodic_spline(t + 0.4, points)
    for derivative in range(3):
        np.testing.assert_array_equal(shifted_boundary.evaluate(0.4, derivative),
                                      shifted_boundary.evaluate(1.4, derivative))
    invalid = [
        (ValueError, lu_factor, ([[1, 2]],)),
        (ValueError, lu_factor, ([[np.nan]],)),
        (ValueError, lu_factor, ([[1 + 2j]],)),
        (np.linalg.LinAlgError, lu_factor, ([[0, 1], [0, 2]],)),
        (np.linalg.LinAlgError, lu_factor, ([[1, 2], [2, 4]],)),
        (ValueError, lu_solve, (lu_factor(np.eye(2)), [1])),
        (ValueError, lu_solve, (lu_factor(np.eye(2)), [1, np.inf])),
        (ValueError, fit_periodic_spline, (t[:3], points[:3])),
        (ValueError, fit_periodic_spline, (np.r_[0, t[:-1]], points)),
        (ValueError, fit_periodic_spline, (t[::-1], points)),
        (ValueError, fit_periodic_spline, (np.r_[t, 1], np.vstack((points, points[0])))),
        (ValueError, fit_periodic_spline, (t, np.vstack((points[:-1], points[0])))),
        (ValueError, fit_periodic_spline, (t, points[:, 0])),
        (ValueError, fit_periodic_spline, (t, points * np.nan)),
        (ValueError, spline.evaluate, ([0.3, 0.1],)),
        (ValueError, spline.evaluate, ([0, np.inf],)),
        (ValueError, spline.evaluate, ([0.3], 3)),
    ]
    for error, function, arguments in invalid:
        with np.testing.assert_raises(error):
            function(*arguments)
    print(f"Periodic query wrapping and {len(invalid)} invalid input cases passed")


def main():
    print(f"E0 | Python {platform.python_version()} | NumPy {np.__version__} | "
          f"SciPy {scipy.__version__}")
    check_pivoted_lu()
    check_hand_splines()
    uniform = np.arange(16) / 16
    angle = 2 * np.pi * uniform
    check_curve("constant x", uniform, np.c_[np.ones_like(uniform), uniform])
    check_curve("circle", uniform, np.c_[np.cos(angle), np.sin(angle)])
    check_curve("ellipse", uniform, np.c_[2 * np.cos(angle), np.sin(angle)])
    nonuniform = uniform + 0.5 * np.sin(angle) / (2 * np.pi)
    angle = 2 * np.pi * nonuniform
    check_curve("nonuniform ellipse", nonuniform, np.c_[2 * np.cos(angle), np.sin(angle)])
    largest = np.arange(256) / 256
    angle = 2 * np.pi * largest
    check_curve("ellipse at largest planned node count", largest,
                np.c_[2 * np.cos(angle), np.sin(angle)])
    check_query_and_input_errors()
    print("E0 passed")


if __name__ == "__main__":
    main()
