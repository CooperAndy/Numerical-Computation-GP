# Member B's delivered reconstructions, evaluated by module D

* source: `B_Delivery_to_D.zip` (zip), sha256 `1c6797a0fe3c316b7735de69…`
* run: `2026-11-14T18:01:27+0800` · python `3.10.12` on `Linux-6.8.0-138-generic-x86_64-with-glibc2.35`
* settings: 50 = 10 vehicles x m=[16, 32, 64, 128, 256], q=[4096], R=2048
* B's coordinates were **not** re-transformed, clipped or resampled by the adapter: 50/50 arrays are byte-identical to the delivered `.npy`. B's algorithm was not re-run and none of its files were modified.
* metrics come from `src/pipeline.evaluate_reconstruction`, the same code path as the prototype pilot, so the two tables are directly comparable.

## Results

| method | m | n_vehicles | mean_distance_normalized | std_distance_normalized | mean_distance_px | mean_iou | std_iou | n_valid | n_valid_with_warnings | n_invalid | n_metrics_na | n_self_intersection | n_out_of_bounds | failure_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B_Periodic_Cubic_Spline | 16 | 10 | 0.00511577 | 0.00126851 | 1.15101 | 0.943944 | 0.0119194 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| B_Periodic_Cubic_Spline | 32 | 10 | 0.00241566 | 0.000398827 | 0.547829 | 0.972957 | 0.00713199 | 8 | 2 | 0 | 0 | 0 | 2 | 0 |
| B_Periodic_Cubic_Spline | 64 | 10 | 0.00120616 | 0.00017533 | 0.272821 | 0.986479 | 0.00329474 | 9 | 1 | 0 | 0 | 0 | 1 | 0 |
| B_Periodic_Cubic_Spline | 128 | 10 | 0.000640189 | 7.99474e-05 | 0.14442 | 0.992643 | 0.00134546 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| B_Periodic_Cubic_Spline | 256 | 10 | 0.000310378 | 4.97708e-05 | 0.0702516 | 0.995299 | 0.00121001 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |

## Reliability outcome

* `valid`: 47 / 50
* `valid_with_warnings`: 3
* `invalid`: 0, metrics NA: 0
* self-intersecting curves: 0
* curves leaving the image: 3

| sample | m | E_sym/D | IoU | warning | bbox expansion (px) | max deviation (px) |
|---|---|---|---|---|---|---|
| tud_29060-sml | 32 | 0.002359 | 0.9739 | out_of_image_bounds:x[24.3,248.7]_y[60.7,123.0]_img248x165 | 1.74 | 2.62 |
| tud_29092-sml | 32 | 0.002066 | 0.9788 | out_of_image_bounds:x[5.8,231.3]_y[52.4,115.8]_img231x154 | 1.28 | 3.43 |
| tud_29092-sml | 64 | 0.001027 | 0.9903 | out_of_image_bounds:x[5.4,230.5]_y[52.8,115.1]_img231x154 | 0.56 | 1.44 |

These curves are reported exactly as delivered: module D flags them, it does not edit them.

## Independent cross-validation of B's solver

* B's 50 delivered curves vs D's scipy `CubicSpline(bc_type='periodic')` prototype through the same nodes: max deviation **6.355e-14 px** over all 4096 points (median of per-curve max 5.859e-14 px), i.e. 3.23e-16 of the bbox diagonal D.
* agreement at machine precision (relative ~1e-16 on coordinates of order 1e2 px) is the expected outcome for two implementations of the SAME unique periodic cubic interpolant; it validates B's LU solver against an independent reference and means the prototype-vs-B metric comparison below is a numerical-identity check, not a method comparison.
* per-curve detail: `results/pilot/official/official_cross_validation_geometry.csv`

## Paired against D's scipy prototype spline (context only)

* 50 paired settings over 10 vehicles; B's solver has the smaller E_sym/D on **0 / 10 vehicles** (per-vehicle Wilcoxon p = 0.001953)
* mean (prototype − B) of E_sym/D = -5.3616e-17; mean IoU delta (B − prototype) = -1.9984e-17
* caveat: the 5 densities are repeated measures on the same vehicles; the per-vehicle statistic is the defensible one, the 50-setting one over-counts

## Files

* `results/pilot/official/b_delivery_inspection.json`
* `results/pilot/official/official_raw.csv`
* `results/pilot/official/official_summary.csv`
* `results/pilot/official/official_per_sample.csv`
* `results/pilot/official/official_flagged.csv`
* `results/pilot/official/official_reliability.csv`
* `results/pilot/official/official_vs_prototype.csv`
* `results/pilot/official/run_metadata.json`
