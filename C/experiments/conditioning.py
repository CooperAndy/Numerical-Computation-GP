"""Conditioning, residuals, and manufactured forward-error study for C.

For equispaced t_i=i/m (m>=4), A=h*B with diag(B)=4 and its two
periodic neighbors=1. ||A||_inf=6h and ||A^-1||_inf<=1/(2h), so
kappa_inf(A)<=3. These are matrix-solve statements, NOT contour-noise bounds.

AI-assisted code (OpenAI GPT-6, 2026-11-17); review before submission.
"""
from __future__ import annotations
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from project_paths import configure_b_path
from experiments.analytic import ellipse


def norm_inf(vector):
    """Vector infinity norm, used independently for each coordinate RHS."""
    return float(np.max(np.abs(vector)))


def residual_stats(A, x, b):
    """Numerical residual r=b-A x and normwise backward-error indicator."""
    r = b - A@x
    residual = norm_inf(r)
    denom = float(np.linalg.norm(A,np.inf))*norm_inf(x)+norm_inf(b)
    eta = residual/denom if denom else (0.0 if residual==0 else float('inf'))
    return residual,eta


def run_conditioning(results_dir,figures_dir,ms=(8,16,32,64,128),b_dir=None,draw=True):
    configure_b_path(b_dir)
    from src.linear_system import lu_factor, lu_solve
    from src.periodic_spline import assemble_periodic_system, fit_periodic_spline
    results_dir, figures_dir=Path(results_dir),Path(figures_dir)
    results_dir.mkdir(parents=True,exist_ok=True)
    figures_dir.mkdir(parents=True,exist_ok=True)
    rows=[]
    for m in ms:
        t=np.arange(m,dtype=np.float64)/m
        xy=ellipse(t)
        A,b,_,_=assemble_periodic_system(t,xy)
        spl=fit_periodic_spline(t,xy)
        M=spl.second_derivatives
        cond=float(np.linalg.cond(A,np.inf))
        A_norm=float(np.linalg.norm(A,np.inf))
        if cond>3+1e-10 or not np.isclose(A_norm,6/m,rtol=1e-12,atol=1e-12):
            raise AssertionError('Unexpected uniform periodic matrix condition number')
        Mref=np.linalg.solve(A,b)
        for axis,coord in enumerate('xy'):
            res,eta=residual_stats(A,M[:,axis],b[:,axis])
            rel_ref=norm_inf(M[:,axis]-Mref[:,axis])/norm_inf(Mref[:,axis])
            bound=cond*res/norm_inf(b[:,axis]) if norm_inf(b[:,axis]) else float('nan')
            if eta>1e-12:
                raise AssertionError(f'm={m} {coord}: backward-error check failed')
            rows.append(dict(test='spline_coefficient_system',m=m,coordinate=coord,
                condition_inf=cond,proven_condition_upper_bound=3.0,
                norm_A_inf=A_norm,residual_inf=res,backward_eta=eta,
                relative_forward_known_solution=float('nan'),
                relative_difference_from_numpy_solve=rel_ref,
                kappa_times_relative_residual=bound))
        # Manufactured discrete system: we construct a known exact INPUT vector
        # and its right-hand side by floating-point matrix multiplication. Thus
        # computed solution differences can be measured against known vector.
        Mstar=np.column_stack((np.sin(2*np.pi*t)+0.2*np.cos(4*np.pi*t),
                                0.7*np.cos(2*np.pi*t)+0.1*np.sin(6*np.pi*t)))
        bstar=A@Mstar
        estimated=lu_solve(lu_factor(A),bstar)
        for axis,coord in enumerate('xy'):
            res,eta=residual_stats(A,estimated[:,axis],bstar[:,axis])
            rel_forward=norm_inf(estimated[:,axis]-Mstar[:,axis])/norm_inf(Mstar[:,axis])
            bound=cond*res/norm_inf(bstar[:,axis])
            rows.append(dict(test='manufactured_known_solution',m=m,coordinate=coord,
                condition_inf=cond,proven_condition_upper_bound=3.0,
                norm_A_inf=A_norm,residual_inf=res,backward_eta=eta,
                relative_forward_known_solution=rel_forward,
                relative_difference_from_numpy_solve=float('nan'),
                kappa_times_relative_residual=bound))
        print(f'E0/conditioning m={m:3d} kappa_inf={cond:.8f} bound=3 PASS')
    with (results_dir/'conditioning.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    if draw:
        x=np.asarray(list(ms))
        vals=np.asarray([next(r['condition_inf'] for r in rows if r['m']==m) for m in ms])
        fig,ax=plt.subplots(figsize=(7.5,4.2))
        ax.plot(x,vals,'o-',label=r'Measured $\kappa_\infty(A)$')
        ax.axhline(3,ls='--',label=r'Proved bound $\kappa_\infty(A)\leq3$')
        ax.set(xlabel='Number of knots m',ylabel='Infinity-norm condition number',
               title='Uniform periodic spline coefficient matrix')
        ax.grid(alpha=.3);ax.legend();fig.tight_layout()
        fig.savefig(figures_dir/'conditioning.png',dpi=180)
        plt.close(fig)
    return rows
