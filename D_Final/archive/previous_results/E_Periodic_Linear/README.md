# Reserved for member E — periodic piecewise linear baseline

**This directory is intentionally empty of predictions.** Module D does not invent
baseline curves: every number here must come from member E's own solver.

## What module D needs (100 settings)

20 vehicles x m = {16, 32, 64, 128, 256} = **100** reconstructions of A's `reference_v2`
sampling nodes, in either layout:

```
E_Periodic_Linear/curves/<sample_id>_m<m>.npy      float64 (4096, 2)
E_Periodic_Linear/curves/<sample_id>_m<m>.json     sidecar (fields below)
```

or D's own exchange layout (`<sample_id>__<method>__m<m>.npy` + sidecar) — the adapter
probes `outputs/curves/`, then `curves/`, then any folder that pairs `.npy` with `.json`.

Required sidecar fields (module D cross-checks each one against the `.npy` and **refuses**
the file on disagreement — it never repairs metadata):

| field | value |
|---|---|
| `sample_id`, `m`, `q` | must match the filename and the array length |
| `shape`, `dtype` | must match the array on disk (`float64`, `(4096, 2)`) |
| `coordinate_space` | `original_image_pixels` (pixel) or a normalised name; `coordinate_order` must be `["x","y"]` |
| `validation.status` | `passed` / `failed`; a failed record is scored as NA with E's reason, never dropped |
| `method` | mapped to `E_Periodic_Linear` (rename at the adapter boundary if you prefer another id) |

The loop must contain `q` **unique** points: do not append the closing point. D rejects a
duplicated endpoint (it would double-weight the seam) unless loaded with
`allow_endpoint_duplicate=True`, which strips it and records that in `notes`.

## Running E's evaluation once the curves exist

```bash
python experiments/run_official_evaluation.py \
    --source ../E_Delivery_to_D --method-id E_Periodic_Linear
```

That writes `results/official/E_Periodic_Linear/` with the same raw / summary /
per-vehicle / reliability files as B, and reports that E's arrays arrived byte-identical to
what D scored.

## The final group comparison (only after E lands)

20 vehicles x 5 densities x 2 methods = **200 settings**, B's spline vs E's piecewise
linear, paired per vehicle:

```bash
python experiments/run_method_comparison.py \
    --methods B_Periodic_Cubic_Spline,E_Periodic_Linear
```

Statistical rules that will apply: the unit of analysis is the **vehicle (n = 20)**; the
five densities are repeated measures on the same vehicles and are averaged per vehicle for
the headline paired test; failures stay in the denominator; no assumption that either
method must win.
