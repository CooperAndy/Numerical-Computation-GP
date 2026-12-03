"""C's E0 independent review of B's LU/periodic spline core.

Does not call B's own verification script as a substitute for independent tests.
Uses a separately assembled cyclic matrix, an exact small hand-check case,
SciPy's interpolation implementation for an external comparison, and raw
polynomial left/right limits across all joints, including the periodic seam.

Substantially AI-assisted (OpenAI GPT-6, 2026-11-17); C must review and verify.
"""
from __future__ import annotations
import csv
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline
from project_paths import configure_b_path
from experiments.analytic import ellipse, circle, midpoint_query


def independently_assemble_system(t, points):
    """Reference assembly written directly from periodic spline equations.

    For row i, h_(i-1)*M_(i-1) + 2(h_(i-1)+h_i)*M_i + h_i*M_(i+1)
    = 6*( (p_(i+1)-p_i)/h_i - (p_i-p_(i-1))/h_(i-1) ).
    """
    t = np.asarray(t, dtype=float)
    p = np.asarray(points, dtype=float)
    m = len(t)
    widths = np.r_[np.diff(t), t[0] + 1.0 - t[-1]]
    A = np.zeros((m, m), dtype=float)
    b = np.zeros((m, 2), dtype=float)
    for i in range(m):
        l, r = (i-1) % m, (i+1) % m
        A[i, l] = widths[l]
        A[i, i] = 2.0 * (widths[l] + widths[i])
        A[i, r] = widths[i]
        b[i] = 6.0*((p[r]-p[i])/widths[i] - (p[i]-p[l])/widths[l])
    return A, b


def raw_piece_end(coeffs, widths, derivative):
    """Evaluate right endpoint of each ORIGINAL piece, without wrapping."""
    a, b, c, d = coeffs[:,0,:], coeffs[:,1,:], coeffs[:,2,:], coeffs[:,3,:]
    h = widths[:, None]
    if derivative == 0:
        return a + h*(b + h*(c + h*d))
    if derivative == 1:
        return b + h*(2*c + h*3*d)
    if derivative == 2:
        return 2*c + h*6*d
    raise ValueError('derivative must be 0,1,2')


def raw_piece_start(coeffs, derivative):
    if derivative == 0:
        return coeffs[:,0,:]
    if derivative == 1:
        return coeffs[:,1,:]
    if derivative == 2:
        return 2 * coeffs[:,2,:]
    raise ValueError('derivative must be 0,1,2')


def check_one_case(name, knots, points):
    from src.periodic_spline import fit_periodic_spline, assemble_periodic_system
    spline = fit_periodic_spline(knots, points)
    A, b = independently_assemble_system(knots, points)
    actual_A, actual_b, actual_h, _ = assemble_periodic_system(knots, points)
    matrix_diff = np.max(np.abs(A - actual_A))
    rhs_diff = np.max(np.abs(b - actual_b))
    if matrix_diff > 2e-13 or rhs_diff > 1e-11:
        raise AssertionError(f'{name}: independent cyclic matrix differs from B assembly')
    # These references use the same mathematical periodic constraints, NOT B's fit.
    ref = CubicSpline(np.r_[knots, knots[0] + 1.0],
                      np.vstack([points, points[0]]), axis=0, bc_type='periodic')
    query = midpoint_query(4096)
    actual = spline.evaluate(query)
    position_diff = float(np.max(np.linalg.norm(actual-ref(query), axis=1)))
    nodes_err = float(np.max(np.linalg.norm(spline.evaluate(knots)-points, axis=1)))
    if nodes_err > 1e-10 or position_diff > 1e-9:
        raise AssertionError(f'{name}: node or SciPy comparison failed')
    derivative_diffs = []
    for order in (1,2):
        v = spline.evaluate(query, derivative=order)
        vr = ref(query, nu=order)
        if not np.allclose(v, vr, rtol=1e-8, atol=1e-9):
            raise AssertionError(f'{name}: SciPy derivative {order} mismatch')
        derivative_diffs.append(float(np.max(np.abs(v-vr))))
    jumps, seam_jumps = [], []
    for order in (0,1,2):
        left = raw_piece_end(spline.coefficients, spline.widths, order)
        right = np.roll(raw_piece_start(spline.coefficients, order),-1,axis=0)
        diffs = np.abs(left-right)
        allowed = 1e-10 if order == 0 else (
            1e-10+1e-8*np.maximum(1,np.maximum(np.abs(left),np.abs(right))))
        if not np.all(diffs <= allowed):
            raise AssertionError(f'{name}: C{order} seam/interior discontinuity')
        jumps.append(float(np.max(diffs)))
        seam_jumps.append(float(np.max(diffs[-1])))
    M = spline.second_derivatives
    residual_cols = np.max(np.abs(A@M-b), axis=0)
    scales = np.linalg.norm(A,np.inf)*np.max(np.abs(M),axis=0) + np.max(np.abs(b),axis=0)
    eta_cols = np.divide(residual_cols, scales, out=np.zeros_like(residual_cols), where=scales!=0)
    if np.any(eta_cols > 1e-12) or np.any(residual_cols[scales==0]!=0):
        raise AssertionError(f'{name}: backward error too large')
    return dict(case=name, m=len(knots), max_matrix_diff=matrix_diff,
                max_rhs_diff=rhs_diff, max_node_error=nodes_err,
                scipy_max_position_diff=position_diff,
                scipy_max_d1_component_diff=derivative_diffs[0],
                scipy_max_d2_component_diff=derivative_diffs[1],
                max_C0_jump=jumps[0], max_C1_jump=jumps[1], max_C2_jump=jumps[2],
                seam_C0_jump=seam_jumps[0], seam_C1_jump=seam_jumps[1],
                seam_C2_jump=seam_jumps[2],
                residual_inf_x=float(residual_cols[0]), residual_inf_y=float(residual_cols[1]),
                backward_error_x=float(eta_cols[0]), backward_error_y=float(eta_cols[1]),
                status='passed')


def verify_hand_case_and_pivot():
    from src.linear_system import lu_factor, lu_solve
    from src.periodic_spline import fit_periodic_spline
    A = np.array([[2,1,5],[4,4,-4],[1,3,1]],dtype=float)
    b = np.array([[5,4],[0,12],[6,7]],dtype=float)
    expected = np.array([[-1,1],[2,2],[1,0]],dtype=float)
    fac = lu_factor(A)
    L = np.eye(3)+np.tril(fac.packed,-1)
    U = np.triu(fac.packed)
    if not np.array_equal(fac.permutation,[1,2,0]):
        raise AssertionError('LU pivot order unexpected')
    if np.linalg.norm(A[fac.permutation]-L@U,np.inf) > 1e-12:
        raise AssertionError('PA != LU')
    if not np.allclose(lu_solve(fac,b),expected,rtol=0,atol=1e-12):
        raise AssertionError('LU two RHS solution mismatch')
    t = np.arange(4)/4
    diamond = np.array([[1,0],[0,1],[-1,0],[0,-1]],dtype=float)
    s = fit_periodic_spline(t,diamond)
    if not np.allclose(s.second_derivatives, -48*diamond,rtol=0,atol=1e-12):
        raise AssertionError('4-knot periodic diamond exact M test failed')
    if not np.allclose(s.evaluate(0.125),[.6875,.6875],rtol=0,atol=1e-12):
        raise AssertionError('4-knot diamond polynomial evaluation failed')
    return {'pivot_permutation': fac.permutation.tolist(),
            'pa_minus_lu_inf': float(np.linalg.norm(A[fac.permutation]-L@U,np.inf)),
            'diamond_second_derivative_error': float(np.max(np.abs(s.second_derivatives+48*diamond))),
            'diamond_midpoint_position': s.evaluate(0.125).tolist(), 'status':'passed'}


def run_independent_verification(results_dir,b_dir=None):
    configure_b_path(b_dir)
    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    import json
    hand=verify_hand_case_and_pivot()
    (results_dir/'e0_hand_and_lu.json').write_text(json.dumps(hand,indent=2)+'\n',encoding='utf-8')
    t = np.arange(16,dtype=float)/16
    curved_t = t + 0.5*np.sin(2*np.pi*t)/(2*np.pi)
    cases = [
        ('circle_m16', t, circle(t)),
        ('ellipse_m16', t, ellipse(t)),
        ('nonuniform_ellipse_m16', curved_t, ellipse(curved_t)),
        ('ellipse_m128', np.arange(128,dtype=float)/128,
         ellipse(np.arange(128,dtype=float)/128)),
    ]
    rows = [check_one_case(name,knots,points) for name,knots,points in cases]
    with (results_dir/'e0_independent_checks.csv').open('w',encoding='utf-8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    for r in rows:
        print(f"E0 {r['case']:26s} nodes={r['max_node_error']:.2e} "
              f"SciPy={r['scipy_max_position_diff']:.2e} "
              f"seamC2={r['seam_C2_jump']:.2e} PASS")
    return rows
