# D submission simplification summary

Date: 2026-12-05 (Asia/Shanghai). D_Submission is a new academic package; no original D_Final file or original ZIP was deleted, moved or overwritten.

| Measure | Full D_Final | Academic D_Submission | Reduction |
|---|---:|---:|---:|
| Delivered files | 1893 | 778 | 58.9% |
| Python files, including archived copies | 86 | 30 | 65.1% |
| Python physical lines, including archived copies | 18074 | 4912 | 72.8% |
| Active Python files (src/experiments/tests/root) | 43 | 30 | 30.2% |
| Active Python physical lines | 8603 | 4912 | 42.9% |

Method: all delivered files are counted, including dataset and prediction inputs. Python physical lines include comments, docstrings and blank lines. __pycache__, pytest caches/temp trees and virtual environments are excluded from both counts and the ZIP. Active code excludes archival snapshots; the second code comparison avoids inflating the reduction by counting archived duplicates. Required data dominate the remaining file count: 200 official predictions each with a mandatory sidecar, plus A contours/masks/nodes/images.

## Omitted from this submission, retained in D_Final

| Content | Why omitted |
|---|---|
| Historical 10-vehicle results, masks/reference drop, pilot figures and SciPy-vs-prototype comparisons | Not official final 20-vehicle research evidence |
| archive/ source snapshots, old reports, previous official runs and historical B fixtures | Duplicate development/provenance material; remain preserved in full version |
| Generated q=4096/q=8192 arrays for 18 checks | Scientific outcomes/provenance are archived in CSV/JSON; arrays are evaluated on demand without duplicating them in the package |
| Repeated QA/method-specific/extra exploratory figures and duplicate SVG copies | Keep eight final PNG research figures and their code instead |
| Most adapter, registry/export, environment-lock, package-path and audit tests | Keep 77 direct metric, rasterization, anomaly, coordinate, grid, paired-unit and stability checks |
| Full file inventory, checksum tree, frozen-development guard and elaborate reproduction audit | Replace with one runner, a small verification record and external-source fingerprints needed for q reproducibility |
| Unused original experiment CLIs and historical branches | Extract validated table/statistic functions; retain necessary source helpers without rewriting the numerical kernels |

## Retained

Seven numerical/data/QA core modules are byte-identical. The original B/E adapter/dependency helpers remain where required. Original 200-setting inputs, CSVs, statistics, flags and reliability tables are retained or reproduced with identical scientific values. Official q (18 pairs) and R (200 settings) evidence is included and actually rerun. Formal tracing validates all 100 B curves and the two existing crossings. Input provenance, a focused research note, ownership statement and AI disclosure are retained.

The small prototype_methods.py helper is retained solely because unchanged integration.py imports it and selected coordinate tests use it. It is not an official competing method and no historical pilot outputs are included. Keeping this dependency avoids rewriting verified prediction interfaces simply to remove a file.

## Actual verification and remaining issues

77 tests pass with zero failures/errors/skips. All 16 official CSV tables (including 200 raw settings and paired statistics) match D_Final numerically and categorically; only eval_time_s is excluded. Maximum compared numeric difference is 0. Both complete stability CSVs also match the full version within 1e-14 (actual maxima are in verification.json). Every retained original data/prediction input matches byte-for-byte, as do seven core modules. All original D_Final files and original ZIPs remain unchanged.

No required experiment/test remains failed. External original B/E source directories are needed only to rerun q generation, not to evaluate the included predictions. The 18-pair q study is not all-200 q coverage. Seven QA and five B geometry warnings remain. The teammate reference IoU-change value 0.000506 cannot be reconciled without its unavailable configuration; the actual value 0.0007497385 is preserved. Student review, a team-agreed AI declaration, the ≤15-page group report and live presentation/Q&A remain the team’s responsibility.
