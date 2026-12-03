# Numerical evaluation stability report (module D)

This checks the **stability of the metrics**, not the quality of the reconstruction: doubling the evaluation densities q and R must not move the reported numbers. It is not a guarantee that any reconstruction is accurate.

* vehicles: `tud_29060-sml`, `tud_354002-sml`, `tud_29045-sml`
* selection rule: top 3 by corner_density_per_100px + lower_region_corners + 0.5*concave_turn_sum_deg (src/sample_selection.py)
* densities m = [16, 64, 256]; methods: TEMP_SciPy_Periodic_Spline, D_LIN_Periodic_Linear (both module D prototypes)
* baseline q=4096, R=2048; variants: q=8192 (R fixed), R=4096 (q fixed)
* targets: |d(E_sym/D)| <= max(1e-4, 2% of baseline), |d IoU| <= 1e-3

**Result: STABLE** — 0 of 36 paired checks violate a target; worst |d(E_sym/D)| = 7.137e-06 (worst relative change 0.851 %), worst |d IoU| = 7.497e-04.

| refinement | sample | method | m | E/D baseline | E/D variant | |dE/D| | tol | dIoU | verdict |
|---|---|---|---|---|---|---|---|---|---|
| q_doubled | 29060-sml | TEMP_SciPy_Periodic_Spline | 16 | 0.003836 | 0.003836 | 2.58e-09 | 1.00e-04 | 1.05e-04 | PASS |
| q_doubled | 29060-sml | D_LIN_Periodic_Linear | 16 | 0.004714 | 0.004714 | 2.13e-16 | 1.00e-04 | 3.18e-04 | PASS |
| q_doubled | 29060-sml | TEMP_SciPy_Periodic_Spline | 64 | 0.001515 | 0.001515 | 7.13e-09 | 1.00e-04 | 1.03e-04 | PASS |
| q_doubled | 29060-sml | D_LIN_Periodic_Linear | 64 | 0.001511 | 0.001511 | 1.39e-16 | 1.00e-04 | 1.07e-04 | PASS |
| q_doubled | 29060-sml | TEMP_SciPy_Periodic_Spline | 256 | 0.000400 | 0.000400 | 9.79e-08 | 1.00e-04 | 6.36e-04 | PASS |
| q_doubled | 29060-sml | D_LIN_Periodic_Linear | 256 | 0.000355 | 0.000355 | 9.70e-17 | 1.00e-04 | 6.36e-04 | PASS |
| q_doubled | 354002-sml | TEMP_SciPy_Periodic_Spline | 16 | 0.009528 | 0.009528 | 5.00e-09 | 1.91e-04 | 1.76e-04 | PASS |
| q_doubled | 354002-sml | D_LIN_Periodic_Linear | 16 | 0.010693 | 0.010693 | 1.44e-16 | 2.14e-04 | 1.36e-04 | PASS |
| q_doubled | 354002-sml | TEMP_SciPy_Periodic_Spline | 64 | 0.001531 | 0.001531 | 6.98e-09 | 1.00e-04 | 3.97e-04 | PASS |
| q_doubled | 354002-sml | D_LIN_Periodic_Linear | 64 | 0.001743 | 0.001743 | 1.65e-17 | 1.00e-04 | 1.32e-04 | PASS |
| q_doubled | 354002-sml | TEMP_SciPy_Periodic_Spline | 256 | 0.000402 | 0.000402 | 2.05e-08 | 1.00e-04 | 5.37e-04 | PASS |
| q_doubled | 354002-sml | D_LIN_Periodic_Linear | 256 | 0.000379 | 0.000379 | 3.33e-17 | 1.00e-04 | 3.36e-04 | PASS |
| q_doubled | 29045-sml | TEMP_SciPy_Periodic_Spline | 16 | 0.007119 | 0.007119 | 9.50e-09 | 1.42e-04 | 8.34e-05 | PASS |
| q_doubled | 29045-sml | D_LIN_Periodic_Linear | 16 | 0.007129 | 0.007129 | 0.00e+00 | 1.43e-04 | 2.55e-04 | PASS |
| q_doubled | 29045-sml | TEMP_SciPy_Periodic_Spline | 64 | 0.001353 | 0.001353 | 1.71e-08 | 1.00e-04 | 8.96e-05 | PASS |
| q_doubled | 29045-sml | D_LIN_Periodic_Linear | 64 | 0.001569 | 0.001569 | 3.82e-17 | 1.00e-04 | 2.72e-04 | PASS |
| q_doubled | 29045-sml | TEMP_SciPy_Periodic_Spline | 256 | 0.000378 | 0.000378 | 5.40e-08 | 1.00e-04 | 7.50e-04 | PASS |
| q_doubled | 29045-sml | D_LIN_Periodic_Linear | 256 | 0.000358 | 0.000358 | 7.21e-18 | 1.00e-04 | 2.82e-04 | PASS |
| R_doubled | 29060-sml | TEMP_SciPy_Periodic_Spline | 16 | 0.003836 | 0.003832 | 3.99e-06 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29060-sml | D_LIN_Periodic_Linear | 16 | 0.004714 | 0.004711 | 3.19e-06 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29060-sml | TEMP_SciPy_Periodic_Spline | 64 | 0.001515 | 0.001516 | 8.20e-07 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29060-sml | D_LIN_Periodic_Linear | 64 | 0.001511 | 0.001511 | 1.08e-07 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29060-sml | TEMP_SciPy_Periodic_Spline | 256 | 0.000400 | 0.000404 | 3.34e-06 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29060-sml | D_LIN_Periodic_Linear | 256 | 0.000355 | 0.000356 | 1.04e-06 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 354002-sml | TEMP_SciPy_Periodic_Spline | 16 | 0.009528 | 0.009523 | 5.20e-06 | 1.91e-04 | 0.00e+00 | PASS |
| R_doubled | 354002-sml | D_LIN_Periodic_Linear | 16 | 0.010693 | 0.010686 | 7.14e-06 | 2.14e-04 | 0.00e+00 | PASS |
| R_doubled | 354002-sml | TEMP_SciPy_Periodic_Spline | 64 | 0.001531 | 0.001531 | 1.18e-07 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 354002-sml | D_LIN_Periodic_Linear | 64 | 0.001743 | 0.001743 | 9.28e-07 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 354002-sml | TEMP_SciPy_Periodic_Spline | 256 | 0.000402 | 0.000404 | 2.92e-06 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 354002-sml | D_LIN_Periodic_Linear | 256 | 0.000379 | 0.000379 | 6.72e-07 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29045-sml | TEMP_SciPy_Periodic_Spline | 16 | 0.007119 | 0.007115 | 4.29e-06 | 1.42e-04 | 0.00e+00 | PASS |
| R_doubled | 29045-sml | D_LIN_Periodic_Linear | 16 | 0.007129 | 0.007124 | 5.03e-06 | 1.43e-04 | 0.00e+00 | PASS |
| R_doubled | 29045-sml | TEMP_SciPy_Periodic_Spline | 64 | 0.001353 | 0.001354 | 3.17e-07 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29045-sml | D_LIN_Periodic_Linear | 64 | 0.001569 | 0.001569 | 2.24e-07 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29045-sml | TEMP_SciPy_Periodic_Spline | 256 | 0.000378 | 0.000381 | 3.22e-06 | 1.00e-04 | 0.00e+00 | PASS |
| R_doubled | 29045-sml | D_LIN_Periodic_Linear | 256 | 0.000358 | 0.000360 | 1.26e-06 | 1.00e-04 | 0.00e+00 | PASS |

## Reading of the result

* `IoU is independent of R` is a structural property of the pipeline (rasterisation never uses R); measured here: True. It is a guard against accidentally threading R into the region metric.
* Doubling q changes IoU only through the polygon used for the scan-line fill; the residual pixel-area difference is reported as `raster_area_change` in `stability_check.csv`.
* Final evaluation settings kept at **q=4096, R=2048**

These are numerical evaluation stability targets. They say nothing about whether the prototypes reconstruct the vehicle contour well; that is what `pilot_report.md` measures.
