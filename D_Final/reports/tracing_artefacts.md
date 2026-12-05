# Tracing artefacts in A's reference contours

* dataset: `E:\university\uic\Numerical Computation\Goup Project\D_Submission\data\reference\A_Delivery_updated\reference_v2` · 20 samples · densities [16, 32, 64, 128, 256]
* official B source: `E:\university\uic\Numerical Computation\Goup Project\D_Submission\results\official\B_Periodic_Cubic_Spline\predictions`; grid validation: 20 vehicles x 5 densities = 100 unique settings (no archive fallback)
* full table: `results/tracing_artefacts.csv` · diagnosis only: no sample was excluded and no QA tolerance was changed

## Samples carrying a retraced whisker

| sample | retraced edges | fake perimeter | % of perimeter | vertex tangencies | coincident overlaps | transverse crossings | raster vs mask_ext IoU | location |
|---|---|---|---|---|---|---|---|---|
| `tud_29036-sml` | 1 | 2.828 px | 0.48% | 3 | 0 | 0 | 1.000000 | (154,106)->(155,105) |
| `tud_354072-sml` | 2 | 4.828 px | 0.80% | 5 | 1 | 0 | 1.000000 | (129,68)->(130,69);(130,69)->(131,69) |

## Effect on the sampling nodes (closest pair of nodes, px)

| sample | m=16 | m=32 | m=64 | m=128 | m=256 |
|---|---|---|---|---|---|
| `tud_29000-sml` | 21.727 | 11.890 | 6.754 | 3.411 | 1.551 |
| `tud_29014-sml` | 20.105 | 10.417 | 5.737 | 2.646 | 1.095 |
| `tud_29036-sml` | 17.402 | 6.742 | 2.758 | 1.140 | 1.001 |
| `tud_29045-sml` | 12.170 | 11.375 | 5.056 | 2.920 | 1.192 |
| `tud_29060-sml` | 23.100 | 12.500 | 5.030 | 2.617 | 1.501 |
| `tud_29091-sml` | 21.485 | 9.903 | 3.861 | 2.583 | 0.915 |
| `tud_29092-sml` | 24.542 | 10.358 | 3.998 | 2.655 | 0.853 |
| `tud_car-pic1-sml` | 17.859 | 9.335 | 4.200 | 2.855 | 1.406 |
| `tud_car-pic101-sml` | 21.030 | 12.071 | 5.900 | 2.338 | 1.342 |
| `tud_car-pic109-sml` | 18.661 | 9.589 | 3.934 | 2.388 | 0.923 |
| `tud_354002-sml` | 19.532 | 9.272 | 5.236 | 1.801 | 0.804 |
| `tud_354072-sml` | 16.298 | 3.290 | 3.290 | 1.704 | 0.051 | ← closest pair 0.0515 px
| `tud_car-pic111-sml` | 23.590 | 10.187 | 5.319 | 2.281 | 1.233 |
| `tud_car-pic115-sml` | 21.235 | 10.243 | 4.521 | 2.333 | 1.321 |
| `tud_car-pic116-sml` | 14.574 | 7.197 | 3.993 | 1.896 | 1.184 |
| `tud_car-pic117-sml` | 19.158 | 10.217 | 3.774 | 2.749 | 1.302 |
| `tud_car-pic118-sml` | 24.874 | 13.087 | 6.045 | 3.022 | 1.476 |
| `tud_car-pic119-sml` | 22.186 | 11.444 | 6.189 | 2.958 | 1.561 |
| `tud_car-pic120-sml` | 22.041 | 10.917 | 5.436 | 2.566 | 1.286 |
| `tud_car-pic122-sml` | 24.652 | 12.098 | 6.153 | 3.142 | 1.405 |

## Does it propagate into the reconstructions?

* reconstructions checked: 100 (member B's delivered curves)
* **settings whose reconstruction self-intersects:**

  | sample | m | closest node pair (px) | crossing point (px) | distance from the whisker (px) |
  |---|---|---|---|---|
  | `tud_354072-sml` | 32 | 3.2898 | [(124.55, 66.936)] | [4.58] |
  | `tud_354072-sml` | 256 | 0.0515 | [(129.887, 68.889)] | [0.16] |

  Two different mechanisms, told apart by the last two columns: a crossing **at** the whisker with a near-coincident knot pair is the whisker itself (the spline is asked to pass through two knots that are microscopically apart), whereas a crossing some distance away with normal knot spacing is local ringing next to a sharp pixel step - a property of the interpolant on a staircase contour, which the whisker may or may not have provoked. D reports both as `self_crossing` and keeps the metrics either way.


## Reading

* A retraced whisker encloses no area: the rasterised contour still equals `mask_ext` exactly (IoU column), so the **silhouette geometry is not wrong**.
* What it does change is the *parametrisation*: the whisker adds perimeter that bounds nothing, so arc-length position becomes two-valued there and the equal arc-length nodes can land on top of each other.
* The diagnostic that decides whether this matters is the closest pair of sampling nodes: a whisker only harms an interpolant when it drives two knots towards coincidence, because a cubic spline through near-duplicate knots can ring and form a tiny loop.
