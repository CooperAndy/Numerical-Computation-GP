# Module D — Real-vehicle Evaluation & Reliability

本包是 D 的独立评估交付：保留 D 原始数学定义与严格检查，接入 B/E 正式预测，使用 A 更新版 20 辆车数据。B 的 Spline 和 E 的 Linear 算法由对应成员实现；本包不包含他们的完整实现。

The final evidence is **20 vehicles × 5 node densities × 2 official methods = 200 settings**, q=4096 and R=2048. The independent paired statistical unit is the **vehicle (n=20)**. D implements evaluation, dataset QA, reliability diagnostics, adapters, paired comparisons and reporting. No prediction coordinates are changed.

## Layout

- `src/`: original D metric/validation implementation and adapters; `experiments/`: reproducible command entrypoints.
- `data/reference/A_Delivery_updated/`: authoritative A ZIP contents; `data/history/`: superseded 10-vehicle reference, regression evidence only.
- `results/official/{B_Periodic_Cubic_Spline,E_Periodic_Linear}/predictions/`: 100 immutable NPY + 100 unchanged JSON per method.
- `results/official/<method>/`: raw, summary, per-vehicle, flagged, reliability and run metadata.
- `results/official/comparison/`: comparison_raw.csv (200 rows), comparison_summary.csv, paired_statistics.csv, comparison_per_vehicle.csv and comparison_metadata.json.
- `results/stability/`: official fixed-q R-doubling checks; `results/qa/`: QA mirrors. Original QA entrypoint also writes `results/dataset_*.{csv,json}`.
- `figures/qa/` and `figures/official/`: 20-vehicle evidence; `figures/pilot/` and `results/pilot/prototype_only/`: unchanged historical 10-vehicle prototypes.
- `reports/`: final QA, B/E evaluation, paired comparison, reliability, numerical stability and tracing reports.
- `archive/`: original D source/tests/docs, superseded results/reports, input hash manifests and predictions-only historical B test fixture. Everything here is historical or provenance context, not final evidence.

## Install

Validated platform: CPython **3.11.9**, Windows x64. No GPU is required. All runtime and transitive versions are pinned in `requirements.txt`; `environment.lock.json` records the actual final runtime. The previous Linux/Python 3.10.12 lock is retained under `archive/original_documentation/`.

From the extracted `D_Final` directory in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\Activate.ps1
python experiments/report_environment.py --check
python -m pytest
python experiments/run_dataset_qa.py
python experiments/run_official_evaluation.py --method-id B_Periodic_Cubic_Spline
python experiments/run_official_evaluation.py --method-id E_Periodic_Linear
python experiments/run_method_comparison.py
python experiments/run_stability_check.py
python experiments/investigate_tracing_artefacts.py
```

Or, after installation, run all eight validation stages with input-hash verification and command/time/exit-code logs:

```powershell
python experiments/reproduce.py
```

Activation is optional: substitute `.\.venv\Scripts\python.exe` for `python` in each command. If PowerShell blocks activation, use this substitution. Run from any renamed/extracted directory; no sibling teammate packages are needed. Unset an unrelated `D_REFERENCE_ROOT` environment override before reproduction. `--reference-root` remains available on individual evaluators.

`report_environment.py --check` exits nonzero if Python or library versions differ. It does not compare OS identity; OS identity is recorded explicitly in the lock/run metadata. For another runtime, retain the old lock, rerun tests and stability, and capture the new environment explicitly. This package's current lock differs from the inherited lock in Python, matplotlib, Pillow and pytest as documented in INPUT_PROVENANCE.md.

## Metrics, figures and limitations

Symmetric contour distance is the original D bidirectional mean **point-to-segment** distance after equal-arclength resampling, divided once by A's full-precision bbox diagonal D. `distance_px` has pixel units and `distance_normalized` is dimensionless. IoU is pixel intersection / union using the original `np.rint` + boundary-inclusive PIL polygon fill at original image size. No metric definition or validation threshold was changed.

The 10 final comparison figures use only official data. Density error bars are **sample SD across 20 vehicles, not SEM**. Paired statistics average the five densities per vehicle, give vehicle-based 95% t confidence intervals, and report exploratory unadjusted Wilcoxon p-values for two metrics. Missing/failure rows remain in raw tables and denominators; a vehicle missing any density for a metric is excluded from that metric's paired inference and explicitly counted.

The supplied official curves have only q=4096. The stability command doubles R (2048 → 4096) on all 200 delivered settings; it **does not claim to test actual official algorithm output at q=8192**. Prototype q-doubling tests remain pipeline evidence. No B/E algorithm is replaced with SciPy; SciPy's spline is used solely as an independent cross-check of B.

A's pixel staircase/retraced-whisker artifacts are retained and reported. IoU is quantized by pixels; report it to three decimal places. No sample is excluded and no reliability warning is suppressed. See D_TEST_REPORT.md and D_FINAL_AUDIT.md for actual executed checks and remaining limitations.

`checksums.sha256` hashes packaged files except itself. Reproduction changes result metadata/timing and therefore invalidates those distribution checksums by design; immutable source inputs can always be verified through `archive/input_file_manifest.json` or `experiments/reproduce.py`.
