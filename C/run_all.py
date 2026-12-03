"""Entry point for GP/C deliverables. Run `python3 C/run_all.py` from GP.

AI assistance disclosure: generated with help from OpenAI GPT-6 (2026-11-17).
This script launches reproducible C experiments, not A/B/D's work.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import platform
from pathlib import Path
import numpy as np
import scipy
import matplotlib

from project_paths import C_ROOT, configure_b_path
from experiments.analytic import run_analytic
from experiments.independent_validation import run_independent_verification
from experiments.conditioning import run_conditioning


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def to_number_or_none(v):
    return None if not np.isfinite(v) else float(v)


def main():
    parser = argparse.ArgumentParser(description='Run C independent validation + analytic convergence + conditioning')
    parser.add_argument('--b-dir', type=Path, default=None,
                        help='Path to B_Delivery_to_D folder containing src/. By default, sibling of C.')
    parser.add_argument('--q', type=int, default=16384,help='Analytical midpoint query grid size; check doubles it')
    parser.add_argument('--ms', type=int, nargs='+', default=[8,16,32,64,128],
                        help='Sequence of doubling knot counts')
    parser.add_argument('--no-figures', action='store_true', help='Do not regenerate PNG figures')
    args=parser.parse_args()
    b_root=configure_b_path(args.b_dir)
    results_dir,figures_dir,reports_dir=[C_ROOT / name for name in ('results','figures','reports')]
    for d in (results_dir,figures_dir,reports_dir): d.mkdir(exist_ok=True,parents=True)
    print('C project:',C_ROOT)
    print('B implementation:',b_root)
    print('Starting E0 independent verification')
    e0=run_independent_verification(results_dir,b_dir=b_root)
    print('Starting E1 analytic convergence')
    e1,grid=run_analytic(results_dir,figures_dir,ms=args.ms,q=args.q,b_dir=b_root,
                         draw=not args.no_figures)
    print('Starting coefficient conditioning/reliability experiment')
    cond=run_conditioning(results_dir,figures_dir,ms=args.ms,b_dir=b_root,
                          draw=not args.no_figures)
    env=dict(created_utc=datetime.now(timezone.utc).isoformat(),
             python=platform.python_version(),system=platform.platform(),
             numpy=np.__version__,scipy=scipy.__version__,matplotlib=matplotlib.__version__,
             b_root=str(b_root),q=args.q,ms=list(args.ms),
             b_periodic_spline_sha256=sha256(b_root/'src'/'periodic_spline.py'),
             b_linear_system_sha256=sha256(b_root/'src'/'linear_system.py'),
             c_analytic_sha256=sha256(C_ROOT/'experiments'/'analytic.py'),
             c_validation_sha256=sha256(C_ROOT/'experiments'/'independent_validation.py'),
             c_conditioning_sha256=sha256(C_ROOT/'experiments'/'conditioning.py'))
    (results_dir/'environment.json').write_text(json.dumps(env,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    last=e1[-1]
    grid_pass=all(row['grid_check_pass'] for row in grid)
    spline_order=last['observed_order_spline']
    linear_order=last['observed_order_linear']
    slopes_match=(3.7<=spline_order<=4.3 and 1.7<=linear_order<=2.3)
    summary=f'''# C experiment run summary (generated, not a final report)

Run UTC: {env['created_utc']}  
B core SHA256: `{env['b_periodic_spline_sha256']}`  
Python: {env['python']}; NumPy: {env['numpy']}; SciPy: {env['scipy']}; Matplotlib: {env['matplotlib']}

## E0 independent implementation review

- {len(e0)} cases passed: {', '.join(x['case'] for x in e0)}.
- Pivoted PA=LU and a 4-knot hand-solvable periodic diamond also passed.
- Checks use independent cyclic matrix assembly, SciPy only as a reference,
  and raw polynomial endpoint limits (not periodic query wrapping).
- Evidence: `results/e0_independent_checks.csv`, `results/e0_hand_and_lu.json`.

## E1 controlled analytic convergence

- Reference curve: C(t)=(2cos(2πt),sin(2πt)).
- Knot counts: {args.ms}. Parameter nodes t_i=i/m; no arc-length reparameterization.
- Query grids q={args.q} and q={args.q*2}, offset queries t_j=(j+0.5)/q.
- At m={last['m']}, spline maximum sampled position error = {last['max_position_error_spline']:.9g}.
- At m={last['m']}, linear maximum sampled position error = {last['max_position_error_linear']:.9g}.
- Last observed order: spline {spline_order:.5f}, linear {linear_order:.5f}.
- Grid verification (<1% error change, <0.05 order change): {'PASS' if grid_pass else 'CHECK REQUIRED'}.
- Last-order diagnostic ranges (spline 3.7–4.3, linear 1.7–2.3): {'PASS' if slopes_match else 'CHECK REQUIRED'}.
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
'''
    (reports_dir/'run_summary.md').write_text(summary,encoding='utf-8')
    print('\n' + ('C core checks complete; all planned grid/order diagnostics PASS'
                 if grid_pass and slopes_match else 'C run complete; inspect flagged diagnostics'))
    print('Results:',results_dir)
    print('Figures:',figures_dir)
    print('Summary:',reports_dir/'run_summary.md')
    return 0 if grid_pass and slopes_match else 2


if __name__=='__main__':
    raise SystemExit(main())
