# Dataset QA report — `reference_v2` (module D, stage 1)

* reference root: `E:\university\uic\Numerical Computation\Goup Project\D_Final\data\reference\A_Delivery_updated\reference_v2`
* samples expected / loaded / failed to load: 20 / 20 / 0
* sampling densities checked: [16, 32, 64, 128, 256]
* total checks: 1460 — PASS 1453, FAIL 0, WARN 7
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
| tud_354002-sml | 571 | 166x249 | 244.902021 | 14760 | 633.8 | 1.000000 |
| tud_354072-sml | 562 | 169x253 | 235.722294 | 9979 | 604.5 | 1.000000 |
| tud_car-pic111-sml | 491 | 227x302 | 220.145406 | 15106 | 535.6 | 1.000000 |
| tud_car-pic115-sml | 459 | 238x317 | 212.821521 | 10768 | 497.8 | 1.000000 |
| tud_car-pic116-sml | 514 | 258x344 | 217.513218 | 16872 | 574.7 | 1.000000 |
| tud_car-pic117-sml | 425 | 188x251 | 197.230829 | 10717 | 471.2 | 1.000000 |
| tud_car-pic118-sml | 470 | 190x253 | 201.943061 | 13548 | 521.6 | 1.000000 |
| tud_car-pic119-sml | 448 | 193x257 | 214.170493 | 9517 | 484.7 | 1.000000 |
| tud_car-pic120-sml | 422 | 197x262 | 196.512086 | 9870 | 456.2 | 1.000000 |
| tud_car-pic122-sml | 446 | 199x265 | 211.872603 | 10387 | 483.5 | 1.000000 |

## Non-PASS checks

| sample | check | status | detail |
|---|---|---|---|
| tud_29036-sml | contour_is_simple_closed_curve | WARN | crossings=0, coincident_overlaps=0, tangencies=3, detector=shapely; tracing artefact, region unambiguous (see contour_no_tracing_backtrack and rasterize_contour_vs_mask_ext) |
| tud_29036-sml | contour_no_tracing_backtrack | WARN | 1 pixel edge(s) walked out and back, adding 2.828px of the 583.4px perimeter (0.48%); locations=[154,106]->[155,105]@27; effect: zero enclosed area (IoU vs mask_ext unaffected), but arc length at those points is two-valued |
| tud_354072-sml | contour_is_simple_closed_curve | WARN | crossings=0, coincident_overlaps=1, tangencies=5, detector=shapely; tracing artefact, region unambiguous (see contour_no_tracing_backtrack and rasterize_contour_vs_mask_ext) |
| tud_354072-sml | contour_no_tracing_backtrack | WARN | 2 pixel edge(s) walked out and back, adding 4.828px of the 604.5px perimeter (0.80%); locations=[129,68]->[130,69]@42;[130,69]->[131,69]@43; effect: zero enclosed area (IoU vs mask_ext unaffected), but arc length at those points is two-valued |
| tud_354072-sml | nodes_t_matches_arclength_m64 | WARN | max|t - s/L|=0.00382 at node 5 (t=0.07812); this contour walks 2 pixel edge(s) out and back, so the closest point is two-valued along the parameter and the checker may resolve the other branch - geometric node position is still exact (nodes_on_contour passes), so this is reported as a tracing artefact, not a sampling error |
| tud_354072-sml | nodes_t_matches_arclength_m128 | WARN | max|t - s/L|=0.00382 at node 10 (t=0.07812); this contour walks 2 pixel edge(s) out and back, so the closest point is two-valued along the parameter and the checker may resolve the other branch - geometric node position is still exact (nodes_on_contour passes), so this is reported as a tracing artefact, not a sampling error |
| tud_354072-sml | nodes_t_matches_arclength_m256 | WARN | max|t - s/L|=0.00382 at node 20 (t=0.07812); this contour walks 2 pixel edge(s) out and back, so the closest point is two-valued along the parameter and the checker may resolve the other branch - geometric node position is still exact (nodes_on_contour passes), so this is reported as a tracing artefact, not a sampling error |

## Notes

* Rasterising A's reference contour with module D's single rounding convention (`np.rint` vertex rounding + non-anti-aliased PIL scan-line fill) reproduces `mask_ext` pixel-for-pixel, so the convention is consistent with A's own mask generation and no discrepancy needs investigating; see `results/dataset_summary.json` (`raster_vs_mask_ext`) for the per-sample areas.
* Node positions and parameter consistency are checked independently. See the Non-PASS table for arclength projection warnings caused by retraced pixel whiskers; no tolerance was relaxed and no sample was excluded.
* The legacy `A_Delivery/reference/` directory is never read by module D.
