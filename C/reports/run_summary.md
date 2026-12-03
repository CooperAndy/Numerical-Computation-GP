# C experiment run summary (generated, not a final report)

Run UTC: 2026-12-03T09:07:24.078162+00:00  
B core SHA256: `19b63326a8049972119360f2e029bfddc599b1f9877da6c53837835947466426`  
Python: 3.12.4; NumPy: 1.26.4; SciPy: 1.13.1; Matplotlib: 3.8.4

## E0 independent implementation review

- 4 cases passed: circle_m16, ellipse_m16, nonuniform_ellipse_m16, ellipse_m128.
- Pivoted PA=LU and a 4-knot hand-solvable periodic diamond also passed.
- Checks use independent cyclic matrix assembly, SciPy only as a reference,
  and raw polynomial endpoint limits (not periodic query wrapping).
- Evidence: `results/e0_independent_checks.csv`, `results/e0_hand_and_lu.json`.

## E1 controlled analytic convergence

- Reference curve: C(t)=(2cos(2πt),sin(2πt)).
- Knot counts: [8, 16, 32, 64, 128]. Parameter nodes t_i=i/m; no arc-length reparameterization.
- Query grids q=16384 and q=32768, offset queries t_j=(j+0.5)/q.
- At m=128, spline maximum sampled position error = 3.02475482e-08.
- At m=128, linear maximum sampled position error = 0.000602190497.
- Last observed order: spline 4.00176, linear 1.99887.
- Grid verification (<1% error change, <0.05 order change): PASS.
- Last-order diagnostic ranges (spline 3.7–4.3, linear 1.7–2.3): PASS.
- Evidence: `results/analytic_convergence.csv`, `results/grid_refinement.csv`.
- IMPORTANT: finite-query maxima approximate the continuous error; they are not strict upper bounds.

## Coefficient-system reliability

- Equispaced periodic matrix verified to satisfy κ∞(A) ≤ 3 at tested sizes.
- 2 coordinate systems and a manufactured known-solution check at each m.
- For actual spline RHS, the quantity in `relative_difference_from_numpy_solve`
  is a *cross-solver difference*, NOT an exact forward error.
- Evidence: `results/conditioning.csv`.

## Scope and follow-up

- This C run does not use A's vehicle data and does not replace D's real-mask evaluation.
- The periodic linear interpolation here is an analytic diagnostic; E must own the
  final integrated baseline and its performance accounting.
- A 4th-order interpolation model applies to sufficiently smooth, periodic coordinate
  functions; it is not guaranteed for jagged pixel masks or sharp vehicle corners.
- Validate mathematical claims and cited theorem assumptions before final submission.
- AI-assisted scripts must be declared in the team's AI Use Declaration.
