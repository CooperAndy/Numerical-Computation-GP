"""E1: analytic ellipse convergence using B's actual periodic cubic spline.

Ground truth: C(t)=(2cos(2*pi*t), sin(2*pi*t)), period 1.
Query grid: (j+0.5)/q; it does NOT coincide with knot grid for defaults.
Linear interpolation is a diagnostic reference; E owns the final baseline.

AI-assisted code (OpenAI GPT-6, 2026-11-17); review with the project team.
"""
from __future__ import annotations
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from project_paths import configure_b_path


def ellipse(t):
    """Exact mathematical reference curve (up to floating-point evaluation)."""
    t = np.asarray(t, dtype=np.float64)
    return np.column_stack((2.0 * np.cos(2.0 * np.pi * t), np.sin(2.0 * np.pi * t)))


def circle(t):
    t = np.asarray(t, dtype=np.float64)
    return np.column_stack((np.cos(2.0 * np.pi * t), np.sin(2.0 * np.pi * t)))


def midpoint_query(q):
    if q < 2:
        raise ValueError('q must be >=2')
    return (np.arange(q, dtype=np.float64) + 0.5) / q


def periodic_linear(t, points, query):
    """Periodic piecewise linear interpolation; no SciPy/NumPy interp wrapper.

    General strictly increasing t in [0,1), with the closing segment included.
    """
    t = np.asarray(t, dtype=np.float64)
    points = np.asarray(points, dtype=np.float64)
    query = np.asarray(query, dtype=np.float64)
    if t.ndim != 1 or points.shape != (len(t), 2):
        raise ValueError('incompatible t / points shapes')
    if not (0 <= t[0] < 1) or np.any(np.diff(t) <= 0) or t[-1] >= 1:
        raise ValueError('invalid periodic knot grid')
    u = np.mod(query - t[0], 1.0) + t[0]
    i = np.searchsorted(t, u, side='right') - 1
    following = (i + 1) % len(t)
    t_right = np.where(following == 0, t[0] + 1.0, t[following])
    w = ((u - t[i]) / (t_right - t[i]))[:, None]
    return points[i] * (1.0 - w) + points[following] * w


def max_position_error(approx, exact):
    """Finite-grid maximum of the Euclidean (2-norm) position error."""
    return float(np.max(np.linalg.norm(approx - exact, axis=1)))


def observed_order(error_old, error_new):
    if error_old <= 0 or error_new <= 0:
        return float('nan')
    return float(np.log2(error_old / error_new))


def _write_csv(path, rows, fields):
    with Path(path).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_analytic(results_dir, figures_dir, ms=(8, 16, 32, 64, 128), q=16384,
                 b_dir=None, draw=True):
    """Run the controlled E1 experiment and save inspectable output.

    Returns (convergence_rows, refinement_rows). Grid-check thresholds are
    developer-plan diagnostics (<1% relative error change, <.05 order change).
    Violations are reported, never silently dropped or edited away.
    """
    configure_b_path(b_dir)
    from src.periodic_spline import fit_periodic_spline
    ms = tuple(int(x) for x in ms)
    if len(ms) < 2 or any(m < 4 for m in ms) or any(ms[i + 1] != 2 * ms[i] for i in range(len(ms)-1)):
        raise ValueError('ms must be increasing consecutive doublings, >=4')
    if q < 2 * max(ms) or q % max(ms):
        raise ValueError('q must be divisible by largest m and at least 2*m')
    results_dir, figures_dir = Path(results_dir), Path(figures_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    query = midpoint_query(q)
    fine_query = midpoint_query(2*q)
    exact, fine_exact = ellipse(query), ellipse(fine_query)
    rows, grid_rows = [], []
    previous, previous_fine = None, None
    curves_for_preview = {}
    for m in ms:
        knots = np.arange(m, dtype=np.float64) / m
        points = ellipse(knots)
        spline = fit_periodic_spline(knots, points)
        reconstructed = spline.evaluate(query)
        reconstructed_fine = spline.evaluate(fine_query)
        line = periodic_linear(knots, points, query)
        line_fine = periodic_linear(knots, points, fine_query)
        spline_err = max_position_error(reconstructed, exact)
        spline_fine_err = max_position_error(reconstructed_fine, fine_exact)
        linear_err = max_position_error(line, exact)
        linear_fine_err = max_position_error(line_fine, fine_exact)
        p_spline = observed_order(previous['spline'], spline_err) if previous else float('nan')
        p_linear = observed_order(previous['linear'], linear_err) if previous else float('nan')
        p_spline_fine = observed_order(previous_fine['spline'], spline_fine_err) if previous_fine else float('nan')
        p_linear_fine = observed_order(previous_fine['linear'], linear_fine_err) if previous_fine else float('nan')
        rel_spline = abs(spline_fine_err - spline_err) / spline_fine_err
        rel_linear = abs(linear_fine_err - linear_err) / linear_fine_err
        change_p_spline = abs(p_spline_fine-p_spline) if previous else float('nan')
        change_p_linear = abs(p_linear_fine-p_linear) if previous else float('nan')
        grid_pass = (rel_spline < 0.01 and rel_linear < 0.01 and
                     (previous is None or (change_p_spline < 0.05 and change_p_linear < 0.05)))
        rows.append({
            'm': m, 'h': 1.0/m, 'q': q, 'max_position_error_spline': spline_err,
            'max_position_error_linear': linear_err, 'observed_order_spline': p_spline,
            'observed_order_linear': p_linear, 'E_spline_times_m4': spline_err*m**4,
            'E_linear_times_m2': linear_err*m**2,
        })
        grid_rows.append({
            'm': m, 'q': q, 'q_doubled': 2*q,
            'E_spline_q': spline_err, 'E_spline_2q': spline_fine_err,
            'rel_change_spline': rel_spline,
            'E_linear_q': linear_err, 'E_linear_2q': linear_fine_err,
            'rel_change_linear': rel_linear,
            'order_spline_q': p_spline, 'order_spline_2q': p_spline_fine,
            'abs_order_change_spline': change_p_spline,
            'order_linear_q': p_linear, 'order_linear_2q': p_linear_fine,
            'abs_order_change_linear': change_p_linear,
            'grid_check_pass': grid_pass,
        })
        if m == 16:
            curves_for_preview = dict(t=query, exact=exact, spline=reconstructed,
                                      linear=line, nodes=points)
        previous = {'spline': spline_err, 'linear': linear_err}
        previous_fine = {'spline': spline_fine_err, 'linear': linear_fine_err}
        print(f'E1 m={m:3d} spline={spline_err:.9e} linear={linear_err:.9e} '
              f'p_spline={p_spline:.4f} p_linear={p_linear:.4f} '
              f'grid={"PASS" if grid_pass else "CHECK"}')
    _write_csv(results_dir/'analytic_convergence.csv', rows, list(rows[0]))
    _write_csv(results_dir/'grid_refinement.csv', grid_rows, list(grid_rows[0]))
    if draw:
        x = np.asarray(ms, dtype=float)
        spline_e = np.asarray([r['max_position_error_spline'] for r in rows])
        linear_e = np.asarray([r['max_position_error_linear'] for r in rows])
        fig, ax = plt.subplots(figsize=(8.0, 5.0))
        ax.loglog(x, spline_e, 'o-', label='B periodic cubic spline')
        ax.loglog(x, linear_e, 's-', label='Periodic linear (diagnostic)')
        ax.loglog(x, spline_e[0]*(x[0]/x)**4, '--', label=r'Reference $m^{-4}$')
        ax.loglog(x, linear_e[0]*(x[0]/x)**2, ':', label=r'Reference $m^{-2}$')
        ax.set(xlabel='Number of distinct knots m', ylabel='Max 2D position error (units)',
               title=f'Analytic ellipse convergence (q={q}, midpoint query grid)')
        ax.grid(True, which='both', alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(figures_dir/'analytic_convergence.png', dpi=180)
        plt.close(fig)
        if curves_for_preview:
            d = curves_for_preview
            fig, ax = plt.subplots(figsize=(8.0, 4.7))
            ax.plot(d['exact'][:, 0], d['exact'][:, 1], label='Exact ellipse', lw=2)
            ax.plot(d['spline'][:, 0], d['spline'][:, 1], '--', label='B spline (m=16)')
            ax.plot(d['linear'][:, 0], d['linear'][:, 1], ':', label='Periodic linear')
            ax.scatter(d['nodes'][:, 0], d['nodes'][:, 1], s=16, label='Input knots', zorder=4)
            ax.set_aspect('equal', adjustable='box')
            ax.set(xlabel='x', ylabel='y', title='Reconstruction on an exact analytic curve')
            ax.legend(loc='best')
            ax.grid(alpha=.25)
            fig.tight_layout()
            fig.savefig(figures_dir/'ellipse_overlay_m16.png', dpi=180)
            plt.close(fig)
    return rows, grid_rows
