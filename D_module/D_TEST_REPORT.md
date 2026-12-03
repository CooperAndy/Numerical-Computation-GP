# D_TEST_REPORT — Member D module: implementation, validation and pilot results

Project: Numerical Computation Group Project — periodic cubic spline vehicle contour
reconstruction. Module: **D (evaluation / validation)**.
Date of the runs reported here: **2026-11-12** (two rounds: the initial build, then the
audit fixes described immediately below). All numbers in this report were read back from
files written by the commands in §4; nothing is estimated or illustrative.

---

## 0. Audit round — fixes applied after review

No module was rewritten and no experimental result was discarded. Four targeted changes:

**0.1 Coordinate resolution now happens before validation (real defect, fixed).**
`src/pipeline.evaluate_reconstruction()` used to call `validate_curve()` on the curve *as
received*, and only afterwards invert it into pixel coordinates. For a producer declaring
`coordinate_system='normalized'` that meant a normalised curve was checked against A's
**pixel-space** reference contour, mask and image size — so `val_area_px2`,
`val_bbox_expansion_px`, `val_max_deviation_px`, `val_min_segment_px`, the bbox columns and
the `out_of_image_bounds` warning were computed in mixed units (areas off by D² ≈ 5.4e4,
lengths off by D ≈ 230). Order is now: structure check → `resolve_to_pixel()` →
`validate_curve()` → distance → rasterise → IoU, all on the *same* pixel-space array, and
every row carries `evaluated_in = "pixel"` to make that explicit.
Regression tests: `test_pixel_and_normalized_inputs_agree_on_every_field` (3 samples,
every diagnostic + status + distance + IoU asserted equal),
`test_normalised_reconstruction_matches_its_pixel_twin`,
`test_unresolved_normalised_curve_would_have_been_mislabelled_valid`,
`test_bad_structure_and_unresolvable_space_are_na_not_silently_valid`.
**Impact on the pilot: none.** All 100 prototype settings were fed in pixel coordinates, so
re-running the pilot reproduces the previous numbers bit-for-bit (verified by diffing the
new `vehicle_raw.csv` against the pre-fix copy: only `eval_time_s` differs, plus the new
`evaluated_in` column; `vehicle_summary.csv` is byte-identical). The fix protects B's and
E's future normalised outputs.

**0.2 Member E's contract corrected.** Module D had described E as delivering an "adaptive
solver". Per the team assignment E owns the **periodic piecewise linear baseline**, the
**computational cost** analysis, and **integration & reproducibility** — no adaptive spline.
Updated in `README.md`, `src/integration.py`, `src/prototype_methods.py`,
`experiments/run_vehicle_evaluation.py`, `results/pilot/official/README.md` and this report.
The intended official identifiers are now `B_Periodic_Cubic_Spline` and **`E_Periodic_Linear`**
(the latter subject to confirmation with E). D's own `D_LIN_Periodic_Linear` is explicitly
documented as a *stand-in of the same algorithm class* used only as a pipeline fixture — it
is not E's baseline and must not be reported as such, and it writes only into
`prototype_only/`.

**0.3 `PredictionRecord` now checks its metadata instead of trusting it** (item 3):
declared `q` vs array row count, declared `shape` vs the file's shape, declared `dtype` vs
the file's dtype, `(q, 2)` structure on disk, filename vs sidecar `sample_id`/`method`/`m`
(a mislabelled file would silently score the wrong vehicle), required sidecar fields,
enumerated `status` and `coordinate_system`, non-finite geometry allowed only with
`status='failed'`, and **q unique evaluation points enforced** — a curve whose last point
duplicates its first is rejected unless `load(..., allow_endpoint_duplicate=True)`, which
strips it, reduces `q` by one and records a note. `status='failed'` records are scored as
NA with the producer's reason rather than being dropped. Writing this surfaced a second bug
in the strip path itself (q was not reduced), caught by
`test_endpoint_duplicated_output_is_rejected_then_opt_in_strips_it`.

**0.4 Environment claims reconciled** (item 4): the pinned versions in `requirements.txt`
are now described as a *record of the interpreter that produced the results*, not a verified
clean-room install recipe (the sandbox had most packages preinstalled; `pip install -r
requirements.txt` was never executed as a fresh install). `src/environment.py` +
`experiments/report_environment.py` capture the environment mechanically into
`environment.lock.json`, `results/environment.json` and each run's `run_metadata.json`, and
`--check` exits non-zero when the current machine differs. §2 states the single environment
in which every number was produced.

Test count went from 135 to **151** (+16), and the whole chain was re-run after the changes
(§3, §4, §5 all current).

---

## 1. What was implemented

`D_module/` — 12 source modules, 5 experiment scripts, 7 test files, 151 tests.

| file | what it provides |
|---|---|
| `src/paths.py` | dataset root discovery (`--reference-root` → `$D_REFERENCE_ROOT` → `<repo>/A_Delivery/reference_v2`); no machine-specific path anywhere in the shipped code (unit-tested) |
| `src/data_loader.py` | read-only `Dataset`/`Sample` over `reference_v2` (contours, `mask_ext`, nodes for m = 16…256, full-precision `transform.json`), `normalize`/`denormalize`, `strip_duplicate_endpoint`, external `.npy` curve loading with mandatory metadata |
| `src/qa.py` | 72 automated integrity checks per sample (14 families, listed in §3.1), raster-vs-mask audit, visual QA figure per sample |
| `src/metrics.py` | `calculate_iou`, `iou_details`, `point_to_segment_distance`, `point_to_polyline_distance`, `resample_closed_curve_arclength`, `cumulative_arclength`, `polyline_length`, `symmetric_contour_distance` |
| `src/rasterization.py` | `rasterize_curve` (bool) / `rasterize_curve_uint8`, one documented rounding convention, `raster_vs_mask_report` diagnostic |
| `src/curve_validation.py` | `validate_curve` → status/warnings/flags/area/bbox/failure reason; `self_intersection_info` separating true crossings from pixel tangencies (shapely + pure-numpy grid fallback); `signed_area` |
| `src/prototype_methods.py` | `D_LIN_Periodic_Linear` and `TEMP_SciPy_Periodic_Spline` prototypes, shared node/validation contract, `reconstruct` dispatch |
| `src/pipeline.py` | `evaluate_reconstruction` — the single code path (resolve coordinates → validate → distance → rasterise → IoU → validate) used by the pilot, the stability check and the B/E integration |
| `src/integration.py` | `register_method`, `PredictionRecord` (`.npy` + `.json` sidecar exchange format, with metadata cross-checks), `load_prediction_dir`, `evaluate_predictions`, `SCHEMA_DOC` |
| `src/environment.py` | machine-readable capture/diff of the execution environment |
| `src/sample_selection.py` | objective complexity ranking used to pick the 3 stability vehicles |
| `src/plotting.py` | all 12 pilot figures + stability + convergence diagnostics |
| `experiments/` | `run_dataset_qa.py`, `run_vehicle_evaluation.py`, `run_stability_check.py`, `run_convergence_diagnostic.py`, `report_environment.py` |
| `results/`, `figures/`, `reports/` | outputs (see §5) |

Module D imports nothing from members A, B or E; it only reads A's delivered files. No file
in `A_Delivery/` was modified (verified by an mtime/size test, `test_data.py::test_dataset_does_not_write_into_reference_v2`).

---

## 2. Environment actually used

Every number in `results/` came from ONE environment, captured mechanically
(`environment.lock.json`, reproduced per-run inside `run_metadata.json`):

```
python     3.10.12 (CPython)
platform   Linux-6.8.0-138-generic-x86_64-with-glibc2.35   (Linux sandbox, not the author's Windows host)
numpy 2.2.6 · scipy 1.15.3 · matplotlib 3.10.9 · pandas 2.3.3 · Pillow 12.3.0 · shapely 2.1.2 · pytest 9.2.0
```

The work was executed in the Linux VM; nothing was run on Windows. Caveat kept honest:
those packages were already present in that interpreter (partly image, partly PyPI), so
`requirements.txt` documents what ran rather than a tested from-scratch install. On another
machine, run `python experiments/report_environment.py --check` — it will differ, and then
`python -m pytest` plus `experiments/run_stability_check.py` should be re-run there before
quoting numbers produced elsewhere.

## 3. Test results

### 3.1 Unit / integrity / geometry / rasterisation tests

```
$ python -m pytest            (from D_module/)
151 passed in 39.96s
```

**151 passed, 0 failed, 0 skipped, 0 errors.** Per file:
`test_metrics.py` 28, `test_rasterization.py` 11, `test_data.py` 14,
`test_curve_validation.py` 16, `test_prototype_methods.py` 47,
`test_pipeline_integration.py` 28, `test_stability.py` 7.
(The +16 over the first round are the coordinate-order regression tests and the
`PredictionRecord` metadata tests.)

Coverage highlights, mapped to the spec's required cases:

*IoU* — mask vs itself = 1; disjoint masks = 0; two partially overlapping 6×4 rectangles =
12/36 = 0.3333 (analytic); shape mismatch raises with a message that forbids resizing;
both-empty = 1.0 (documented convention), one-empty = 0.0; 0/255 uint8 and bool accepted;
non-finite and non-2-D masks rejected.

*Symmetric contour distance* — identical curves = 0 to 1e-12; symmetry to 1e-12 (regular and
irregular pairs); orientation reversal invariant (< 1e-4 px residual, caused by the seam
moving, documented); concentric circles r = 100 vs r = 90 give E_sym = 10.0 px as
analytically expected (|error| < 5e-3) and E_sym/D = 0.05 for D = 200; scaling both curves
and D by 0.01× / 3.7× / 128× leaves the normalised value unchanged to 1e-9; closing-segment
inclusion proven by a point on the closing edge (0 px closed vs 5 px if the closing edge were
dropped); equal arc-length spacing verified exactly (0.625 px steps on a 40 px square); cyclic
re-indexing of the seam changes nothing; duplicate consecutive and zero-length segments give
finite output, no NaN/inf; D ≤ 0 or NaN rejected; chunking (chunk = 7 vs unlimited) gives
identical results.

*Rasterisation* — output shape equals the requested image shape (no resizing), strictly
binary, deterministic under orientation reversal and endpoint duplication, out-of-image curves
clipped without wrap-around, absurd coordinates / NaN / <3 points / bad shape rejected with
informative messages, and **A's reference contour rasterises to `mask_ext` pixel-for-pixel on
all 10 samples** (test asserts IoU == 1.0), while a deliberately 3-px-shifted contour is
detected by the diagnostic (proving the check can see a difference).

*Data integrity* — 10 manifest rows ↔ 10 sample_ids, all contours (N, 2) with N matching the
manifest, finite, closed by a duplicated first point, no consecutive duplicates, positive area
and perimeter; masks single-channel, values ⊆ {0, 255}, H×W equal to `transform.json`,
non-empty; D positive, equal to `hypot(bbox diagonal)` to 1e-9, centre equal to the bbox centre,
manifest's rounded D within 5e-4 of the full-precision JSON value (and the JSON value is used);
for all five densities: `nodes_xy` (m, 2), `nodes_t` (m,), strictly increasing, t₀ = 0,
t ∈ [0, 1), no duplicated endpoint, every node on its contour to < 1e-6 px, `t = k/m` to 1e-12.

*Curve validation* — clean curve → `valid`; NaN/inf, bad shape, <3 points, all-degenerate →
`invalid` with `failure_reason` and both metrics flagged non-computable; bow-tie → flagged
crossing (1) and `iou_computable=False` while `distance_computable=True`; self-tangency vs
crossing separated; out-of-bounds margin behaviour; bbox expansion and area-ratio warnings;
duplicate/short segment counts; zero-area polygon keeps the distance but voids IoU; a loop of
25 random pathological curves never raises.

*Prototypes* — (q, 2) output, endpoint never duplicated, exact node interpolation
(max miss 0.0 px), piecewise-linearity verified analytically on a synthetic square, spline
C¹ across the seam (seam second-difference ≤ 1.5× the worst interior one), spline tracks a
circle far better than chords (`R(1-cos(π/m))` sagitta confirmed for m = 16…256), cyclic
re-basing of the node origin leaves the geometry unchanged (< 1e-9 px), malformed nodes
rejected, unknown method raises with integration guidance, and both prototypes are
space-agnostic (normalised run ≡ pixel run after inversion).

*Coordinate space (new in the audit round)* — the same geometry sent as pixels and as
normalised coordinates produces identical validity status, warnings, failure reason, area,
bbox, expansion, deviation, distance and IoU; a structurally bad or unresolvable curve
becomes `NA` with a reason; a producer-reported failure becomes an NA row carrying E's or B's
own message.

*Prediction metadata (new in the audit round)* — sidecar `q`/`shape`/`dtype` disagreeing with
the `.npy`, filename contradicting the sidecar, missing required fields, non-object JSON,
`status='ok'` with non-finite geometry, and a duplicated closing point are each rejected with
an actionable message; `allow_endpoint_duplicate=True` strips the duplicate, reduces `q` and
records it in `notes`.

*Pipeline / integration* — feeding A's own contour back through the pipeline yields IoU = 1.0
and E_sym = 0.0 (metric self-consistency); `coordinate_system='pixel'` vs `'normalized'` give
identical metrics and an undeclared system raises; a NaN curve produces `metrics_status='NA'`
plus a reason instead of being dropped; two runs are bit-identical (determinism); registering
an official method, re-registering guard, wrong output shape, `.npy`+sidecar round-trip,
missing sidecar, bad status/coordinate system, directory evaluation, and the no-hardcoded-path
scan all pass.

*Metric stability* — doubling q and doubling R on a real sample stay inside
max(1e-4, 2 %) for E_sym/D and 1e-3 for IoU; IoU provably independent of R; and the metric
recovers the **textbook convergence orders** on a smooth target (2.00 ± 0.25 linear,
4.0 ± 0.6 spline).

### 3.2 Dataset QA stage

```
$ python experiments/run_dataset_qa.py
[qa] 720 checks over 10 samples — 719 pass / 0 fail / 1 warn
[qa] PASS: 719/720 checks (1 warnings)      exit code 0
```

The one WARN is a property of A's data, not of module D: `tud_29036-sml`'s Moore-traced
contour touches itself at 3 pixel corners (`crossings=0, tangencies=3`). It does not affect
distance or IoU (that contour still rasterises to its `mask_ext` exactly). Analysed in
`reports/failure_case_analysis.md` §4. No sample was skipped; all 10 are usable.

### 3.3 Failures encountered and how they were resolved

No test is currently failing. During development four real defects were found and fixed by
the suite — recorded because they are exactly what the tests are for:

1. `resample_closed_curve_arclength` appended the total length to a cumulative array that
   already contained it → `np.interp` length mismatch. Caught by
   `test_resample_is_arc_length_equidistant`.
2. The arc-length/segment statistics were computed *after* the closure check, so
   `closure_is_suspicious` silently never fired. Caught by
   `test_a_genuinely_broken_closure_is_flagged`.
3. "Closure" was originally flagged whenever the last point did not equal the first, which
   would have flagged every legitimate reconstruction (they are open point lists by
   contract). Redefined: the closing edge is normal; only a closing edge > 5× the median
   step is suspicious. Caught by `test_open_curve_closing_edge_is_not_flagged`.
4. Zero-signed-area curves used to be returned early, losing the self-intersection verdict;
   IoU and distance computability are now tracked independently. Caught by
   `test_zero_area_polygon_keeps_distance_but_loses_iou`.

Two "failures" were instead findings about the data and are documented, not patched away: the
pixel-staircase reference contours (self-tangency on `tud_29036-sml`) and PIL's
boundary-inclusive fill convention (a 30×30 integer square fills 31×31).

---

## 4. Exact commands executed

```bash
cd "D_module"                                  # the project's D_module folder
python experiments/report_environment.py --check    # environment of this machine vs recorded

python -m pytest                               # 151 passed in 39.96s
python experiments/run_dataset_qa.py                # 720 checks: 719 pass / 1 warn / 0 fail
python experiments/run_vehicle_evaluation.py --save-predictions   # 100 settings, 35.5 s
python experiments/run_stability_check.py           # 36 paired checks, STABLE, exit 0
python experiments/run_convergence_diagnostic.py    # smooth 2.00/4.06 vs staircase ~1.0
```

All five were executed after the audit fixes; the last three rewrote the result files quoted
in §5. `pip install -r requirements.txt` was **not** run as a clean install (§2).

Determinism: no RNG is used in the pipeline. Re-running the pilot after the coordinate-order
fix reproduced the previous metrics bit-for-bit (diff of `vehicle_raw.csv`: only
`eval_time_s` differs; `vehicle_summary.csv` byte-identical), and
`test_evaluation_is_deterministic` covers the property in general. `run_metadata.json`
records the environment, parameters and wall time of the run that wrote it.

---

## 5. Actual experimental results

### 5.1 Pilot grid

10 vehicles × m ∈ {16, 32, 64, 128, 256} × 2 prototype methods = **100 settings**, q = 4096,
R = 2048, both methods on identical nodes, identical coordinate system, identical reference
mask, identical rasteriser. **0 failures (0.000 failure rate), 3 rows flagged
`valid_with_warnings`.**

Mean symmetric contour distance E_sym/D (SD across the 10 vehicles) and mean IoU:

| m | TEMP_SciPy_Periodic_Spline E/D | SD | IoU | D_LIN_Periodic_Linear E/D | SD | IoU |
|---|---|---|---|---|---|---|
| 16 | 0.005116 | 0.001269 | 0.9439 | 0.005912 | 0.001296 | 0.9348 |
| 32 | 0.002416 | 0.000399 | 0.9730 | 0.002744 | 0.000640 | 0.9693 |
| 64 | 0.001206 | 0.000175 | 0.9865 | 0.001254 | 0.000179 | 0.9860 |
| 128 | 0.000640 | 0.000080 | 0.9926 | 0.000635 | 0.000076 | 0.9924 |
| 256 | 0.000310 | 0.000050 | 0.9953 | 0.000294 | 0.000045 | 0.9956 |

Pooled per method (50 settings, 10 vehicles): spline E_sym/D 0.001938 ± 0.001853, IoU
0.978264 ± 0.019984; linear E_sym/D 0.002168 ± 0.002165, IoU 0.975614 ± 0.023565.
In pixels the same run spans E_sym = 1.15 px (m=16) down to 0.070 px (m=256) for the spline.

Paired per-vehicle comparison (unit = vehicle, n = 10; the five densities are repeated
measures and are averaged per vehicle): spline better on **9/10** vehicles, mean advantage
2.30e-4 of E_sym/D (95 % CI [1.16e-4, 3.45e-4]), paired t p = 0.0014, Wilcoxon p = 0.0039,
sign test p = 0.021; mean IoU advantage +0.0027 (9/10). Per density the advantage shrinks
monotonically: −13.5 % (m=16, p=0.003), −10.2 % (m=32, p=0.014), −3.7 % (m=64, p=0.13 n.s.),
+0.8 % (m=128, p=0.59 n.s.), +5.7 % in favour of linear (m=256, p=0.002). Reported as
measured — no assumption that a spline must win.

Apparent convergence order over m = 16…256: 1.00 (spline), 1.08 (linear) in 1/m.

### 5.2 Numerical evaluation stability (3 vehicles × m ∈ {16, 64, 256} × 2 methods)

Vehicles were chosen by a published objective rule (`src/sample_selection.py`: corner density
+ lower-region corners + concave turn sum), giving `tud_29060-sml`, `tud_29045-sml`,
`tud_29036-sml` — the three most corner-dense silhouettes of the ten.

36 paired checks, **0 violations → STABLE**:
max |Δ(E_sym/D)| = 5.03e-06 (tolerance ≥ 1e-4; worst relative change 0.10 %),
max |Δ IoU| = 7.50e-04 (tolerance 1e-3; caused entirely by q-doubling, max 8 pixels of
raster area on a ~9,000 px mask), and Δ IoU = 0.0 **exactly** under R-doubling, confirming R
cannot leak into the region metric. Baseline settings are therefore **kept: q = 4096,
R = 2048**; no experiment needed re-running. Margin note: the worst Δ IoU uses 75 % of the
budget, so IoU should be quoted to three decimals only. These are stability targets for the
*evaluation*, not claims about reconstruction quality.

### 5.3 Convergence-order diagnostic (extra experiment, explains §5.1)

Same code, same metric, two kinds of target: smooth analytic circle/ellipse → orders 2.00
(linear) and 4.06–4.44 (spline), matching theory; pixel-staircase targets (A's contours and a
digitised disc) → order ≈ 1.0 for **both**. The ~O(h) behaviour of the pilot is a property of
the rasterised reference contour, not of the interpolants or the evaluator. Files:
`reports/convergence_diagnostic.md`, `figures/pilot/fig11_convergence_diagnostic.png`,
`results/pilot/prototype_only/convergence_diagnostic.csv`.

### 5.4 Reliability / failure analysis

0 invalid settings; 3 `valid_with_warnings` settings, all the spline prototype at a sharp
vehicle tip (bbox expansion 0.56–1.74 px past the reference, which trips the image-bounds
check because A's silhouette sits 1 px inside the image edge). Metrics retained, nothing
discarded, failure rate reported separately. Largest *local* error: 13.8 px at m = 16
(tud_29045-sml), an honest measurement of under-sampling rather than a defect. Full write-up:
`reports/failure_case_analysis.md`, `figures/pilot/fig12_flagged_cases.png`.

---

## 6. Output inventory

```
results/dataset_qa.csv (720 rows) results/dataset_qa_failed.csv (1 row: the WARN) results/dataset_summary.json
results/environment.json + environment.lock.json   <- machine-readable execution environment
results/pilot/prototype_only/vehicle_raw.csv (100 x 38, incl. evaluated_in) vehicle_summary.csv vehicle_summary_overall.csv
  vehicle_per_sample.csv vehicle_flagged.csv statistics.json pilot_report.md run_metadata.json
  stability_raw.csv stability_check.csv stability_summary.json
  convergence_diagnostic.csv predictions/ (100 .npy + 100 .json, the B/E exchange format)
results/pilot/official/README.md          <- reserved, empty: official B/E results go here
figures/qa/*.png (10 visual QA sheets)
figures/pilot/fig01..fig09 (+fig10 stability, fig11 convergence, fig12 flagged cases) = 18 PNGs
reports/dataset_qa_report.md numerical_stability_report.md convergence_diagnostic.md failure_case_analysis.md
src/environment.py + experiments/report_environment.py   --check / --json / --write-lock
```

---

## 7. Known limitations

1. **The reconstruction methods are not the group's.** `TEMP_SciPy_Periodic_Spline` and
   `D_LIN_Periodic_Linear` are module D prototypes used only to exercise the pipeline. All
   pilot numbers are labelled `prototype_only` and must not be quoted as the group result.
2. **The reference contour is a 1-px staircase**, which caps the attainable geometric
   accuracy and destroys the theoretical convergence order on this dataset (§5.3). Metrics
   remain valid as *relative* comparisons; absolute error below ~0.05 px is not meaningful.
3. **IoU granularity.** Masks are ~9,000 px, so 1 pixel row ≈ 0.0006 of IoU; quote three
   decimals max (§5.2). Rasterisation uses PIL's boundary-inclusive fill (documented, and
   identical to A's own masks).
4. **Single-metric vision.** E_sym/D + IoU measure geometric fidelity; they say nothing about
   perceptual plausibility or vehicle symmetry. The seam, tangency and overshoot flags exist
   precisely because a mean error can hide a local failure.
5. `out_of_image_bounds` is a tight threshold on this dataset (contour bbox 1 px inside the
   image); interpret magnitudes, not the boolean alone (§5.4).
6. The stability check covers 3 of 10 vehicles and m ∈ {16, 64, 256} — sufficient for the
   density targets, not a global claim about every setting.
7. No baseline comparison against another evaluation implementation (e.g. an independent
   cv2-based IoU) was run; cross-validation came from analytic geometry tests, the
   perfect-reconstruction self-check, and the recovered O(h²)/O(h⁴) orders.

## 8. What is still waiting for members B and E

| needed from | what | what module D does then |
|---|---|---|
| **B** | official self-implemented (LU-based) periodic cubic spline solver exposing `f(nodes_xy, nodes_t, q) -> (q,2)`, or `.npy`+sidecar files | `register_method("B_Periodic_Cubic_Spline", …)`; re-run `run_vehicle_evaluation.py --out-dir results/pilot/official`; retire `TEMP_SciPy_Periodic_Spline` |
| **E** | official **periodic piecewise linear baseline** through the same contract (`coordinate_system` must be declared if not pixel) | register as `E_Periodic_Linear` (name to be confirmed with E) and evaluate on the identical grid; D's `D_LIN_Periodic_Linear` prototype is a stand-in of the same algorithm class and is then retired, so the group's baseline-vs-spline comparison uses E's code |
| **E** | computational-cost analysis and the integration/reproducibility pass | module D's outputs are the natural substrate: per-setting CSVs, `run_metadata.json` + `environment.lock.json` for reproducibility, and `predictions/` (100 `.npy` + 100 `.json`) as a worked example of the exchange format |
| **A** | the planned extension from 10 to ~20 vehicles | automatic: the QA stage and the pilot iterate over `manifest.csv`, so a new delivery needs no code change beyond a QA re-run |
| group | decision on whether `reference_v2/manifest.csv` stays the sample authority | already assumed; `--reference-root` allows a v3 drop-in |
| E (or group) | final official method identifiers | `E_Periodic_Linear` is used throughout the docs as a placeholder; renaming is a one-string change in the CLI `--methods` call |

Module D's side is complete and independently runnable: with B/E code absent, the pipeline
still produces a full, self-consistent 100-setting evaluation, which is what it did here.
