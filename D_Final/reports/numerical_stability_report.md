# Official numerical stability — D academic submission

Original thresholds remain unchanged: |delta normalized distance| <= max(1e-4, 2% of baseline); |delta IoU| <= 0.001.

## Official R-doubling — 200 settings

20 vehicles x 5 densities x 2 methods; q=4096 fixed, R=2048 -> 4096. Passed 200/200, failed 0.
Evidence: results/stability/official_R_doubling.csv; stability_summary.json.

## Official q-doubling — 18 paired checks

3 vehicles x 3 densities (m=16,64,256) x 2 original algorithms; q=4096 -> 8192, R=2048 fixed. Passed 18/18; failed 0.
Max absolute normalized-distance change: 9.78575726223e-08; max absolute IoU change: 0.000749738503627.
Regenerated q=4096 baseline: 18/18 arrays bitwise identical; maximum coordinate difference 0 px.
The unchanged original B/E APIs are loaded from explicitly supplied, hash-verified external source directories. Both grids are evaluated from authoritative A sampling nodes; no polyline densification or SciPy substitution.
Full CSV includes both metric/reliability outcomes, absolute deltas, tolerances and PASS/FAIL; source fingerprints, ranking and configuration provenance are in official_q_doubling_provenance.json.

## Historical prototypes

Historical prototype experiments are retained in the separate D_Final development version, not duplicated in this submission and not used as official evidence.

Selection: the documented D complexity ranking on the authoritative 20-vehicle fleet chooses tud_29060-sml, tud_354002-sml, tud_29045-sml. The supplied archives contained no separate teammate official q-stability configuration; this is an independent rerun of the existing D 18-cell layout. External algorithms remain B/E authorship.

Only these 18 vehicle-density-method cells are covered by official q-doubling; the result is not an all-200 q-doubling claim. Pixel raster quantization and reference tracing artefacts remain limitations.
