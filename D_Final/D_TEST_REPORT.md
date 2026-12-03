# D Final Test Report

Final organization date: 2026-12-02 (Asia/Shanghai).

Working-copy suite (before the final figure-selection regression was added): **240 passed, 0 failed, 0 errors, 0 skipped**; pytest measured 148.431 s.
Fresh extraction + independent clean virtual environment: **241 tests, 0 failures, 0 errors, 0 skips**. Installation from requirements.txt exited 0; all eight documented reproduction stages exited 0.

Dataset QA: 1460 checks on 20 vehicles; 1453 PASS, 7 WARN, 0 FAIL. All 20 rasterized reference contours reproduce the delivered masks exactly.

Official grid: 100 B + 100 E settings, each complete over 20 IDs and m={16,32,64,128,256}; q=4096, R=2048, float64 pixel coordinates. All 100 B arrays match the updated delivery and all 200 prediction/sidecar pairs remain unchanged.

| Method | Mean distance / D | Mean IoU | Warned settings | Invalid | NA |
|---|---:|---:|---:|---:|---:|
| B_Periodic_Cubic_Spline | 0.00195537225 | 0.981 | 5 | 0 | 0 |
| E_Periodic_Linear | 0.00223441395 | 0.978 | 0 | 0 | 0 |

Vehicle-paired comparison averages the five densities within each vehicle (n=20). B has lower distance on 19/20 vehicles and higher IoU on 18/20. Tests are exploratory and p-values for the two metrics are unadjusted.

| Metric | Mean B − E | 95% vehicle-based CI | Wilcoxon p |
|---|---:|---|---:|
| distance_normalized | -0.000279041699 | [-0.000360742045, -0.000197341354] | 3.814697e-06 |
| iou | 0.0025490531 | [0.00175006155, 0.00334804465] | 9.536743e-06 |

Official stability: **200/200 pass**, R=2048→4096 with q=4096 fixed. Original tolerances are unchanged. The clean-extraction run independently passed all 200 again.

Fresh-directory raw metric and reliability values reproduce at absolute tolerance 1e−14; only eval_time_s is excluded from equality. Executable source and all 751 authoritative input files are identical between the verified extraction and final package. Documentation/log/inventory updates were added after execution; executable code and immutable inputs were not changed.

## Executed clean-extraction commands

| Command | Exit | Seconds |
|---|---:|---:|
| `python experiments/report_environment.py --check` | 0 | 5.56 |
| `python -m pytest --junitxml=C:\Users\a1369\Documents\Codex\2026-12-02\e-university-uic-numerical-computation-goup\work\fresh\D_Final\results\reproduction\fresh_run\pytest.xml` | 0 | 172.62 |
| `python experiments/run_dataset_qa.py` | 0 | 10.70 |
| `python experiments/run_official_evaluation.py --method-id B_Periodic_Cubic_Spline` | 0 | 83.86 |
| `python experiments/run_official_evaluation.py --method-id E_Periodic_Linear` | 0 | 83.11 |
| `python experiments/run_method_comparison.py` | 0 | 7.12 |
| `python experiments/run_stability_check.py` | 0 | 429.09 |
| `python experiments/investigate_tracing_artefacts.py` | 0 | 0.79 |

## Remediated initial failures

The first fresh-extraction suite had 239 passes and one skipped historical geometry check because that test still searched a sibling D_module directory. Its fixture path was corrected to the packaged official predictions; the final independent full suite was rerun with zero skips. Both fresh-suite logs are retained.
The first environment check against the inherited Linux/Python 3.10.12 lock exited 1. Original lock and requirements are archived; actual final Python 3.11.9/Windows runtime is locked explicitly (see INPUT_PROVENANCE.md).
The initial full pytest run had 188 passed, 1 failed and 51 setup errors: Windows denied access to the shared pytest temp root, and one test assumed the directory name D_module. The final pytest.ini uses a local .pytest-tmp root, and the path assertion now checks the actual module location. A B adapter flat-folder discovery defect surfaced during the first evaluation; parent-directory parsing was fixed with a 100-array regression check. The remediated full suite and fresh extraction pass; failed-run logs remain available.

## Preserved implementation and evidence

Core metrics.py, curve_validation.py, rasterization.py, pipeline.py, data_loader.py, integration.py and qa.py are byte-identical to original D. Source snapshots and every original test are retained; only packaging-specific paths/fixtures were updated in active tests. The 39 new integration regressions cover unchanged core source, strict E metadata/grid failures, B flat-folder loading, packaged reference priority, paired independent units, missing-data handling, SD aggregation and CLI routing. All original 10-vehicle prototype result/figure bytes remain intact and separate.

## Remaining warnings and limitations

Seven QA warnings and five B geometry warnings are retained. No invalid or NA settings occurred. Official q-doubling is not tested because the deliveries contain only q=4096; no substitute algorithm or interpolated output is presented as an official q=8192 curve. Pixel staircases/retraced whiskers, raster quantization, small vehicle sample and exploratory multiple-metric inference remain limitations. No outstanding failed required check remains.

Full logs, JUnit XML, exit codes and elapsed times: results/reproduction/. Ten final comparison figures were visually inspected as a contact sheet and representative/full flagged plots; final PNG/SVG artifacts and source table references are in figures/official/comparison/figure_manifest.json. Historical reports are labeled and archived.
