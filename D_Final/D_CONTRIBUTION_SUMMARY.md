# D Contribution Summary — Real-vehicle Evaluation & Reliability

D owns the independently reproducible evaluation framework, not B's periodic cubic spline solver or E's periodic linear interpolator/cost experiments.

- **Evaluation framework:** a shared prediction contract and pipeline evaluate both official methods under identical reference masks, pixel coordinates, q=4096 and R=2048. Strict file/metadata/grid validation rejects missing, duplicate or contradictory settings. Original input bytes are retained and hashed.
- **Symmetric Contour Distance:** equal-arclength resampling and exact bidirectional point-to-segment means, reported in pixels and normalized once by A's full-precision bbox diagonal.
- **IoU:** original-size mask intersection/union under one documented, boundary-inclusive rasterization convention, with explicit empty-mask/shape behavior.
- **Reliability:** nonfinite geometry, closure, short/duplicate segments, crossings/tangencies/coincident overlaps, image bounds, area and overshoot diagnostics. Computable flagged metrics remain in evidence; invalid/NA outcomes are explicit.
- **Dataset QA:** 1460 checks over the authoritative 20-vehicle A delivery: 1453 PASS, 7 WARN, 0 FAIL; reference rasterization matches all 20 masks pixel-for-pixel. No samples or tolerances were changed.
- **B/E integration:** read-only B vocabulary adapter and strict E D-format adapter; 100 official curves per method. B's updated archive matches all 100 previously stored arrays. D does not implement or replace either official algorithm.
- **Statistical comparison:** 200 method-settings on 100 paired vehicle-density cells. Independent paired units are 20 vehicles, averaging five repeated densities per vehicle; vehicle-based confidence intervals and exploratory paired Wilcoxon tests are reported for both metrics.
- **Numerical stability:** official delivered curves are checked with R doubled to 4096; actual official q=8192 predictions were not supplied and official q-doubling is not claimed. Existing prototype q tests and independent SciPy checks remain separately labeled numerical diagnostics.
- **Tracing artifacts:** retraced pixel whiskers/tangencies are diagnosed without changing A's references or excluding vehicles. Genuine geometric warnings remain visible.

Main official findings: B has lower per-vehicle mean normalized distance on 19/20 vehicles and higher mean IoU on 18/20. Across all repeated settings, mean normalized distance is 0.00195537 (B) versus 0.00223441 (E); mean IoU is 0.981 versus 0.978. B has 5 warned settings, E has 0; neither method has an invalid or NA setting. The mean paired B−E differences are −0.000279042 for normalized distance and +0.00254905 for IoU.

Limitations: only 20 vehicles; pixel staircase references and quantized masks; exploratory unadjusted p-values for two metrics; fixed-q official inputs; geometric fidelity does not establish physical/perceptual plausibility or smooth-curve convergence order. Historical prototypes are not a third official method. D's final package includes evaluation code, immutable official inputs and results, reports, figures, tests and environment/provenance records; B/E full source remains in their individual deliveries.
