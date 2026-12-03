# Module D — evaluation pipeline for periodic cubic spline vehicle-contour reconstruction

**Project:** Numerical Computation Group Project — periodic cubic spline 2-D vehicle outer
contour reconstruction.
**Owner:** member D (evaluation). **Status:** implemented, tested, pilot executed.

Module D answers one question, reproducibly: *given A's reference contour / mask and some
reconstructed curve, how good is the reconstruction, and can that number be trusted?*
It is independent of members A, B and E's code: it only reads A's delivered
`reference_v2/` dataset (read-only) and accepts curves from anyone through a documented
file/in-process interface.

> **Prototype warning.** Every number under `results/pilot/prototype_only/` was produced
> by module D's *own* two prototype interpolants, which exist only to exercise the pipeline:
> `TEMP_SciPy_Periodic_Spline` (a scipy stand-in) and `D_LIN_Periodic_Linear` (a stand-in for
> member E's baseline). They are **not** the group's deliverables. Per the team assignment,
> member B owns the official periodic cubic spline solver (the LU-based implementation —
> module D deliberately does not implement it) and member E owns the **periodic piecewise
> linear baseline**, the computational-cost analysis, and integration/reproducibility. The
> intended official identifiers are `B_Periodic_Cubic_Spline` and `E_Periodic_Linear`
> (`E_Periodic_Linear` to be confirmed with member E). Plug them in through
> `src/integration.py` and re-run the pilot into `results/pilot/official/`.

---

## 1. Layout

```
D_module/
├── src/
│   ├── paths.py                 reference-root discovery (no hardcoded machine paths)
│   ├── data_loader.py           Dataset / Sample, transforms, curve loading
│   ├── qa.py                    72 automated dataset-integrity checks per sample
│   ├── metrics.py               IoU + symmetric contour distance
│   ├── rasterization.py         closed curve -> filled binary mask (one convention)
│   ├── curve_validation.py      reliability checks (self-intersection, bounds, area, ...)
│   ├── prototype_methods.py     the two isolated prototypes (linear, TEMP scipy spline)
│   ├── sample_selection.py      objective selection of representative vehicles
│   ├── pipeline.py              one reconstruction -> one metric row (shared by all runs)
│   ├── integration.py           B/E plug-in interface + .npy/.json exchange format
│   ├── environment.py           capture/diff the execution environment
│   └── plotting.py              all figures
├── experiments/
│   ├── run_dataset_qa.py            stage 1: dataset QA
│   ├── run_vehicle_evaluation.py    stage 2: the 100-setting pilot
│   ├── run_stability_check.py       stage 3: numerical evaluation stability
│   ├── run_convergence_diagnostic.py stage 4: why the observed order is ~1
│   └── report_environment.py    print / record / --check the environment
├── tests/                       151 pytest tests
├── results/                     CSV / JSON outputs (pilot/prototype_only, pilot/official)
├── figures/                     qa/, pilot/
├── reports/                     markdown reports
├── D_TEST_REPORT.md             what was implemented, run, passed, is still open
└── requirements.txt
```

## 2. Environment

Everything in `results/` was produced by **CPython 3.10.12 on Linux
(Linux-6.8.0-138-generic x86_64)** on 2026-11-12, with numpy 2.2.6, scipy 1.15.3,
matplotlib 3.10.9, pandas 2.3.3, Pillow 12.3.0, shapely 2.1.2, pytest 9.2.0. No GPU and no
network access are needed.

That environment is recorded mechanically rather than asserted in prose:

```bash
python experiments/report_environment.py            # print what this machine has
python experiments/report_environment.py --check     # diff against environment.lock.json
python experiments/report_environment.py --json      # write results/environment.json
```

`environment.lock.json` holds the captured baseline and `run_metadata.json` in each results
folder holds the environment of the run that wrote it. `requirements.txt` pins the same
versions, but note honestly: those packages were **already present** in the sandbox where
the runs happened (partly from the image, partly from PyPI), so `pip install -r
requirements.txt` is an untested install recipe for other machines, not a verified one.

So on a different platform (for example Windows) `--check` will legitimately fail. That is
the expected path: install the pinned versions, then re-run `python -m pytest` and
`python experiments/run_stability_check.py` before quoting any number that was produced on
the other machine, and re-record with `--write-lock` once they pass.

`scipy` is needed only for `TEMP_SciPy_Periodic_Spline` and the paired statistical tests;
`shapely` only for self-intersection detection (a pure-numpy grid fallback exists in
`curve_validation._self_intersection_grid`).

**Locating the dataset.** `reference_v2` is the only authoritative reference. Resolution
order: `--reference-root` → `$D_REFERENCE_ROOT` → `<repo>/A_Delivery/reference_v2`.
The legacy `A_Delivery/reference/` directory is never read (asserted by
`tests/test_data.py::test_module_d_uses_reference_v2_and_never_the_legacy_folder`).
No original dataset file is ever opened for writing
(`tests/test_data.py::test_dataset_does_not_write_into_reference_v2`).

## 3. How to run

```bash
cd D_module

# 0. (optional) confirm this machine matches the environment the results came from
python experiments/report_environment.py --check

# 1. unit + integrity tests (~60 s)
python -m pytest -q

# 2. dataset QA over all 10 samples -> results/dataset_qa.csv, reports/dataset_qa_report.md
python experiments/run_dataset_qa.py

# 3. the pilot: 10 vehicles x m={16,32,64,128,256} x 2 methods = 100 settings (~50 s)
python experiments/run_vehicle_evaluation.py --save-predictions

# 4. numerical evaluation stability (3 vehicles, m={16,64,256}) (~55 s)
python experiments/run_stability_check.py

# 5. convergence-order diagnostic (~75 s)
python experiments/run_convergence_diagnostic.py
```

Useful switches on the experiment scripts: `--reference-root`, `--ms 16,64`,
`--methods`, `--samples tud_29045-sml,...`, `--q`, `--R`, `--no-figures`, `--out-dir`,
`--figures-dir`. Experiments print what they wrote and exit non-zero when a check fails
(`run_dataset_qa.py`, `run_stability_check.py`). Everything is deterministic: there is no
randomness in the pipeline, and repeated runs give bit-identical CSV rows.

## 4. Coordinate conventions

All geometry is handled in **original image pixel coordinates**, `(x, y)` with y growing
downward. `mask_ext` PNGs are 255 = vehicle, 0 = background. A's contour files carry a
duplicated first/last point (closure); the sampling nodes do **not**.

Normalisation and its inverse use each sample's full-precision `nodes/<key>_transform.json`
values (`x_c`, `y_c`, `D` = bounding-box diagonal), never the 3-decimal rounded values in
`manifest.csv`:

```
x_norm = (x - x_c) / D          y_norm = (y - y_c) / D
x      = x_norm * D + x_c       y      = y_norm * D + y_c
```

`src/data_loader.normalize / denormalize` implement this;
`src/pipeline.resolve_to_pixel` refuses to run without an explicit `coordinate_system`
declaration, so a curve's space is never guessed.

## 5. The metrics

### 5.1 IoU — `metrics.calculate_iou(reference_mask, predicted_mask)`

Both masks are converted to boolean arrays (`!= 0`), their shapes must match (a mismatch
raises, telling you to re-rasterise at the original size instead of resizing), and
`IoU = |A ∩ B| / |A ∪ B|` over pixels. Empty masks are explicit: both empty → `1.0`
(they agree on every pixel), exactly one empty → `0.0`. `iou_details()` additionally
returns the intersection / union / per-mask areas.

### 5.2 Rasterisation — `rasterization.rasterize_curve(curve_xy, image_shape)`

Closed curve → filled binary mask at the **original image size**, no resizing, no
smoothing. The single documented convention is: vertices are rounded with `np.rint`
(round-half-to-even) to integer pixel indices and the polygon is filled with PIL's
non-anti-aliased, boundary-**inclusive** scan-line fill — so an axis-aligned integer
square spanning 10..40 fills 31×31 px, not 30×30. The same call is used for the reference
contour and for every reconstruction of both method families, which is what makes IoU
comparable. Out-of-image coordinates are clipped by the rasteriser; coordinates of absurd
magnitude (>10⁶ px) are rejected as a broken transform rather than silently clipped.

Audit result (spec §4): rasterising A's reference contour reproduces `mask_ext`
**pixel-for-pixel on all 10 samples (IoU = 1.000000, 0 mismatching pixels)** — see
`results/dataset_summary.json → raster_vs_mask_ext`. The convention is therefore the same
one A's masks were produced with; no discrepancy needed investigating and no reference mask
was modified. `raster_vs_mask_report()` is the tool that would localise a discrepancy
(`raster_only_area` vs `mask_only_area`, and how close the mismatch sits to the boundary).

### 5.3 Symmetric contour distance — `metrics.symmetric_contour_distance(...)`

Let Γ be the reference contour and Γ̂ the reconstruction, D the reference bbox diagonal,
R = 2048 (default):

```
E_sym = 1/(2D) · [ mean_{p∈Γ} d(p, Γ̂) + mean_{q∈Γ̂} d(q, Γ) ]
```

* `resample_closed_curve_arclength(curve, R)` puts R points at **equal arc length** (not
  equal parameter) on each loop, spanning [0, L) so the seam is covered without weighting
  the duplicated endpoint twice.
* `point_to_segment_distance` / `point_to_polyline_distance` give **exact point-to-segment**
  distances (never nearest-vertex), include the closing segment, degrade gracefully on
  zero-length segments, and are vectorised with chunking over points (memory ≈ chunk × R).
* Distances are computed in pixels; the pixel means are divided by D **exactly once**.
* Returns `distance_px` (mean symmetric distance), `distance_normalized` (E_sym), the two
  one-sided means, and the max deviations.

Sanity properties that are unit-tested: identical curves → 0; symmetry; invariance to
orientation reversal and to cyclic re-indexing of the seam; exact 10 px for two concentric
circles 10 px apart; scale invariance of the normalised value; no NaN/inf for degenerate
segments; chunk size does not change the result.

### 5.4 Reliability — `curve_validation.validate_curve(...)`

Checks non-finite coordinates, explicit closure vs interpreted closing edge (an anomalous
closing edge is flagged), duplicate consecutive points, extremely short segments,
self-intersection — classified into true **crossings** and pixel-level **tangencies** —
out-of-image extent, bounding-box expansion vs the reference, signed/zero area, area-ratio
and a spline-overshoot proxy (max deviation from the reference > 10 % of D).

It returns `status ∈ {valid, valid_with_warnings, invalid}`, `warnings`, `failure_reason`,
`self_intersection`, `n_crossings`, `n_tangencies`, `out_of_bounds`, `area`, `signed_area`,
`bbox`, plus `distance_computable` / `iou_computable`. **Problematic curves are never
discarded**: if a metric is computable it is kept and the row is flagged; if it is not, the
cell is `NA` and `failure_reason` says why. Failure rates are reported separately in
`vehicle_summary.csv`.

## 6. Reproducing the pilot numbers

`experiments/run_vehicle_evaluation.py` writes

| file | content |
|---|---|
| `results/pilot/prototype_only/vehicle_raw.csv` | 100 rows × 37 columns: sample_id, method, m, q, R, distance_px, distance_normalized, iou, self_intersection, out_of_bounds, validity_status, failure_reason + diagnostics |
| `results/pilot/prototype_only/vehicle_summary.csv` | per (method, m): n_vehicles, mean/SD/median distance, mean/SD/min IoU, valid / warning / invalid counts, NA count, self-intersection and out-of-bounds counts, failure count and rate |
| `results/pilot/prototype_only/vehicle_summary_overall.csv` | same, pooled over m, per method |
| `results/pilot/prototype_only/vehicle_per_sample.csv` | paired per-vehicle spline vs linear distance and IoU |
| `results/pilot/prototype_only/vehicle_flagged.csv` | the rows whose status ≠ `valid` |
| `results/pilot/prototype_only/statistics.json` | paired statistics, convergence slopes |
| `results/pilot/prototype_only/pilot_report.md` | generated report with all tables |
| `results/pilot/prototype_only/run_metadata.json` | versions, parameters, dataset summary, wall time |
| `results/pilot/prototype_only/predictions/` | every reconstruction as `.npy` + `.json` (the B/E exchange format) |
| `figures/pilot/fig01…fig09*` | the requested figures |

Statistical rules applied: the unit of analysis is the **vehicle (n = 10)**; the five
densities are repeated measures on the same vehicles, so the headline paired test averages
over m per vehicle (per-m tests are reported as descriptive only); failed reconstructions
stay in the denominator; no claim is made that a spline must beat the linear interpolant —
the sign and size of the difference is simply reported with its paired p-value.

## 7. Integrating member B and E outputs

Interface: `src/integration.py`.

Two official methods are expected, and module D's two prototypes must not be confused
with them:

| official identifier (proposed) | owner | replaces D prototype | note |
|---|---|---|---|
| `B_Periodic_Cubic_Spline` | member B — periodic cubic spline solver (LU-based core implementation) | `TEMP_SciPy_Periodic_Spline` | D does not implement or benchmark B's solver |
| `E_Periodic_Linear` | member E — periodic piecewise linear baseline (+ computational cost, integration & reproducibility) | `D_LIN_Periodic_Linear` | identifiers subject to confirmation with E |

**In process**

```python
from integration import register_method
register_method("B_Periodic_Cubic_Spline", my_solver)   # my_solver(nodes_xy, nodes_t, q) -> (q, 2)
```

```
expected input : sample_id, m, nodes_xy (m, 2) pixel, nodes_t (m,) in [0,1), q,
                 transform metadata (x_c, y_c, D, bbox, width, height)
expected output: curve_xy (q, 2), q, coordinate_system ∈ {pixel, normalized}, status
```

`nodes_xy` / `nodes_t` are A's sampling nodes exactly as delivered (pixel coordinates, no
endpoint duplicate, `t = k/m` equal arc-length spacing). The curve must contain `q` points
and must **not** duplicate the endpoint; `PredictionRecord` records
`endpoint_duplicated` so a mistake shows up in the metadata instead of silently weighting
the seam twice.

**On disk** (drop files in a directory and evaluate them):

```
<sample_id>__<method>__m<m>.npy      (q, 2) float64
<sample_id>__<method>__m<m>.json     {"sample_id","method","m","q",
                                      "coordinate_system","status","notes"}
```

```bash
python - <<'PY'
import sys; sys.path[:0]=['src']
from data_loader import Dataset
from integration import evaluate_predictions
rows = evaluate_predictions('results/pilot/official/predictions', Dataset(), R=2048)
PY
```

The sidecar is mandatory and `coordinate_system` must be declared: a `.npy` without
metadata is rejected rather than assumed to be pixel or normalised. Then re-run the pilot
into the official folder:

```bash
python experiments/run_vehicle_evaluation.py \
    --methods B_Periodic_Cubic_Spline,E_Periodic_Linear \
    --out-dir results/pilot/official --figures-dir figures/official
```

```python
register_method("E_Periodic_Linear", e_baseline)   # same contract, member E's own code
```

Until B and E deliver, `TEMP_SciPy_Periodic_Spline` and `D_LIN_Periodic_Linear` exist only
to exercise the pipeline; they are excluded from any group-level claim. They stay available
afterwards as pipeline regression fixtures (they can also serve as E's reference for
sanity-checking `E_Periodic_Linear`, but they are not the baseline result themselves), and
running them always writes into `results/pilot/prototype_only/`, never into `official/`.

## 8. Known limitations

* The prototypes are not the group's algorithms; the pilot numbers are pipeline evidence.
* A's reference contour is a Moore-traced **pixel staircase** (mean edge ≈ 1.08 px, many
  90–135° turns). `experiments/run_convergence_diagnostic.py` shows the metric recovers the
  textbook O(h²) / O(h⁴) orders on a smooth analytic target but only O(h¹) on the staircase,
  so accuracy-vs-m curves on this dataset must not be read as evidence about spline order.
* `tud_29036-sml`'s reference contour touches itself at 3 pixel corners (0 true crossings);
  reported as a QA warning, harmless for distance and IoU.
* IoU is a whole-image region measure on ~9,000-pixel masks: one boundary pixel row is
  ≈0.6 % of IoU, and doubling q moves IoU by up to 7.5e-4 (see the stability report). Report
  IoU to three decimals at most.
* Distance and IoU describe geometric fidelity only — nothing here scores perceptual
  plausibility, symmetry or physical consistency of the vehicle.
