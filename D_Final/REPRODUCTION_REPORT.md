# Actual reproduction record — D_Submission

Executed on 2026-12-05 (Asia/Shanghai). This is evidence from running the simplified package, not only from copied D_Final outputs.

- pytest: **77 passed**, 0 failures/errors/skips; JUnit measured 9.562 s.
- Official evaluation: 100 B + 100 E settings at q=4096, R=2048.
- Independent comparison: all 16 formal CSVs match D_Final; 200 raw method-settings, per-vehicle tables, reliability, summaries and paired statistics. No scientific/categorical value differs. The numeric comparison tolerance was 1e-14 and the observed maximum difference was 0. Timing eval_time_s is excluded.
- Dataset QA: 1460 checks, 1453 PASS, 7 WARN, 0 FAIL; all reference masks match their rasterized contours.
- Official R-doubling: **200/200 pass**; q fixed at 4096, R=2048→4096.
- Official q-doubling: **18/18 pass**; q=4096→8192 at R=2048. All 18 regenerated baselines are bitwise identical to official inputs (0 px coordinate difference). Max normalized-distance change 9.78575726223e-08; max IoU change 0.000749738503627.
- All 100 B curves are checked for tracing; tud_354072-sml at m=32 and m=256 are the two self-crossing settings. No historical 50-curve fixture is present or implicitly selected.
- Source/data preservation: 7 byte-identical core modules; 687 byte-identical retained input files; all 1893 delivered full-version files and 9 original ZIPs unchanged.
- Eight selected figures were generated and visually inspected. All official figures use official results; no historical 10-vehicle figure is included.

## Executed command stages

| Stage | Exit | Seconds |
|---|---:|---:|
| Dataset/reference-mask QA | 0 | 4.21 |
| B_Periodic_Cubic_Spline evaluation | 0 | 83.19 |
| E_Periodic_Linear evaluation | 0 | 92.21 |
| Paired vehicle statistics and research figures | 0 | 8.15 |
| Tracing: complete official 100-curve B grid | 0 | 1.69 |
| Official R-doubling: 200 settings | 0 | 643.98 |
| Official q-doubling: 18 paired checks | 0 | 37.43 |
| Numerical stability figure | 0 | 1.23 |

The one-shot command was actually run: `python run.py --stability --b-root <original B root> --e-root <original E_module root>`. Exact expanded paths are in results/validation/1_execution.json. Key test execution, full output log, JUnit, environment, run stages and a compact verification summary are under results/validation/. The optional `experiments/check_results.py --full-root ../D_Final` cross-check was also actually executed; it is not required for the teacher to run the packaged study.

## Runtime and external dependency identity

Actual runtime: Python 3.11.9; Windows-10-10.0.26300-SP0. Packages: numpy 2.2.6, scipy 1.15.3, matplotlib 3.10.7, pandas 2.3.3, Pillow 12.0.0, shapely 2.1.2, pytest 8.4.2. These direct versions match requirements.txt. This simplification reused that installed matching environment; it does not claim an additional independent clean pip installation was performed for this specific package.

External B spline/LU and E PeriodicLinear source files were verified against the source fingerprint lock before the original algorithms were reevaluated. Both grids use the original normalized-node fit and pixel inverse transform. Generated q arrays are not duplicated on disk in the academic package; the CSV and source/provenance records are sufficient to reproduce them with the documented original sources. D does not claim B/E authorship.

## Limits, warnings and corrections

No final required check failed. The first reduced-test extraction omitted a shared coordinate-assertion helper and a closure helper import; both were restored using the original helper/alias and the complete selected suite was rerun, yielding the passing result above. Original development materials retain the intermediate work; the submission keeps the final test record.
Formal q coverage remains 18 pairs on the existing complexity-selected vehicles, not all 200 settings. q=4096 official comparison inputs and all original coordinates are preserved. Seven reference-QA warnings and five B geometry warnings are intentionally retained; there are no invalid/NA official settings. The source-independent peer value 0.000506 was not copied or targeted; without that configuration its difference from our 0.0007497385 remains unexplained. Numerical stability supports reproducibility of measurements, not physical correctness of the traced silhouette or a textbook smooth-curve convergence rate.
AI_USE.md is a truthful D-specific draft; student review, team agreement, final group report and Q&A still require the students.
