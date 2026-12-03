# Official B/E comparison

20 vehicles × 5 densities × 2 methods = 200 settings. q=4096; R=2048.

The independent paired unit is the vehicle (n=20); all five densities are averaged within each vehicle. SD and confidence intervals refer to vehicle differences. Tests are exploratory; two unadjusted metric p-values are shown.

| Metric | Mean B − E | Vehicle SD | 95% CI | Wilcoxon p | B better / 20 |
|---|---:|---:|---|---:|---:|
| distance_normalized | -0.0002790417 | 0.00017456801 | [-0.00036074204, -0.00019734135] | 3.8147e-06 | 19 |
| iou | 0.0025490531 | 0.0017071944 | [0.0017500615, 0.0033480447] | 9.53674e-06 | 18 |

Lower distance and higher IoU indicate better fidelity. Warnings are not exclusions. NA rows remain in raw data and failure denominators; incomplete vehicles are reported and excluded from paired inference rather than averaged over fewer densities.

Contours are pixel staircases; convergence on these data is not evidence for textbook smooth-curve spline order. IoU is quantized by image resolution.
