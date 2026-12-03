# Convergence-order diagnostic

* outputs: `convergence_diagnostic.csv`, `fig11_convergence_diagnostic.png`
* q=8192, R=2048, m = [16, 32, 64, 128, 256, 512, 1024]

| target kind | method | apparent order in 1/m (full range) | order over m=16..256 |
|---|---|---|---|
| smooth | `TEMP_SciPy_Periodic_Spline` | 4.06 | 4.44 |
| smooth | `D_LIN_Periodic_Linear` | 2.05 | 2.00 |
| staircase | `TEMP_SciPy_Periodic_Spline` | 0.99 | 0.88 |
| staircase | `D_LIN_Periodic_Linear` | 1.03 | 0.97 |

Textbook orders: piecewise linear O(h^2), cubic spline O(h^4).
Interpretation is written up in `reports/failure_case_analysis.md`.
