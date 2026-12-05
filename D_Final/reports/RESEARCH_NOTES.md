# D research notes: evaluation, cost and error reasoning

## Research question and assumptions

For the same 20 vehicle silhouettes and m=16,32,64,128,256 boundary samples, compare the geometric fidelity and reliability of B's periodic cubic spline and E's periodic linear interpolator. A's delivered reference contour and external mask are authoritative geometric references, not noise-free physical ground truth. A vehicle, not a vehicle-density row, is the independent observational unit.

B/E implement the interpolation algorithms. D's inspectable numerical core is equal-arclength resampling and exact point-to-segment distance, combined with consistent rasterized IoU and geometric diagnostics. The group must explain B's solver and E's cost analysis separately; these notes do not reassign those contributions.

## Metric and checkable cases

Let Γ be A's contour, Γhat the delivered curve, and D A's bounding-box diagonal. D resamples each closed loop to R equally spaced arclength points, excluding a repeated endpoint, and uses

E_sym/D = [mean_{p in Γ} d(p, Γhat) + mean_{q in Γhat} d(q, Γ)] / (2D).

For point p and segment a→b, let v=b−a and t=clip(((p−a)·v)/(v·v),0,1). The exact segment distance is ||p−a−tv||; a zero-length segment reduces to a point. Minimum distance over all segments includes the closing segment. This is not a nearest-vertex metric. src/metrics.py implements both directions and divides by D once. IoU is |mask_ref ∩ mask_pred| / |mask_ref ∪ mask_pred| at original image size. Vertex rounding and boundary inclusion are fixed, with no smoothing or mask resizing.

The retained tests give inspectable cases: identical curves have zero distance; concentric circles separated by 10 px have approximately 10 px symmetric distance; scaling preserves normalized distance; reversal and seam changes preserve the result; analytical overlapping rectangles verify IoU; squares and crossing polygons verify area and self-intersection; malformed/nonfinite or unresolvable coordinates are rejected or scored NA. Reference contours rasterize pixel-for-pixel to all 20 A masks. Coordinate tests compare normalized input against its pixel twin, including reliability fields.

## Computational cost matching the actual code

Define N = number of A contour vertices, q = delivered reconstruction vertices, R = equal-arclength metric samples, P = image pixels, and C = point-chunk size (256 by default).

Resampling reads the input polygon lengths and interpolates R target arclength locations. The dominant distance kernel checks R points against R closed segments in each direction: **2R² point-segment candidates**, so the main distance time is O(N + q + R²), dominated by R², with working arrays O(CR) from point chunking. Doubling R changes the dominant candidate count from 2×2048² to 2×4096², a factor of four. It need not quadruple complete runtime because I/O, validation, preprocessing and rasterization also contribute. q-doubling changes polygon preparation, not R² when R stays fixed.

Rasterization depends on q and polygon fill work at the original P-pixel grid; intersection/union scans are O(P), and masks require O(P) storage. Self-intersection checks use Shapely's spatial index when installed; worst-case candidate intersections can still be quadratic in q. Do not equate elapsed evaluator time with the B/E core algorithm cost.

B's dense partial-pivot LU and E's linear evaluator have their own operation models, owned by B/E. D applies identical q, R, masks, units and failure handling to compare fidelity fairly; it does not benchmark either algorithm here. Only the seven direct dependency versions are pinned, and the actual interpreter/platform are recorded in results/validation/run.json.

## Quantitative error relationship and what is tested

A useful conservative relationship can be derived for a fixed finite-length continuous polygonal loop, before rasterization. The distance-to-a-fixed-set function is 1-Lipschitz in position. Along arclength it is therefore 1-Lipschitz as well. If h=L/R, the error of a left-rectangle mean over intervals of length h is at most h/2: integrate the local bound |f(s)−f(kh)|≤s−kh on each interval, sum and divide by L.

The code also replaces each target polygon by chords between its arclength samples. Each subarc and its chord are within at most h/2 of an endpoint, so their Hausdorff distance is bounded by h/2. Distance-to-set values change by at most this amount. Combining the quadrature and target-polyline errors in the two symmetric directions gives the conservative bound

|E_R/D − E_continuous_polygon/D| ≤ (L_ref + L_pred) / (2 D R).

This bound assumes exact geometric arithmetic on fixed delivered polygonal loops and uniform arclength samples; it is not a prediction that errors will equal this bound or exhibit an observed first-order slope. The constants and corners matter. R-doubling over the 200 settings tests practical sensitivity of the reported metric at two resolutions and is consistent with a diminishing bound, but two resolutions cannot establish an asymptotic convergence order.

For the original interpolators, q=4096→8192 changes the polygon used to represent the fitted curve; it is evaluated using B/E's original source, not by densifying a supplied polyline. A smooth C² parametric curve on a uniform parameter grid has a chord approximation error bounded proportionally to max||C''||/q² under bounded curvature/derivatives. This is a conditional modeling statement, not a fitted order claim on pixel staircase data. A piecewise-linear curve can have the same continuous geometry at both grids yet a slightly different rasterized boundary because additional vertices are rounded separately. IoU is therefore quantized and need not follow a smooth power law in q.

Separate numerical evaluation sensitivity (q/R), contour data characteristics (pixel staircases/retraced whiskers), and interpolation/model fidelity (m and method). Small metric changes under doubling support measurement stability, not physical truth or an inference that B must win. Test failures, missing values and warnings must not be hidden.

## Official design and interpretation

The 200-setting CSVs use q=4096 and R=2048. The official R study doubles R for all 200 settings. The official q study uses D's existing complexity ranking: corner_density_per_100px + lower_region_corners + 0.5×concave_turn_sum_deg. Its top three vehicles are tud_29060-sml, tud_354002-sml and tud_29045-sml, evaluated at m=16,64,256 for both methods (18 pairs). The full selection scores and original source fingerprints remain in the q provenance JSON.

All original q/R tolerances are unchanged: |Δ normalized distance|≤max(1e-4,0.02×baseline), |Δ IoU|≤0.001. The q baseline is checked against official q=4096 coordinates. Each CSV retains both metric and reliability outcomes. The archived and freshly rerun outcomes are recorded in REPRODUCTION_REPORT.md; no third prototype method is included in official analysis.

Five sampling densities are repeated measures. For each metric, compute each vehicle's mean across all five densities, pair B−E differences across 20 vehicles, report mean/SD and a 95% t interval, and use an exploratory paired Wilcoxon test. Unadjusted p-values for two metrics are explicitly labeled. A vehicle missing any density for a metric is counted as incomplete instead of averaging a different subset. In the actual data no invalid or NA metric row occurs. Flagged but computable geometry remains in the tables.

The official comparison has lower B distance on 19/20 vehicles and higher B IoU on 18/20; aggregate normalized distances are 0.00195537225 (B) and 0.00223441395 (E), with mean IoU 0.981 and 0.978. B retains five warned settings. The tracing diagnostic checks all 100 B curves and reports two self-crossing settings at tud_354072-sml, m=32 and m=256. These are not removed or used to edit coordinates.

## Direct correspondence to the teacher's brief

| Course criterion | D evidence | Boundary of this individual package |
|---|---|---|
| Core implementation/understanding (30 team marks) | explicit distance/resampling kernel, IoU convention, analytical/geometry tests | group explains B's original spline/LU separately |
| Computational cost (20) | N,q,R,P,C definitions; 2R² candidate model; fair fixed evaluation settings | E's algorithm operation counts remain E's delivery |
| Error analysis/reliability (30) | bound/assumptions above, 200 R checks, 18 q pairs, flags and limitations | no empirical asymptotic-rate claim from two grids |
| Problem/course connection (5) | contour reconstruction, interpolation, discretization and normalized geometry | whole-group application narrative belongs in report |
| Communication/reproducibility (5) | one runner, inputs, README, eight figures, actual verification | group report ≤15 pages excluding references and live presentation still required |
| Individual contribution (10) | CONTRIBUTION.md and AI_USE.md | student must personally understand and answer Q&A |

Sources actually consulted: Numerical_Computation_Project_Student_Guide_EN.pdf, pages 1–2; A_Delivery_updated data documentation; original B_Delivery_to_D_updated reconstruction/source files; Part_E original baseline/producer and computational-cost notes; D_Final's validated metric/pipeline/test source and official results. The arclength/Lipschitz argument above is an explicit local derivation rather than a claimed external citation. This is a focused D appendix, not the final team report or a guarantee of marks.
