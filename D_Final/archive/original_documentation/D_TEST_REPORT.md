# D_TEST_REPORT — Member D module: implementation, validation and pilot results

Project: Numerical Computation Group Project — periodic cubic spline vehicle contour
reconstruction. Module: **D (evaluation / validation)**.
Date of the runs reported here: **2026-11-12 → 2026-11-15** (build, audit fixes,
member-B integration, then the 20-vehicle upgrade). All numbers in this report were read back from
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

---

## 0b. Member B's delivery integrated read-only (follow-up round, 2026-11-14)

`B_Delivery_to_D.zip` (project root, next to `D_module/`) holds 50 reconstructions
(10 vehicles x m in {16,32,64,128,256}) as `outputs/curves/<sample_id>_m<m>.npy` + one sidecar
per curve, in **B's own field naming**, plus B's own copy of `A_Delivery/` (never used: D still
reads the authoritative `reference_v2` from A's delivery).

Added: `src/adapters/b_adapter.py`, `experiments/run_official_evaluation.py`,
`tests/test_b_adapter.py` (30 tests). B was asked to change **nothing**: the archive is opened
read-only (a `.zip` is never extracted), B's `.py` files are never imported or executed, its
solver is not re-run, and only `.npy` (`allow_pickle=False`) + `.json` are read.

Mapping (closed lookup tables; an unmapped value raises instead of being guessed):

| B's field | B's value | D's field | D's value |
|---|---|---|---|
| `coordinate_space` | `original_image_pixels` | `coordinate_system` | `pixel` |
| `validation.status` | `passed` / `failed` | `status` | `ok` / `failed` (a failed record becomes an NA row carrying B's own reason, never a dropped row) |
| `method` | `periodic_cubic_spline` | `method` | `B_Periodic_Cubic_Spline` (B's original `method`/`solver`/`query_grid`/`close_last_to_first` strings are kept in `notes`) |
| filename `tud_car-pic109-sml_m128.npy` | - | `sample_id`, `m` | parsed (ids contain `_` and `-`) and cross-checked against the sidecar |
| `shape`, `dtype`, `q` | - | completed from the array | any disagreement with the sidecar is a hard error (`strict_metadata=False` downgrades it to a logged warning; `q` always comes from the array) |

**`PredictionRecord`'s strictness was not relaxed** - a curve that duplicates its endpoint is
still rejected, and `verify_bitwise_identity()` proves the coordinates are untouched.

Verified against the real delivery:

| check | result |
|---|---|
| curves read | **50 / 50** (grid complete, no unpaired members, no adapter errors/warnings) |
| sample_id / m / method | filename = sidecar = A's manifest; `B_Periodic_Cubic_Spline` on all 50 |
| pixel coordinates | `pixel` on all 50; `resolve_to_pixel` is the identity on them; sidecar `transform` agrees with A's `transform.json` |
| bitwise identity | **50/50** arrays byte-identical to B's `.npy` (float64, (4096, 2), q=4096) |
| Distance / IoU / Reliability | all 50 scored, `metrics_status='ok'`, no NA, no NaN |
| reliability outcome | 47 `valid`, 3 `valid_with_warnings`, 0 invalid; 0 self-intersections; 3 curves leave the image |
| B's archive | sha256 `1c6797a0fe3c316b...` unchanged before/after (asserted by a test) |

Official numbers for B's curves (q=4096, R=2048, same code path as the prototype pilot):
mean E_sym/D = **0.001938**, mean IoU = **0.978264**; per density E_sym/D = 0.005116 (m=16),
0.002416 (32), 0.001206 (64), 0.000640 (128), 0.000310 (256); IoU 0.9439 -> 0.9953; in pixels
1.151 px down to 0.070 px.

**Independent cross-validation of B's solver (and the explanation of a coincidence):** B's
delivered curves match D's `scipy.interpolate.CubicSpline(bc_type='periodic')` through the same
nodes to **6.36e-14 px max** over all 4096 points (= 3.2e-16 of D), i.e. machine precision.
Two implementations of the *same unique* periodic cubic interpolant must agree like that, so it
validates B's LU-based solver against an independent reference - and it means the
prototype-vs-B metric deltas (0.001938 vs 0.001938) are round-off, **not** evidence about
methods; the paired test on them ("B better on 0/10 vehicles, p=0.002") is meaningless as a
method comparison. Both facts are stated in `reports/official_b_evaluation.md`, per-curve
detail in `official_cross_validation_geometry.csv` (now under `results/official/B_Periodic_Cubic_Spline/`).

The 3 warnings on B's curves are exactly the 3 settings D's prototype produced (tud_29060-sml
m=32; tud_29092-sml m=32 and m=64; bbox overshoot 0.56-1.74 px at the vehicle tip). Since the
curves are numerically identical, the overshoot is now attributable to the periodic cubic
interpolant itself at those nodes - a property of the group's chosen method, not of D's
stand-in. D reports them exactly as delivered; nothing was smoothed away.
(§3, §4, §5 all current).


---

## 0c. Upgrade to the 20-vehicle official dataset (2026-11-14, third round)

A delivered `A_Delivery_updated.zip`: **20 vehicles**, the original 10 preserved byte-for-byte
(verified by a test that hashes the overlapping files in both trees), plus A's own
`contour.py` / `sampling.py` / `qa_validate.py` / `provenance.csv`. Module D now treats
`A_Delivery_updated/reference_v2` as authoritative; the old `A_Delivery/` drop is only a
fallback for an outdated checkout, and **a root embedded inside a teammate's package is
refused outright** (`paths._is_teammate_embedded`, with a test that plants a fake
`B_Delivery_to_D/A_Delivery/reference_v2` and asserts `find_reference_root()` raises).

**Official B outputs for all 20 vehicles.** B's *own* script was run (D never re-implements the
solver) with A's updated directory passed explicitly:

```bash
cd ../B_Delivery_to_D
python -B -m experiments.reconstruct_for_d \
    --a-delivery ../A_Delivery_updated \
    --output ../D_module/results/official/B_Periodic_Cubic_Spline/delivery_20veh
# -> 100 reconstructions and validation records written
```

Verified: **100 `.npy` + 100 `.json`**, every array `float64 (4096, 2)`,
`coordinate_space = original_image_pixels`, `coordinate_order = [x, y]`,
`duplicate_endpoint = false`, B's `validation.status = passed` on all 100 cases
(worst PA=LU relative error 3.8e-17, max node error 0.0). B's original files and zip were not
modified, and **the 50 curves common to both deliveries are bit-for-bit identical**
(compared array bytes and the geometry-bearing sidecar fields; `test_regenerated_curves_do_not_touch_the_original_fifty`).

**Adapter extension** (`src/adapters/b_adapter.py`): discovery now probes
`outputs/curves/`, then `curves/`, then any folder pairing `.npy` with `.json`, accepts a zip
or a directory, exposes `--curves-subdir`, and surfaces B's own `validation_summary.json`
verdicts in `inspect_delivery()`. Strictness was neither added nor removed: metadata is still
cross-checked against the arrays and geometry still passes through untouched. Two of my own
bugs were found while extending it: the flat-layout fallback could return an *empty* member
list silently, and an explicitly requested subfolder was ignored instead of erroring — both
now covered by tests.

**tud_354072-sml investigated (item 4): tracing artefact, not a geometry problem.**
The contour walks `(129,68) -> (130,69) -> (131,69) -> (130,69) -> (129,68)`: Moore tracing
stepped onto a one-pixel protrusion and doubled back over the same pixel edges. Evidence and
consequences, all reproducible via `experiments/investigate_tracing_artefacts.py`
(`reports/tracing_artefacts.md`, `results/tracing_artefacts.csv`):

* **0 transverse crossings.** What D had labelled "1 crossing" is a *coincident* pair of edges
  (one edge traversed in both directions). `self_intersection_info()` now reports
  `n_crossings` / `n_coincident_overlaps` / `n_tangencies` separately, and
  `degenerate_backtrack_spikes()` detects retraced edges directly. Only 2 of 20 contours have
  them: `tud_29036-sml` (2.83 px, 0.48 % of perimeter) and `tud_354072-sml` (4.83 px, 0.80 %).
* the enclosed region is unaffected: rasterising the contour reproduces `mask_ext` with
  **IoU = 1.000000**, which is why the artefact cannot be a geometry error.
* the m = 64/128/256 arc-length warnings are explained exactly: max |t − s/L| = **3.82e-3**
  = the 2.310 px whisker / 604.49 px perimeter, i.e. the checker resolves the *other* branch
  of a two-valued projection; every other sample sits at 1.7e-12, and node *positions* are
  exact (`nodes_on_contour` < 1e-6 px). A's nodes are correct; the ambiguity is the tracer's.
* one real downstream effect: at m = 256 two sampling nodes are **0.0515 px** apart, and B's
  delivered spline self-intersects at (129.89, 68.89), 0.16 px from the whisker. At m = 32 the
  spline loop is 4.6 px away with normal 3.29 px node spacing, i.e. local ringing at a sharp
  pixel step rather than knot coincidence — the diagnostic separates the two by construction.

**Nothing was excluded and no tolerance was changed.** `NODE_ON_CONTOUR_TOL_PX`, `ARCL_TOL`,
the distance/IoU definitions and the R/q settings are untouched; a genuine transverse crossing
still fails the check, and a test pins the expected-artefact set to exactly
{`tud_29036-sml`, `tud_354072-sml`} so a new one cannot slip in silently. The two whisker
samples are reported `WARN` (data characteristic for A), stay in every evaluation, and keep
their metrics.

**Official B-only evaluation (item 5).** 100 settings, q = 4096, R = 2048, everything under
`results/official/B_Periodic_Cubic_Spline/` (prototype evidence stays in
`results/pilot/prototype_only/`):

| m | mean E_sym/D | SD | mean E_sym (px) | mean IoU | SD IoU | valid | warned | out-of-image | self-int. | failure rate |
|---|---|---|---|---|---|---|---|---|---|---|
| 16 | 0.005237 | 0.001498 | 1.1598 | 0.948839 | 0.016506 | 20 | 0 | 0 | 0 | 0.000 |
| 32 | 0.002398 | 0.000512 | 0.5334 | 0.976233 | 0.009091 | 17 | 3 | 2 | 1 | 0.000 |
| 64 | 0.001188 | 0.000186 | 0.2632 | 0.988153 | 0.003750 | 19 | 1 | 1 | 0 | 0.000 |
| 128 | 0.000643 | 0.000081 | 0.1419 | 0.993562 | 0.001628 | 20 | 0 | 0 | 0 | 0.000 |
| 256 | 0.000311 | 0.000052 | 0.0688 | 0.995894 | 0.001079 | 19 | 1 | 0 | 1 | 0.000 |

Pooled: mean E_sym/D = **0.001955** (SD 0.001928), mean IoU = **0.980536** (SD 0.019286,
range 0.9138–0.9972), 95 valid / 5 `valid_with_warnings` / **0 invalid, 0 NA**, failure rate
**0.000** over 100 settings. Per-vehicle means range 0.001527 (best, `tud_car-pic111-sml`) to
0.003104 (worst, `tud_354002-sml`).

Reproduced in this round: **202 passed** (was 181), 1460 dataset-QA checks over 20 samples
(1453 pass / 7 warn / **0 fail**), official evaluation 34.9 s. New tests: 20-vehicle dataset
regressions (`test_data.py` +3), regenerated-delivery adapter coverage
(`test_b_adapter.py` +9, including the refusal-to-invent-E test), and the tracing-artefact
suite (`test_tracing_artefacts.py`, 9).

**Prepared for E, with nothing invented** (item 6): `results/official/E_Periodic_Linear/README.md`
specifies the expected 100-curve delivery, and `experiments/run_method_comparison.py` performs
the 20 x 5 x 2 = 200-setting paired comparison — but it **exits 2 without writing a report**
while E's CSV is absent, which is asserted by `test_method_comparison_refuses_to_invent_a_missing_method`.
Command for when E lands:

```bash
python experiments/run_official_evaluation.py --source <E delivery> --method-id E_Periodic_Linear
python experiments/run_method_comparison.py    # 200 settings, paired per vehicle (n = 20)
```

Re-running `run_official_evaluation.py` also cross-checked B's 100 curves against the
independent scipy periodic spline: max deviation **1.14e-13 px** (5.2e-16 of D), so B's LU
solver is validated against a second implementation of the same unique interpolant — and the
prototype-vs-B metric deltas (mean 5.4e-17) are therefore numerical identity, not a method
comparison.
---

## 1. What was implemented

`D_module/` — 13 source modules (incl. `src/adapters/b_adapter.py`), 7 runnable experiment
scripts, 9 test files, 202 tests.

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
| `src/adapters/b_adapter.py` | reads member B's delivery (zip or folder) as-is and maps it onto `PredictionRecord` without touching the geometry |
| `src/sample_selection.py` | objective complexity ranking used to pick the 3 stability vehicles |
| `src/plotting.py` | all 12 pilot figures + stability + convergence diagnostics |
| `experiments/` | `run_dataset_qa.py`, `run_vehicle_evaluation.py`, `run_stability_check.py`, `run_convergence_diagnostic.py`, `run_official_evaluation.py`, `run_method_comparison.py`, `investigate_tracing_artefacts.py`, `report_environment.py` |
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
202 passed in 68.38s (0:01:08)
```

**202 passed, 0 failed, 0 skipped, 0 errors.** Per file:
`test_metrics.py` 28, `test_rasterization.py` 11, `test_data.py` 17,
`test_curve_validation.py` 16, `test_prototype_methods.py` 47,
`test_pipeline_integration.py` 28, `test_stability.py` 7, `test_b_adapter.py` 39,
`test_tracing_artefacts.py` 9.

One existing test was *retargeted rather than relaxed*: `test_curve_validation.py` used to
assert that only `tud_29036-sml` shows tracing artefacts (a 10-vehicle fact). It now asserts
the exact set {`tud_29036-sml`, `tud_354072-sml`} plus `n_crossings == 0` for every sample, so
an unexpected artefact on a new vehicle fails the suite instead of passing silently.
(The +16 over the first round are the coordinate-order regression tests and the
`PredictionRecord` metadata tests; the +30 are the member-B adapter tests, which run against
the real `B_Delivery_to_D.zip` and skip cleanly if it is absent.)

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
python experiments/run_official_evaluation.py --source results/official/B_Periodic_Cubic_Spline/delivery_20veh   # 100 settings, 34.9 s
python experiments/investigate_tracing_artefacts.py  # contour-tracing diagnostics, 20 samples
python experiments/run_method_comparison.py          # B vs E: exits 2 until E delivers
```

All six were executed after the audit fixes (`run_official_evaluation.py` again on
2026-11-14 once the adapter landed); the last three rewrote the result files quoted
in §5. `pip install -r requirements.txt` was **not** run as a clean install (§2).

### 4b. Verification log as executed on 2026-11-15 (each command run separately)

| command | outcome |
|---|---|
| `python -m pytest` | `202 passed in 68.38s` |
| `python experiments/run_dataset_qa.py` | `1460 checks over 20 samples — 1453 pass / 0 fail / 7 warn`, exit 0 |
| `python -B -m experiments.reconstruct_for_d --a-delivery ../A_Delivery_updated --output …/delivery_20veh` (run inside B's extracted copy) | `100 reconstructions and validation records written`; B's own files untouched |
| `python experiments/run_official_evaluation.py --source …/delivery_20veh` | `adapter built 100 records, 0 metadata warnings, grid complete=True`; `coordinates unmodified: 100/100`; `evaluated 100 settings (20 vehicles x m=[16,32,64,128,256])`; `valid 95 / warned 5 / invalid 0, NA metrics 0`; `mean E_sym/D = 0.001955, mean IoU = 0.980536`; 34.9 s |
| `python experiments/investigate_tracing_artefacts.py --b-source …/delivery_20veh` | `2/20 contours carry a retraced whisker; 2 reconstruction settings self-intersect` |
| `python experiments/run_stability_check.py` | `36 paired checks … STABLE (0 violations)` |
| `python experiments/run_method_comparison.py` | exit **2** — refuses to run until member E delivers |
| `python experiments/report_environment.py --check` | `matches environment.lock.json` |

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

Run twice, because the fleet changed. First round (10 vehicles) selected `tud_29060-sml`,
`tud_29045-sml`, `tud_29036-sml`; after A's 20-vehicle update the same published rule
(`src/sample_selection.py`: corner density + lower-region corners + concave turn sum) selects
`tud_29060-sml`, `tud_354002-sml`, `tud_29045-sml` — and `tud_354002-sml` happens to be the
worst vehicle for B's error (mean E_sym/D 0.003104), so the re-run is the harder test.

36 paired checks, **0 violations → STABLE**:
max |Δ(E_sym/D)| = 5.03e-06 (tolerance ≥ 1e-4; worst relative change 0.10 %),
max |Δ IoU| = 7.50e-04 (tolerance 1e-3; caused entirely by q-doubling, max 8 pixels of
raster area on a ~9,000 px mask), and Δ IoU = 0.0 **exactly** under R-doubling, confirming R
cannot leak into the region metric. Baseline settings are therefore **kept: q = 4096,
R = 2048**; no experiment needed re-running. Margin note: the worst Δ IoU uses 75 % of the
budget, so IoU should be quoted to three decimals only. These are stability targets for the
*evaluation*, not claims about reconstruction quality.

**Re-verified on the 20-vehicle fleet (2026-11-15):** 36 paired checks, still **0 violations →
STABLE**, max |Δ(E_sym/D)| = 7.14e-06 and max |Δ IoU| = 7.50e-04 (Δ IoU exactly 0 under
R-doubling). Baseline stays **q = 4096, R = 2048** for the official B evaluation as well.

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

## 5b. Official results from member B (`results/official/B_Periodic_Cubic_Spline/`)

Produced by `experiments/run_official_evaluation.py` from B's delivered curves — module D's
first **official** group result, kept strictly separate from `prototype_only/`. The layout
moved from `results/pilot/official/` to `results/official/<method_id>/` so each official method
gets its own folder; the earlier 10-vehicle run is preserved under
`previous_10vehicle_run_2026-11-14/` (its figures under
`figures/official/B_Periodic_Cubic_Spline/previous_10vehicle_run_2026-11-14/`). The current
100-setting / 20-vehicle numbers are in §0c.

| file | content |
|---|---|
| `official_raw.csv` | 50 rows x 41 columns: the prototype-pilot schema plus `notes`, `source_file`, `adapter_check_warnings` |
| `official_summary.csv` / `official_per_sample.csv` | per (method, m) and per vehicle |
| `official_flagged.csv` / `official_reliability.csv` | the 3 flagged settings, and the full reliability detail |
| `official_cross_validation_geometry.csv` | B vs the independent scipy reference, per curve (max 6.36e-14 px) |
| `official_vs_prototype.csv` | paired metric deltas (round-off level — see the §0b caveat) |
| `b_delivery_inspection.json` | the adapter's discovery + metadata cross-check report |
| `run_metadata.json` | source path/kind/sha256, q, R, environment, wall time, cross-validation block |

Figures in `figures/official/`: `off01_distance_vs_m.png`, `off02_iou_vs_m.png`,
`off03_flagged_cases.png`, `off04_overlays_<vehicle>.png` (best and worst vehicle).
Report: `reports/official_b_evaluation.md`.

## 6. Output inventory

```
results/dataset_qa.csv (1460 rows, 20 samples) results/dataset_qa_failed.csv (7 rows: the WARNs)
results/dataset_summary.json results/environment.json + environment.lock.json
results/tracing_artefacts.csv           <- contour-tracing diagnostics for the whole fleet

results/pilot/prototype_only/           <- D's prototype evidence, 10 vehicles, NOT a group result
  vehicle_raw.csv (100 x 38) vehicle_summary.csv vehicle_summary_overall.csv
  vehicle_per_sample.csv vehicle_flagged.csv statistics.json pilot_report.md run_metadata.json
  stability_raw.csv stability_check.csv stability_summary.json
  convergence_diagnostic.csv predictions/ (100 .npy + 100 .json, the exchange format)

results/official/B_Periodic_Cubic_Spline/          <- OFFICIAL member B results (100 settings)
  delivery_20veh/ (100 .npy + 100 .json + validation_summary.json, produced by B's own script)
  official_raw.csv official_summary.csv official_summary_overall.csv official_per_sample.csv
  official_flagged.csv official_reliability.csv official_cross_validation_geometry.csv
  official_vs_prototype.csv b_delivery_inspection.json run_metadata.json
  previous_10vehicle_run_2026-11-14/                 <- the earlier 50-curve run, preserved

results/official/E_Periodic_Linear/README.md       <- format spec only; EMPTY of predictions

figures/qa/*.png (20 visual QA sheets)
figures/pilot/fig01..fig09 (+fig10 stability, fig11 convergence, fig12 flagged cases) = 18 PNGs
figures/official/B_Periodic_Cubic_Spline/*.png (5) + previous_10vehicle_run_2026-11-14/ (5)
reports/dataset_qa_report.md numerical_stability_report.md convergence_diagnostic.md
reports/failure_case_analysis.md tracing_artefacts.md official_B_Periodic_Cubic_Spline.md
src/environment.py + experiments/report_environment.py   --check / --json / --write-lock
```

## 7. Known limitations

1. **Only member B's method is official so far.** `results/pilot/prototype_only/` is entirely
   module D prototypes (`TEMP_SciPy_Periodic_Spline`, `D_LIN_Periodic_Linear`) and must not be
   quoted as a group result; `results/official/<method_id>/` holds the official curves and
   their scores. Member E's baseline is still absent, so the group's headline comparison
   (spline vs piecewise linear) cannot be made from official numbers yet — the prototype
   comparison in §5.1 is only pipeline evidence.
2. **The reference contour is a 1-px staircase**, which caps the attainable geometric
   accuracy and destroys the theoretical convergence order on this dataset (§5.3). Metrics
   remain valid as *relative* comparisons; absolute error below ~0.05 px is not meaningful.
3. **B's delivery is consumed as data, not code.** D verified the arrays are byte-identical
   to what B shipped and cross-checked B's curves against an independent implementation, but
   D did not re-run B's solver and cannot vouch for the reproducibility of B's `src/` from
   the archive (that is E's integration pass, and B's own `tests/verify_b_core.py`).
4. **IoU granularity.** Masks are ~9,000 px, so 1 pixel row ≈ 0.0006 of IoU; quote three
   decimals max (§5.2). Rasterisation uses PIL's boundary-inclusive fill (documented, and
   identical to A's own masks).
5. **Single-metric vision.** E_sym/D + IoU measure geometric fidelity; they say nothing about
   perceptual plausibility or vehicle symmetry. The seam, tangency and overshoot flags exist
   precisely because a mean error can hide a local failure.
6. `out_of_image_bounds` is a tight threshold on this dataset (contour bbox 1 px inside the
   image); interpret magnitudes, not the boolean alone (§5.4).
7. The stability check covers 3 of 10 vehicles and m ∈ {16, 64, 256} — sufficient for the
   density targets, not a global claim about every setting.
8. No baseline comparison against another evaluation implementation (e.g. an independent
   cv2-based IoU) was run; cross-validation came from analytic geometry tests, the
   perfect-reconstruction self-check, and the recovered O(h²)/O(h⁴) orders.

## 8. What is still waiting for members B and E

| needed from | what | what module D does then |
|---|---|---|
| **B** | *(delivered 2026-11-14, scaled up same day)* 50 curves in `B_Delivery_to_D.zip`, regenerated to **100 curves / 20 vehicles** with B's own script (§0c) | ✅ integrated read-only via `src/adapters/b_adapter.py`; scored into `results/official/B_Periodic_Cubic_Spline/`; cross-validated against an independent scipy periodic spline to 1.1e-13 px. `TEMP_SciPy_Periodic_Spline` is now retired from group-facing claims |
| **E** | official **periodic piecewise linear baseline** through the same contract (`coordinate_system` must be declared if not pixel) | register as `E_Periodic_Linear` (name to be confirmed with E) and evaluate on the identical grid; D's `D_LIN_Periodic_Linear` prototype is a stand-in of the same algorithm class and is then retired, so the group's baseline-vs-spline comparison uses E's code |
| **E** | computational-cost analysis and the integration/reproducibility pass | module D's outputs are the natural substrate: per-setting CSVs, `run_metadata.json` + `environment.lock.json` for reproducibility, and `predictions/` (100 `.npy` + 100 `.json`) as a worked example of the exchange format |
| ~~**A**~~ | *(delivered 2026-11-14)* 20-vehicle update | ✅ adopted as authoritative (`A_Delivery_updated/reference_v2`); 1460 QA checks re-run, B's curves regenerated for the new fleet. Future deliveries need no code change — the QA stage and both evaluators iterate over `manifest.csv` |
| group | decision on whether `reference_v2/manifest.csv` stays the sample authority | already assumed; `--reference-root` allows a v3 drop-in |
| E (or group) | final official method identifiers | `E_Periodic_Linear` is used throughout the docs as a placeholder; renaming is a one-string change in the CLI `--methods` call |
| A | optional re-trace of `tud_29036-sml` / `tud_354072-sml` to drop the pixel whiskers | not required: D scores them as delivered; the artefacts cost 0.48 % / 0.80 % of perimeter and cause one genuine spline self-loop at m = 256 on `tud_354072-sml` |

Module D's side is complete and independently runnable: it produced a full, self-consistent
100-setting evaluation before any teammate code existed, and now scores member B's real
delivery through the identical code path. The remaining external dependency is **member E**
(periodic piecewise linear baseline, computational cost, integration/reproducibility); if E
ships B-style naming, supporting it is a ~30-line mapping module, not a change to any metric.
