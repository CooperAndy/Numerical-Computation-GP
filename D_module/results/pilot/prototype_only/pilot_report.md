# Module D pilot evaluation (PROTOTYPE reconstruction methods)

* generated: `2026-11-12T23:19:57+0800` · python `3.10.12` on `Linux-6.8.0-138-generic-x86_64-with-glibc2.35`
* packages actually imported during this run: numpy 2.2.6, scipy 1.15.3, matplotlib 3.10.9, pandas 2.3.3, Pillow 12.3.0, shapely 2.1.2, pytest 9.2.0
* environment is recorded verbatim in `run_metadata.json`; reconcile with `python experiments/report_environment.py --check`
* settings grid: 10 vehicles x m=[16, 32, 64, 128, 256] x 2 methods = **100 settings**; q=4096, R=2048
* reference root: `/sessions/focused-peaceful-johnson/mnt/Goup Project/A_Delivery/reference_v2`
* **All reconstruction methods here are module D prototypes. Member B's official periodic cubic spline solver and member E's official periodic piecewise linear baseline (`E_Periodic_Linear`, name to be confirmed with E) have NOT been integrated yet.** Results live under `results/pilot/prototype_only/`.

## Results by method and sampling density

| method | m | n_vehicles | mean_distance_normalized | std_distance_normalized | mean_distance_px | mean_iou | std_iou | n_valid | n_valid_with_warnings | n_invalid | n_metrics_na | failure_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D_LIN_Periodic_Linear | 16 | 10 | 0.0059122 | 0.00129615 | 1.32959 | 0.934839 | 0.0129558 | 10 | 0 | 0 | 0 | 0 |
| D_LIN_Periodic_Linear | 32 | 10 | 0.00274372 | 0.000640235 | 0.621857 | 0.969287 | 0.00888171 | 10 | 0 | 0 | 0 | 0 |
| D_LIN_Periodic_Linear | 64 | 10 | 0.00125419 | 0.000178534 | 0.283716 | 0.985998 | 0.00271256 | 10 | 0 | 0 | 0 | 0 |
| D_LIN_Periodic_Linear | 128 | 10 | 0.000635398 | 7.60888e-05 | 0.143556 | 0.992386 | 0.00140314 | 10 | 0 | 0 | 0 | 0 |
| D_LIN_Periodic_Linear | 256 | 10 | 0.000293589 | 4.51486e-05 | 0.0664569 | 0.995557 | 0.00109341 | 10 | 0 | 0 | 0 | 0 |
| TEMP_SciPy_Periodic_Spline | 16 | 10 | 0.00511577 | 0.00126851 | 1.15101 | 0.943944 | 0.0119194 | 10 | 0 | 0 | 0 | 0 |
| TEMP_SciPy_Periodic_Spline | 32 | 10 | 0.00241566 | 0.000398827 | 0.547829 | 0.972957 | 0.00713199 | 8 | 2 | 0 | 0 | 0 |
| TEMP_SciPy_Periodic_Spline | 64 | 10 | 0.00120616 | 0.00017533 | 0.272821 | 0.986479 | 0.00329474 | 9 | 1 | 0 | 0 | 0 |
| TEMP_SciPy_Periodic_Spline | 128 | 10 | 0.000640189 | 7.99474e-05 | 0.14442 | 0.992643 | 0.00134546 | 10 | 0 | 0 | 0 | 0 |
| TEMP_SciPy_Periodic_Spline | 256 | 10 | 0.000310378 | 4.97708e-05 | 0.0702516 | 0.995299 | 0.00121001 | 10 | 0 | 0 | 0 | 0 |

## Paired per-vehicle comparison (spline prototype vs linear prototype)

* unit of analysis: **vehicle**, n = 10. The five densities are repeated measures on the same vehicles and are averaged per vehicle for this headline test.
* mean (linear − spline) of E_sym/D = 0.000230188 (SD 0.000160164, 95% CI [0.000115614, 0.000344762])
* vehicles where the spline is better: 9 / 10 (linear better: 1)
* paired t-test: t = 4.545, p = 0.0014; Wilcoxon signed-rank: W = 1.0, p = 0.00391; sign test p = 0.0215

| m | mean(lin − spline) E_sym/D | spline better | linear better | t p-value | Wilcoxon p |
|---|---|---|---|---|---|
| 16 | 0.00079643 | 9/10 | 1/10 | 0.00262 | 0.00586 |
| 32 | 0.000328064 | 9/10 | 1/10 | 0.0137 | 0.0137 |
| 64 | 4.80278e-05 | 7/10 | 3/10 | 0.126 | 0.105 |
| 128 | -4.79143e-06 | 5/10 | 5/10 | 0.586 | 0.846 |
| 256 | -1.67898e-05 | 0/10 | 10/10 | 0.00179 | 0.00195 |

## Observed convergence order

* `TEMP_SciPy_Periodic_Spline`: log-log slope = -1.00 (apparent order 1.00 in 1/m; smooth-data theory: O(h^2) piecewise linear, O(h^4) cubic spline)
* `D_LIN_Periodic_Linear`: log-log slope = -1.08 (apparent order 1.08 in 1/m; smooth-data theory: O(h^2) piecewise linear, O(h^4) cubic spline)

## Reliability

* settings with a validity status other than `valid`: 3 / 100
* self-intersecting reconstructions: 0
* out-of-image reconstructions: 3
* settings whose metrics are NA: 0

## Figures

![fig01_mean_distance_vs_m](../../../figures/pilot/fig01_mean_distance_vs_m.png)
![fig02_mean_iou_vs_m](../../../figures/pilot/fig02_mean_iou_vs_m.png)
![fig03_per_vehicle_distance](../../../figures/pilot/fig03_per_vehicle_distance.png)
![fig04_per_vehicle_iou](../../../figures/pilot/fig04_per_vehicle_iou.png)
![fig05_spline_vs_linear](../../../figures/pilot/fig05_spline_vs_linear.png)
![fig06_typical_overlays_linear](../../../figures/pilot/fig06_typical_overlays_linear.png)
![fig06_typical_overlays_spline](../../../figures/pilot/fig06_typical_overlays_spline.png)
![fig07_best_tud_29000-sml_D_m256](../../../figures/pilot/fig07_best_tud_29000-sml_D_m256.png)
![fig07_best_tud_29000-sml_TEMP_m256](../../../figures/pilot/fig07_best_tud_29000-sml_TEMP_m256.png)
![fig07_worst_tud_car-pic109-sml_D_m16](../../../figures/pilot/fig07_worst_tud_car-pic109-sml_D_m16.png)
![fig07_worst_tud_car-pic109-sml_TEMP_m16](../../../figures/pilot/fig07_worst_tud_car-pic109-sml_TEMP_m16.png)
![fig07b_best_tud_29000-sml](../../../figures/pilot/fig07b_best_tud_29000-sml.png)
![fig07b_worst_tud_car-pic109-sml](../../../figures/pilot/fig07b_worst_tud_car-pic109-sml.png)
![fig08_failure_cases](../../../figures/pilot/fig08_failure_cases.png)
![fig09_accuracy_vs_density](../../../figures/pilot/fig09_accuracy_vs_density.png)
![fig10_stability](../../../figures/pilot/fig10_stability.png)
![fig11_convergence_diagnostic](../../../figures/pilot/fig11_convergence_diagnostic.png)
![fig12_flagged_cases](../../../figures/pilot/fig12_flagged_cases.png)

