# Failure and reliability analysis — module D pilot (prototype methods)

Source of every number below: `results/pilot/prototype_only/vehicle_raw.csv` (100 rows),
`vehicle_flagged.csv`, `statistics.json`. Figure: `figures/pilot/fig12_flagged_cases.png`.

## 1. Headline reliability accounting

| quantity | value |
|---|---|
| settings evaluated | 100 (10 vehicles × 5 densities × 2 prototype methods) |
| `valid` | 97 |
| `valid_with_warnings` | 3 |
| `invalid` (metrics NA) | 0 |
| settings whose metrics could not be computed | 0 |
| reconstructions with a true self-crossing | 0 |
| reconstructions leaving the image | 3 |
| failure rate (`vehicle_summary_overall.csv`) | 0.000 for both methods |

Nothing was discarded. Module D's policy is that a curve with a reliability warning is
still measured and flagged; only structurally unusable output (non-finite coordinates,
fewer than 3 points, a fully degenerate loop) becomes `NA`, and then the reason is written
into `failure_reason`. No setting fell into that class.

## 2. The three flagged settings

| sample | method | m | E_sym/D | IoU | bbox expansion beyond reference | max deviation from reference | warning |
|---|---|---|---|---|---|---|---|
| tud_29060-sml | TEMP_SciPy_Periodic_Spline | 32 | 0.002359 | 0.9739 | 1.74 px | 2.62 px | out_of_image_bounds x→248.7 (image 248 px wide) |
| tud_29092-sml | TEMP_SciPy_Periodic_Spline | 32 | 0.002066 | 0.9788 | 1.28 px | 3.43 px | out_of_image_bounds x→231.3 (image 231 px wide) |
| tud_29092-sml | TEMP_SciPy_Periodic_Spline | 64 | 0.001027 | 0.9903 | 0.56 px | 1.44 px | out_of_image_bounds x→230.5 (image 231 px wide) |

All three are the same phenomenon, and only the spline prototype shows it: a local
overshoot of ~1–3 px past the reference contour at the front/rear tip of the car, where the
silhouette has a sharp corner and the nodes are sparse. The linear prototype cannot overshoot
by construction (it is confined to the node polygon), which is why it has 0 flagged rows.

Why a 0.56 px overshoot is enough to trip the bounds flag: A's silhouette bounding box sits
1 px inside the image on the right edge (contour x reaches 247 of 248 px, and 230 of 231 px).
So `out_of_image_bounds` on this dataset is a *tight* signal. Recommended reading for the
group report: an excursion below ~1 px is cosmetic (a half-pixel rounding matter), while
> 2 px is a genuine overshoot worth mentioning. The raw values are in `vehicle_raw.csv`
(columns `val_bbox_expansion_px`, `val_max_deviation_px`) so this judgement can be re-made
without re-running anything.

These rows keep their metrics and are counted in the 100-setting denominator. Their
`validity_status` is `valid_with_warnings` and `reliability_warning` is `True`.

## 3. Largest geometric errors (not reliability failures)

| setting | E_sym/D | IoU | max deviation |
|---|---|---|---|
| tud_29045-sml · D_LIN_Periodic_Linear · m=16 | 0.007129 | 0.9240 | 13.81 px |
| tud_29045-sml · TEMP_SciPy_Periodic_Spline · m=16 | 0.007119 | 0.9224 | 13.06 px |
| tud_29092-sml · D_LIN_Periodic_Linear · m=16 | 0.005484 | 0.9436 | 10.02 px |
| tud_29000-sml · D_LIN_Periodic_Linear · m=16 | 0.007929 | 0.9068 | 8.94 px |

These are legitimate measurements of a coarse reconstruction: with 16 nodes on a ~490 px
perimeter (one node every ~30 px) the wheel arches and the bumper corner cannot be resolved,
so up to ~14 px of local error is expected while the *mean* symmetric error stays near
0.7 px of D-normalised scale. The max-deviation column exists precisely so a small mean does
not hide a large local failure; it is reported per setting in `vehicle_raw.csv`.

## 4. Reference-data reliability findings (A's delivery)

* 720 automated checks, 719 PASS, **1 WARN, 0 FAIL** (`results/dataset_qa.csv`).
* The single warning: `tud_29036-sml`'s contour is not a *simple* closed curve — it touches
  itself at 3 pixel corners (0 true crossings). This is an artefact of Moore-neighbourhood
  tracing on a rasterised silhouette, where the boundary can pass through the same pixel
  corner twice. It does not affect the enclosed region: rasterising that contour still
  reproduces `mask_ext` exactly (IoU = 1.000000), and distances are unaffected. Member A
  does not need to fix it; anyone computing orientation or winding numbers on these contours
  should know about it.
* Rasterisation audit: for **all 10** samples, module D's rasterisation of A's contour equals
  A's `mask_ext` pixel-for-pixel (0 mismatching pixels), so the chosen pixel-rounding
  convention is identical to the one A used, and the IoU baseline of a perfect reconstruction
  is exactly 1.0. No reference mask was modified to obtain this.

## 5. The convergence-order anomaly (documented, explained, not a metric bug)

Over m = 16…256 the pilot's apparent error order in 1/m is ≈ 1.00 for the spline prototype
and ≈ 1.08 for the linear prototype, where theory says 4 and 2. `experiments/run_convergence_diagnostic.py`
resolves this: on smooth analytic targets (circle, ellipse) the same code and the same metric
recover orders **2.00** (linear) and **4.06–4.44** (spline); on pixel-staircase targets —
A's Moore-traced contours and a synthetic digitised disc — both methods collapse to order
**≈ 1.0**. The limit is the regularity of the reference contour (mean edge 1.08 px, 126–200
vertices turning ≥ 30°), not the interpolant and not the evaluator.

Consequences for the group's report:

1. Do not present the measured slope on this dataset as evidence about spline order.
2. The spline's advantage over piecewise linear is real but small and concentrated at low
   density (see §6): at m ≥ 128 the two prototypes are statistically indistinguishable and at
   m = 256 the linear interpolant is very slightly ahead (by 5.7 % of E_sym/D).
3. If the group wants to demonstrate the theoretical order, the pipeline supports it: run
   B's solver on a smooth synthetic contour (the diagnostic script is the template).

## 6. What the paired comparison actually shows

Mean over m = 16…256, paired per vehicle (n = 10): the spline prototype reduces E_sym/D by
2.30e-4 on average (95 % CI [1.16e-4, 3.45e-4]), spline better on 9/10 vehicles,
paired t p = 0.0014, Wilcoxon p = 0.0039, sign test p = 0.021. Mean IoU advantage +0.0027
(9/10 vehicles). Per density: m=16 −13.5 % error for the spline (p = 0.003), m=32 −10.2 %
(p = 0.014), m=64 −3.7 % (p = 0.13, not significant), m=128 +0.8 % (p = 0.59), m=256 +5.7 %
in favour of linear (p = 0.002). This is reported as measured, without assuming a spline must
win — and the crossover is exactly what §5 predicts once the data's own staircase error
dominates the interpolation error.
