# Official metric stability

All 200 delivered settings from 20 vehicles tested with R=2048 → 4096, q fixed at 4096. Passed: 200; failed: 0.

Original tolerances: |Δ distance/D| ≤ max(1e−4, 0.02 × baseline); |Δ IoU| ≤ 0.001. No thresholds changed.

Official deliveries contain only q=4096. Actual algorithm output at q=8192 was not supplied; official q-doubling is NOT tested. Prototype q tests in pytest do not establish official q convergence.

The original prototype stability report is retained in archive/previous_reports/. It is historical pipeline evidence.
