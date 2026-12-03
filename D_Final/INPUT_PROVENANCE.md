# Input provenance

Authoritative reference: `A_Delivery_updated.zip`, extracted directly into `data/reference/A_Delivery_updated/`. The embedded A tree in B packages is never used.

B source: `B_Delivery_to_D_updated.zip` (added during organization), 100 NPY + 100 JSON. All 100 NPY files match the previously stored D 20-vehicle predictions byte-for-byte; `archive/B_updated_identity_check.json` records each comparison. The final inputs are copied directly from the updated B archive, including unchanged sidecars.

E source: `E_Periodic_Linear_100_predictions.zip`, 100 NPY + 100 JSON. Part_E.zip was inspected for documentation/ownership/cost context; its algorithm source is not bundled or used to regenerate predictions.

All 200 prediction arrays are float64, shape (4096,2), original image pixels (x,y), y downward, no duplicate endpoint. B metadata vocabulary is mapped without coordinate transformations. E filenames and sidecars are strictly cross-checked.

The existing D_module file contents match D_module (2).zip exactly. The original D source/experiments/tests are retained under archive/original_D_source; original reports/docs are archived. Core metric, rasterization, validation, pipeline, data_loader, integration and QA source bytes remain unchanged.

## Original archive SHA-256

| Source filename | SHA-256 |
|---|---|
| A_Delivery_updated.zip | `96e10a5b8018ac15083529c2307e771f5895d4386a5d2aa8998fd397a2bdd67d` |
| B_Delivery_to_D.zip | `1c6797a0fe3c316b7735de69313348611dce67dbd916deeca8ac90357f5b25ea` |
| D_module (2).zip | `432c69c85934459a70004356795bdae7bb030f0f64d117c5bcd9251bf7ef774d` |
| D_module.zip | `99d9f58effb3744992c65ba3e64ba6639b527140b7c499b5e9ee2b6a306974ad` |
| E_Periodic_Linear_100_predictions.zip | `b61f291f5fd3beeddd3c703291aa67a55986d00c6f70168325661261758793a8` |
| Part_E.zip | `9c931be83c5822e45a96dfa5e2ce9bf3cc2c3a1cab0104fb36bf2cb287324c35` |
| B_Delivery_to_D_updated.zip | `83c8993ab6ce88e041e462ed659c35af4680fb92d50e67468e310b92d21ff54d` |

Each of the 751 reference/prediction input files is bound to its exact source ZIP member and SHA-256 in `archive/input_file_manifest.json`. The historical A reference is regression-only, never selected over the packaged updated reference. Historical B tests use a curves-only archive derived from the old B delivery.

## Environment differences

| Component | Inherited baseline | Actual final runtime |
|---|---|---|
| OS | Linux, kernel 6.8.0-138-generic | Windows x64, platform reported as Windows-10-10.0.26200-SP0 |
| Python | 3.10.12 | 3.11.9 |
| numpy | 2.2.6 | 2.2.6 |
| scipy | 1.15.3 | 1.15.3 |
| pandas | 2.3.3 | 2.3.3 |
| shapely | 2.1.2 | 2.1.2 |
| matplotlib | 3.10.9 | 3.10.7 |
| Pillow | 12.3.0 | 12.0.0 |
| pytest | 9.2.0 | 8.4.2 |

A clean Python 3.11 virtual environment was created for this work. The actual installed runtime is captured in the current lock and all direct/transitive versions are frozen in requirements.txt. The old lock/requirements remain under archive/original_documentation. The first check against the inherited lock exited 1 as expected; that log is retained. Tests and stability are explicitly rerun rather than assuming cross-platform equality.

Original archives and original extracted project folders are preserved. A separate inventory/change list appears in D_FINAL_AUDIT.md.
