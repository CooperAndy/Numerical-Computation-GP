# Module D: Vehicle-contour Evaluation and Reliability

Academic submission for the 2026 Numerical Computation group project, installed in this repository as `D_Final/`. This is member D's research code and evidence, not the complete five-member project. It replaces the previous development package in this directory; the earlier version remains available in Git history and in the owner's separate local full package.

**Question:** How accurately do B's periodic cubic spline and E's periodic linear interpolator reconstruct 20 real vehicle silhouettes, and how sensitive are D's measurements to sampling density and numerical evaluation resolution?

## Run

Tested with CPython 3.11.9 on Windows, CPU only. Install the seven direct dependencies:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe run.py
```

The last command checks the 20-vehicle reference masks, reevaluates all **200 official settings** at q=4096, R=2048, computes vehicle-paired statistics, checks tracing against all **100 B curves**, and recreates the eight selected figures. Archived official q/R results are already included and are used by the stability figure; the default command does not pretend to rerun them.

The repository already includes B/E's original source, so the full evaluation plus both official stability experiments can be run directly from `D_Final/`:

```powershell
.\.venv\Scripts\python.exe run.py --stability --b-root "..\B_Delivery_to_D_updated" --e-root "..\Part_E\E_module"
```

Clone with `git -c core.autocrlf=false clone https://github.com/CooperAndy/Numerical-Computation-GP.git` to preserve the source-file SHA-256 fingerprints on Windows. For an existing Windows checkout with CRLF conversion, use source directories freshly extracted from the original B/E ZIPs (or a clean checkout with `core.autocrlf=false`). This changes line-ending handling only; source hashes still reject a different algorithm version.

For stand-alone use, separately obtain and extract `B_Delivery_to_D_updated.zip` and `Part_E.zip` from the team deliveries, then pass their B root and E_module root to the same flags.

## Read the code and outputs

| Research task | Code | Evidence |
|---|---|---|
| Symmetric Mean Contour Distance | src/metrics.py | pixel and normalized distance in official_raw.csv |
| IoU and fixed image-size polygon filling | src/metrics.py, src/rasterization.py | iou, raster_area, reference_area |
| Self-intersection, bounds, unreliable geometry | src/curve_validation.py, src/pipeline.py | official_flagged.csv, official_reliability.csv |
| Load A data and unchanged B/E predictions | src/data_loader.py, src/adapters/ | data/reference/, results/official/*/predictions/ |
| 20 vehicles × five m values × two methods | experiments/final_workflow.py, tables.py | results/official/*/official_*.csv |
| Vehicle-paired spline/linear comparison | final_workflow.paired_statistics | results/official/comparison/paired_statistics.csv |
| R-doubling, all 200 settings | experiments/official_stability.py | results/stability/official_R_doubling.csv |
| q-doubling, 18 original-algorithm pairs | experiments/official_q_stability.py | official_q_doubling.csv, summary and provenance JSON |
| Full 100-curve tracing investigation | experiments/investigate_tracing_artefacts.py | results/tracing_artefacts.csv and reports/tracing_artefacts.md |
| Eight final research figures | experiments/final_figures.py | figures/*.png |

`src/paths.py`, `integration.py`, `environment.py`, `sample_selection.py` and `qa.py` support the research code. `prototype_methods.py` remains because the unchanged prediction interface imports it and selected coordinate tests use it as a fixture; it is not called to generate official B/E results. Historical prototype experiments/results, development audit archives and adapter/export test suites are not included.

`reports/RESEARCH_NOTES.md` explains formulas, cost, error reasoning, interpretation and how D's evidence relates to the brief. `reports/CONTRIBUTION.md` separates D's work from B/E's algorithms. `REPRODUCTION_REPORT.md` records the actual submitted run and comparison with D_Final. `AI_USE.md` declares substantive AI assistance and the remaining student/team review requirement.

## Fixed experiment design

- A authority: A_Delivery_updated, 20 distinct vehicles; m={16,32,64,128,256}.
- B and E: 100 original float64 (4096,2) pixel-coordinate arrays + unchanged JSON sidecars per method. Same nodes, images, masks, q and R for both.
- Symmetric distance averages exact point-to-segment distances in both directions after equal-arclength resampling; normalized once by A's full-precision bbox diagonal D. IoU uses original-size masks with np.rint vertex rounding and PIL boundary-inclusive filling. Core formulas and thresholds are unchanged.
- Independent paired units are **20 vehicles**; five densities are repeated measurements, averaged within vehicle before statistical tests. Figure error bars show vehicle **SD, not SEM**. Wilcoxon p-values for two metrics are exploratory and unadjusted.
- Official R-doubling: **200 checks**, q=4096 fixed, R=2048→4096.
- Official q-doubling: **18 pairs**, three complexity-selected vehicles × m={16,64,256} × B/E; q=4096→8192, R=2048 fixed. Original algorithms are reevaluated; no delivered-polyline densification or SciPy substitute.
- Original stability limits: |Δ normalized distance| ≤ max(1e-4, 0.02 × baseline); |Δ IoU| ≤ 0.001.

Both official stability experiments have been run and are archived; the simplified submission is also actually rerun. Its full 200-setting fidelity check is documented in REPRODUCTION_REPORT.md. Original prediction coordinates and core mathematical source were preserved. Reports honestly distinguish archived inputs from newly executed outputs.

## Input sources and ownership

Included A reference data came directly from `A_Delivery_updated.zip`; an A copy embedded inside B's delivery is never used. Included B predictions came from `B_Delivery_to_D_updated.zip`; E predictions came from `E_Periodic_Linear_100_predictions.zip`. Archive fingerprints are in `configs/input_sources.json`. To obtain missing inputs, use those original team deliveries; to regenerate them, B's `experiments/reconstruct_for_d.py` accepts `--a-delivery` and `--output`, and Part_E's `experiments/official_predictions.py` accepts `--a-root`, `--b-root`, `--output`, `--m-values` and `--q`. Preserve their metadata and pixel-coordinate conventions.

D implements the distance/evaluation/reliability framework, not B's Spline/LU or E's Periodic Linear algorithm. They remain their authors' source and contribution. The q experiment fits normalized A nodes with those exact source versions and converts back to original pixels. The teacher's supplied project brief and the actual source deliveries are the sources consulted for this submission organization; algorithm ownership is recorded in CONTRIBUTION.md.

## Interpretation and limits

In the unchanged official comparison B has lower vehicle-mean normalized distance on 19/20 vehicles and higher vehicle-mean IoU on 18/20. B has five warned settings; neither method has invalid/NA outcomes. Tracing checks all 100 current B curves and finds tud_354072-sml at m=32 and m=256; a partial or duplicate grid fails instead of selecting the old 50-curve fixture.

The 18 q checks pass; the measured maximum IoU change is approximately **0.0007497385**, not the teammate's unavailable-configuration reference value 0.000506. This difference is retained honestly; it does not exceed 0.001. q evidence covers only 18 selected pairs, not every vehicle. Pixel staircase references, raster quantization, small fleet size and exploratory statistics limit interpretation. IoU should generally be reported to three decimal places.

The group still needs its own final report (≤15 pages excluding references), presentation/Q&A and a team-agreed AI declaration. This D package supplies identifiable individual evidence; it does not claim to replace B/E's core implementation/cost discussion or to guarantee a grade.
