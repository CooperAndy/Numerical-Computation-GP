# Member B's delivered reconstructions, evaluated by module D

* source: `delivery_20veh` (directory), sha256 `None…`
* run: `2026-11-15T10:51:51+0800` · python `3.10.12` on `Linux-6.8.0-138-generic-x86_64-with-glibc2.35`
* settings: 100 = 20 vehicles x m=[16, 32, 64, 128, 256], q=[4096], R=2048
* B's coordinates were **not** re-transformed, clipped or resampled by the adapter: 100/100 arrays are byte-identical to the delivered `.npy`. B's algorithm was not re-run and none of its files were modified.
* metrics come from `src/pipeline.evaluate_reconstruction`, the same code path as the prototype pilot, so the two tables are directly comparable.

## Results

| method | m | n_vehicles | mean_distance_normalized | std_distance_normalized | mean_distance_px | mean_iou | std_iou | n_valid | n_valid_with_warnings | n_invalid | n_metrics_na | n_self_intersection | n_out_of_bounds | failure_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B_Periodic_Cubic_Spline | 16 | 20 | 0.00523738 | 0.0014975 | 1.15976 | 0.948839 | 0.0165062 | 20 | 0 | 0 | 0 | 0 | 0 | 0 |
| B_Periodic_Cubic_Spline | 32 | 20 | 0.00239762 | 0.00051233 | 0.533388 | 0.976233 | 0.00909062 | 17 | 3 | 0 | 0 | 1 | 2 | 0 |
| B_Periodic_Cubic_Spline | 64 | 20 | 0.00118843 | 0.000185782 | 0.263249 | 0.988153 | 0.00375026 | 19 | 1 | 0 | 0 | 0 | 1 | 0 |
| B_Periodic_Cubic_Spline | 128 | 20 | 0.000642767 | 8.07065e-05 | 0.141948 | 0.993562 | 0.00162796 | 20 | 0 | 0 | 0 | 0 | 0 | 0 |
| B_Periodic_Cubic_Spline | 256 | 20 | 0.000310663 | 5.16278e-05 | 0.0688002 | 0.995894 | 0.0010788 | 19 | 1 | 0 | 0 | 1 | 0 | 0 |

## Reliability outcome

* `valid`: 95 / 100
* `valid_with_warnings`: 5
* `invalid`: 0, metrics NA: 0
* self-intersecting curves: 2
* curves leaving the image: 3

| sample | m | E_sym/D | IoU | warning | bbox expansion (px) | max deviation (px) |
|---|---|---|---|---|---|---|
| tud_29060-sml | 32 | 0.002359 | 0.9739 | out_of_image_bounds:x[24.3,248.7]_y[60.7,123.0]_img248x165 | 1.74 | 2.62 |
| tud_29092-sml | 32 | 0.002066 | 0.9788 | out_of_image_bounds:x[5.8,231.3]_y[52.4,115.8]_img231x154 | 1.28 | 3.43 |
| tud_29092-sml | 64 | 0.001027 | 0.9903 | out_of_image_bounds:x[5.4,230.5]_y[52.8,115.1]_img231x154 | 0.56 | 1.44 |
| tud_354072-sml | 32 | 0.003739 | 0.9540 | self_crossing(1) | 0.51 | 4.46 |
| tud_354072-sml | 256 | 0.000316 | 0.9956 | self_crossing(1) | 0.19 | 0.58 |

These curves are reported exactly as delivered: module D flags them, it does not edit them.

## Independent cross-validation of B's solver

* B's 100 delivered curves vs D's scipy `CubicSpline(bc_type='periodic')` prototype through the same nodes: max deviation **1.137e-13 px** over all 4096 points (median of per-curve max 6.355e-14 px), i.e. 5.23e-16 of the bbox diagonal D.
* agreement at machine precision (relative ~1e-16 on coordinates of order 1e2 px) is the expected outcome for two implementations of the SAME unique periodic cubic interpolant; it validates B's LU solver against an independent reference and means the prototype-vs-B metric comparison below is a numerical-identity check, not a method comparison.
* per-curve detail: `official_cross_validation_geometry.csv` next to this report's CSVs

## Paired against D's scipy prototype spline (context only)

* coverage: only 10 of the 20 official vehicles have prototype numbers (the prototype pilot predates A's update), so this covers 50 paired settings, not 100.
* B's solver has the smaller E_sym/D on **0 / 10 vehicles** (per-vehicle Wilcoxon p = 0.001953)
* mean (prototype − B) of E_sym/D = -5.3616e-17; mean IoU delta (B − prototype) = -1.9984e-17
* caveat: the 5 densities are repeated measures on the same vehicles; the per-vehicle statistic is the defensible one, the 50-setting one over-counts

## Files

* `results/official/B_Periodic_Cubic_Spline/b_delivery_inspection.json`
* `results/official/B_Periodic_Cubic_Spline/official_raw.csv`
* `results/official/B_Periodic_Cubic_Spline/official_summary.csv`
* `results/official/B_Periodic_Cubic_Spline/official_per_sample.csv`
* `results/official/B_Periodic_Cubic_Spline/official_summary_overall.csv`
* `results/official/B_Periodic_Cubic_Spline/official_flagged.csv`
* `results/official/B_Periodic_Cubic_Spline/official_reliability.csv`
* `results/official/B_Periodic_Cubic_Spline/official_cross_validation_geometry.csv`
* `results/official/B_Periodic_Cubic_Spline/official_vs_prototype.csv`
* `results/official/B_Periodic_Cubic_Spline/run_metadata.json`
