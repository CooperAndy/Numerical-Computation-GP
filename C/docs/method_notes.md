# C — Error theory, independent validation, and analytical convergence

> **Working mathematical notes, not yet the final report.** Prepared with OpenAI GPT-6 assistance on 2026-11-17; the C author must check each equation, verify results on their own computer, and cite only sources actually consulted. The actual figures/tables must be regenerated using B's code and C's scripts.

## 1. Mathematical model and course connection

Let the closed 2D contour be a parametric function of period one,

\[
 C(t)=(x(t),y(t)),\quad t\in[0,1),\quad C(t+1)=C(t).
\]

Use m distinct nodes \(t_i=i/m\), \(i=0,\ldots,m-1\), for the controlled analytic experiment; do **not** duplicate the endpoint \(t=1\). For general non-uniform knots let \(h_i=t_{i+1}-t_i\), interpreting \(t_m=t_0+1\), and \(\Delta_i=(f_{i+1}-f_i)/h_i\). Solve separately for the second derivatives of x and y, reusing a single LU factorization:

\[
 h_{i-1}M_{i-1}+2(h_{i-1}+h_i)M_i+h_iM_{i+1}
 =6(\Delta_i-\Delta_{i-1}), \quad \text{indices modulo }m.
\]

There are two nonzero **corner entries** in the coefficient matrix because \(M_{m-1}\) and \(M_0\) are neighbors. For one interval with \(u=t-t_i\in[0,h_i]\), the cubic coefficients are

\[
 S_i(t)=a_i+b_iu+c_iu^2+d_iu^3,
\]
\[
 a_i=f_i,\quad b_i=\Delta_i-\frac{h_i}{6}(2M_i+M_{i+1}),
\quad c_i=\frac{M_i}{2},\quad d_i=\frac{M_{i+1}-M_i}{6h_i}.
\]

Thus B's second-derivative unknowns \(M_i\) correspond to Chapter 4's quadratic coefficient via \(M_i=2c_i\). The course's **natural** spline sets endpoint second derivatives to zero, while a closed silhouette needs **periodic** matching of function value and first/second derivatives, including the last-to-first seam. Chapter 4 explains the interior C0/C1/C2 spline construction; the periodic closure is our extension.

## 2. C's independent E0 checks

The script `experiments/independent_validation.py` does four genuinely separate checks:

1. Independently assemble each periodic matrix row and right-hand side; compare with B's assembly.
2. Verify a small partial-pivoting PA=LU system with two known solution columns, and a four-point periodic diamond with known second derivatives.
3. Compare B's evaluated spline against SciPy `CubicSpline` **as a reference only**, including derivative 1 and 2.
4. Compute the physical LEFT limit at the end of every interval and RIGHT limit from the next polynomial's coefficients, including the seam between last and first. Comparing `evaluate(0)` with `evaluate(1)` alone is insufficient because periodic wrapping could make them appear identical even for wrong coefficients.

Use per-coordinate residual \(r=b-A\widehat M\) and normwise backward indicator

\[
 \eta=\frac{\|A\widehat M-b\|_\infty}
 {\|A\|_\infty\|\widehat M\|_\infty+\|b\|_\infty}.
\]

If its denominator is zero, treat the exact all-zero case separately rather than dividing by zero. Planned numerical thresholds are node error ≤1e-10, spline-vs-SciPy position ≤1e-9, η≤1e-12, and scale-aware C1/C2 interface tolerance \(10^{-10}+10^{-8}\max(1,|a|,|b|)\). Report violations, do not silently relax thresholds. Even if the coefficient residual is tiny, the continuous contour may still deviate from the analytic ellipse.

## 3. E1: convergence of a smooth exact curve

Take the noise-free smooth ellipse

\[
 C(t)=(2\cos 2\pi t,\ \sin 2\pi t).
\]

For \(m\in\{8,16,32,64,128\}\), use \(t_i=i/m\), same nodes for B's periodic cubic spline and a diagnostic periodic linear baseline. Query on the **offset** grid \(t_j=(j+1/2)/q\), starting at \(q=16384\) and repeating with \(2q=32768\).

The actual quantity printed is a *finite-grid estimate* of the maximum continuous 2D position error:

\[
 E_m^{(q)}=\max_{0\le j<q}\left\|S_m(t_j)-C(t_j)\right\|_2.
\]

Do not call this finite maximum a proven supremum bound. For consecutive doublings, compute

\[
 p_m=\log_2\left(\frac{E_m^{(q)}}{E_{2m}^{(q)}}\right).
\]

For a sufficiently smooth periodic scalar function \(f\), under appropriate stable uniform/quasi-uniform knots and compatible periodic boundary conditions, the standard cubic-spline interpolation estimate has the form

\[
 \|f-S_h f\|_\infty\le K h^4\|f^{(4)}\|_\infty,
 \qquad h=\max_i h_i.
\]

The constant K depends on the setting; **do not invent a universal numerical K**. Apply this scalar statement to both x and y coordinates, then combine with the Euclidean norm:

\[
 \max_t\|C(t)-S_hC(t)\|_2
 \le \sqrt{K_x^2\|x^{(4)}\|_\infty^2+
             K_y^2\|y^{(4)}\|_\infty^2}\ h^4.
\]

Here \(x^{(4)}(t)=2(2\pi)^4\cos(2\pi t)\) and \(y^{(4)}(t)=(2\pi)^4\sin(2\pi t)\); both are bounded. Thus fourth-order behavior is expected in the asymptotic pre-roundoff range. For smooth piecewise linear interpolation, the typical position error is of order \(h^2\). Doubling m suggests about \(16\times\) smaller spline error versus \(4\times\) smaller line error, but the actual observed order is determined by the run, not prescribed to be exactly 4 or 2.

The `grid_refinement.csv` performs a second **evaluation grid** check, not a second independent mathematical solution. Planned diagnostic thresholds: relative error changes <1% and observed-order differences <0.05. If they fail, increase q and investigate; do not delete inconvenient rows.

**Important distinction:** the Chapter 1/2 **iterative convergence order** of a root finder is not the same as the **grid-refinement convergence order** above. The fine grid measures interpolation accuracy, not the LU iterative convergence rate (B uses direct LU).

## 4. Infinity-norm conditioning: specific matrix structure, not all noise

For **uniform** nodes and m≥4, the second-derivative coefficient matrix is \(A=hB\), \(h=1/m\), with B having 4 on its diagonal and 1 at the two cyclic neighbors. Each row sums in absolute value to \(6h\), so \(\|A\|_\infty=6h\). For any \(v\), choose an index j with \(|v_j|=\|v\|_\infty\). Reverse triangle inequality gives

\[
 \|Av\|_\infty\ge|(Av)_j|
 \ge4h|v_j|-h|v_{j-1}|-h|v_{j+1}|
 \ge2h\|v\|_\infty.
\]

Therefore \(\|A^{-1}\|_\infty\le1/(2h)\) and

\[
 \boxed{\kappa_\infty(A)=\|A\|_\infty\|A^{-1}\|_\infty\le3.}
\]

This is a bound for **the coefficient system**, under these specific uniform-matrix and infinity-norm assumptions. It is not a guarantee of fourth-order accuracy on pixelated car contours, nor a general bound on propagation of noisy contour coordinates through preprocessing and sampling.

For exact algebraic \(AM=b\) and approximate \(\widehat M\), with \(b\ne0\), one standard consequence is

\[
 \frac{\|M-\widehat M\|_\infty}{\|M\|_\infty}
 \le\kappa_\infty(A)\frac{\|b-A\widehat M\|_\infty}{\|b\|_\infty}.
\]

The experiment reports two distinct comparisons:

- On spline RHS, compare B's solution with a separate `numpy.linalg.solve` result. Their difference is **not** the exact forward error, since both are floating-point approximations.
- On a manufactured discrete system, define a known M*, form b*=A M*, and solve. The discrepancy relative to M* is measured directly, while still acknowledging rounding in the constructed b*.

The residual/error bound treats the floating-point A and b as the represented discrete problem. At near-machine-precision residuals, measured residuals and solver differences can differ by a few ulps due to the way the verification is evaluated; do not oversell digits.

## 5. Why cars may not obey the ellipse's convergence order

Analytic ellipse data are exact up to floating-point evaluation, smooth, and sampled uniformly in parameter t. Real vehicle masks are pixel references; their extracted contours may have sharp corners, pixel staircasing, quantization, occluded or uncertain boundaries, and filtering artifacts. Moreover A's real-vehicle pipeline samples by **discrete contour arc length**, not the ellipse's analytic parameter t. Spline overshoot or contour self-intersection can also affect area/IoU. These violate or change the hypotheses of the smooth fourth-order model. D owns IoU/distance and failure analysis on the full vehicle data; C should interpret their final integrated results, not assert a universal order from the analytic experiment.

## 6. Suggested C report structure

1. **Theory and assumptions** (periodic extension of cubic spline; precise input/output and error sources).
2. **Validation** (independent periodic matrix and PA=LU; real seam C0/C1/C2; SciPy as a *reference*).
3. **Analytic convergence** (tables from `analytic_convergence.csv`, `grid_refinement.csv`; main log-log figure; slopes, q sensitivity).
4. **Numerical reliability** (κ∞≤3 proof; residual/backward error vs solution comparison; limitations of the bound).
5. **Application implications** (the smooth ellipse is not the jagged pixel reference; cross-check D's final E2 experiment).

Suggested brief presentation: 1 plot of log-log E1 convergence, 1 equation for observed order, 1 sentence about the grid refinement check, and an explanation of why real car contours need not be fourth order.

## 7. Course and additional sources to CHECK before final citation

- Supplied `Chapter 4 Interpolation.pdf`: spline construction, coefficient form, continuity, natural boundary and Chapter 4 examples. Note: the course slides do not establish the full periodic order-four theorem on their own.
- Supplied `Chapter 3 System of Equation.pdf`: LU, PA=LU, infinity norms, residual and conditioning.
- Supplied `Chapter 1 Fundamentals.pdf`: rounding, Taylor remainder, error and convergence.
- Development plan suggests de Boor's cubic spline analysis (`https://ftp.cs.wisc.edu/debooron/cubicnullspline.pdf`) and IMSL periodic spline documentation (`https://help.imsl.com/net/5.0.1/api/Imsl.Math.CsPeriodic.html`) as **verification candidates**. C should read and check the exact hypotheses before citing them in the submitted report. Do not claim these external sources were already read based on this draft.
