# Dataset QA report — `reference_v2` (module D, stage 1)

* reference root: `/sessions/focused-peaceful-johnson/mnt/Goup Project/A_Delivery/reference_v2`
* samples expected / loaded / failed to load: 10 / 10 / 0
* sampling densities checked: [16, 32, 64, 128, 256]
* total checks: 720 — PASS 719, FAIL 0, WARN 1
* overall verdict: **QA PASSED**

## Per-sample geometry

| sample | N contour pts | H x W | D (px) | mask area (px) | perimeter (px) | raster-vs-mask IoU |
|---|---|---|---|---|---|---|
| tud_29000-sml | 515 | 161x241 | 233.520877 | 9806 | 553.8 | 1.000000 |
| tud_29014-sml | 506 | 162x243 | 229.923900 | 9123 | 547.7 | 1.000000 |
| tud_29036-sml | 543 | 169x253 | 237.697286 | 8460 | 583.4 | 1.000000 |
| tud_29045-sml | 512 | 182x273 | 235.051058 | 10544 | 571.9 | 1.000000 |
| tud_29060-sml | 489 | 165x248 | 231.458420 | 9294 | 541.0 | 1.000000 |
| tud_29091-sml | 489 | 186x279 | 231.389282 | 8860 | 528.6 | 1.000000 |
| tud_29092-sml | 503 | 154x231 | 232.422030 | 10665 | 540.1 | 1.000000 |
| tud_car-pic1-sml | 475 | 181x241 | 219.535874 | 10289 | 507.1 | 1.000000 |
| tud_car-pic101-sml | 446 | 200x267 | 210.440015 | 9125 | 486.0 | 1.000000 |
| tud_car-pic109-sml | 445 | 186x248 | 196.512086 | 9903 | 483.8 | 1.000000 |

## Non-PASS checks

| sample | check | status | detail |
|---|---|---|---|
| tud_29036-sml | contour_is_simple_closed_curve | WARN | crossings=0, tangencies=3, detector=shapely |

## Notes

* Rasterising A's reference contour with module D's single rounding convention (`np.rint` vertex rounding + non-anti-aliased PIL scan-line fill) reproduces `mask_ext` pixel-for-pixel, so the convention is consistent with A's own mask generation and no discrepancy needs investigating; see `results/dataset_summary.json` (`raster_vs_mask_ext`) for the per-sample areas.
* `nodes_t` was verified to equal the true normalised cumulative arc length of each node on its contour (max deviation ~1e-12), and every node lies on the contour to ~1e-12 px.
* The legacy `A_Delivery/reference/` directory is never read by module D.
