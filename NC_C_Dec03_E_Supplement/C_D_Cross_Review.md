# C ↔ D Final Cross-Review (3 December 2026)

**Review scope:** Comparing C's verified analytical findings with `D_Final.zip` official tables and reports. This document does not replace D's authored evaluation and does not assert that C reran D's entire image-processing pipeline.

## What is consistent and ready for E

1. C's 4 independent E0 cases passed, and the ellipse analytical E1 experiment approaches fourth-order sampled position-error convergence for the spline (last observed order 4.00176). C's diagnostic periodic linear baseline approaches second order (1.99887). E should continue to use its own official vehicle baseline.
2. D's official `comparison_raw.csv` contains 200 scored settings (20 vehicles × 5 densities × 2 methods), 100 for B and 100 for E. I independently grouped these rows and re-computed the distance/IoU means; they match `comparison_summary.csv`.
3. At m=16, B mean normalized contour distance was 0.00523738 versus E 0.00624763; at m=256, B 0.00031066 versus E 0.00029351. Thus the mean distance ranking reverses at the higher densities in this dataset. D's vehicle-averaged paired analysis indicates B is better on 19 of 20 vehicles overall, averaging five densities within each vehicle; do not confuse this with the m=256 ranking.
4. Five B geometry warnings are retained, not deleted: three out-of-bounds records (two at m=32, one at m=64) and two self-intersection records for `tud_354072-sml` (m=32 and m=256); E has no recorded geometry warnings in the official 100 settings. D's official metrics show 0 invalid and 0 NA settings.
5. Theoretical interpretation: the smooth ellipse's parameter-position error is not directly comparable to real vehicle geometric contour distance or raster IoU. Different regularity, sampling, and metric definitions help explain why the apparent error-order behavior differs. Do not claim that pixelization alone mathematically proves a first-order asymptotic law.
6. Numerical conditioning: the uniform periodic coefficient matrix bound κ∞≤3 is a statement about the **linear solve**, not a bound on output geometry, contour-reference error, or nonuniform vehicle parameter knots.

## One documentation correction for D

`D_Final/reports/tracing_artefacts.md` says **“reconstructions checked: 50”** and **“no reconstruction self-intersects”**, but the latest official D evaluation has 100 B predictions and flags two self-intersections. D should either mark those lines as a *historical limited diagnostic* or replace them with an updated count and scope. E should use the official flag CSV in preference to the stale statement.

## Important boundaries for E's report

- Use official B and E outputs, not D's archived prototype-only SciPy comparison.
- D's \(R=2048\rightarrow4096\) stability experiment holds \(q=4096\) fixed. Do not claim that D independently tested official output \(q\)-doubling.
- C's 16384→32768 experiment doubles a **parameter-domain evaluation grid** on a synthetic ellipse, which is a different operation from D's \(R\) check.
- The 20 vehicles are repeated at five densities; do not treat 100 B rows as 100 independent vehicles for inferential statistics.
- Report the five B geometry warnings, and state that they were retained in the formal metrics.

## Source checklist

- C: `results/analytic_convergence.csv`, `grid_refinement.csv`, `conditioning.csv`, `e0_independent_checks.csv`, `reports/run_summary.md`.
- D: `results/official/comparison/comparison_raw.csv`, `comparison_summary.csv`, `paired_statistics.csv`, `reports/reliability_analysis.md`, `reports/tracing_artefacts.md`, `reports/numerical_stability_report.md`, `results/official/B_Periodic_Cubic_Spline/official_flagged.csv`.

**C owner action:** review the above against the actual CSVs and discuss the stale tracing-report statement with D before the final integrated report is frozen.
