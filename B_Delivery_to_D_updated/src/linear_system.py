"""Dense partial-pivoted PA=LU and triangular solves.

Substantial AI assistance: OpenAI Codex helped adapt the elimination and
substitution steps from Assignment 3b's palu_gauss.m and Chapter 3, pp. 35–39.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class LUFactors:
    """Packed strict lower triangle of L and upper triangle of U.

    permutation indexes the original rows in their new order, so
    A[permutation] equals L @ U up to rounding. L has a unit diagonal.
    """

    packed: np.ndarray
    permutation: np.ndarray


def lu_factor(matrix):
    """Factor a finite, nonempty real square matrix without modifying it."""
    matrix = np.asarray(matrix)
    if (
        matrix.ndim != 2
        or matrix.shape[0] == 0
        or matrix.shape[0] != matrix.shape[1]
        or matrix.dtype.kind not in "iuf"
    ):
        raise ValueError("matrix must be nonempty, square, and real")
    packed = matrix.astype(np.float64)
    if not np.all(np.isfinite(packed)):
        raise ValueError("matrix must contain finite float64 values")

    n = packed.shape[0]
    permutation = np.arange(n)
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        for k in range(n - 1):
            pivot = k + int(np.argmax(np.abs(packed[k:, k])))
            if packed[pivot, k] == 0.0:
                raise np.linalg.LinAlgError(f"zero pivot in column {k}")
            if pivot != k:
                # Earlier columns already store L multipliers and must move too.
                packed[[k, pivot], :] = packed[[pivot, k], :]
                permutation[[k, pivot]] = permutation[[pivot, k]]
            for i in range(k + 1, n):
                multiplier = packed[i, k] / packed[k, k]
                packed[i, k] = multiplier
                packed[i, k + 1:] -= multiplier * packed[k, k + 1:]
    if packed[-1, -1] == 0.0:
        raise np.linalg.LinAlgError(f"zero pivot in column {n - 1}")
    return LUFactors(packed, permutation)


def lu_solve(factors, rhs):
    """Solve using factors from lu_factor for a real vector or an (n, k) RHS."""
    rhs = np.asarray(rhs)
    packed = factors.packed
    n = packed.shape[0]
    if (
        rhs.ndim not in (1, 2)
        or rhs.shape[0] != n
        or (rhs.ndim == 2 and rhs.shape[1] == 0)
        or rhs.dtype.kind not in "iuf"
    ):
        raise ValueError("rhs must be a real vector or a nonempty matrix with n rows")

    solution = rhs[factors.permutation].astype(np.float64, copy=False)
    if not np.all(np.isfinite(solution)):
        raise ValueError("rhs must contain finite float64 values")
    if solution.ndim == 1:
        solution = solution[:, None]

    with np.errstate(over="raise", invalid="raise", divide="raise"):
        # Forward substitution: replace P rhs with the solution of L Y = P rhs.
        for i in range(n):
            for j in range(i):
                solution[i] -= packed[i, j] * solution[j]
        # Back substitution: replace Y with the solution of U X = Y.
        for i in range(n - 1, -1, -1):
            for j in range(i + 1, n):
                solution[i] -= packed[i, j] * solution[j]
            solution[i] /= packed[i, i]
    return solution[:, 0] if rhs.ndim == 1 else solution
