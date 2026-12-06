# q-doubling source compatibility check

Verified on 2026-12-06 using the repository sources and the recorded Python 3.11.9 environment.

## Change

E's adapter gained only `load_d_api` in commit `c0a8342`; its linear core, package initializer and prediction producer did not change. The source lock retains every original archive fingerprint and additionally accepts this reviewed adapter by its exact SHA-256. Other source changes still fail verification. New provenance records actual fingerprints and approved differences from the archive.

## Executed verification

- Complete D test suite: **84 passed**, including seven source-version regression cases. Modified LU, spline, linear-core and unreviewed adapter files are rejected.
- Official q experiment: **18/18 PASS**, with the original three vehicles, m = 16, 64, 256, q = 4096/8192, R = 2048, and unchanged distance/IoU thresholds.
- Regenerated baseline coordinates: **18/18 bitwise identical** to the delivered predictions, maximum difference 0 px.
- Maximum absolute normalized-distance change: **9.785757262229921e-08**.
- Maximum absolute IoU change: **0.0007497385036272508**.
- The complete rerun CSV matches the committed CSV after LF/CRLF newline normalization. Its runtime SHA-256 is `b82a582a847a82f4549e98df416a2325a17e2cb6941e5eca5ec4a4aab0712ffd`, equal to the original recorded experiment hash. All scientific summary fields match.
- The original `Part_E.zip` source also passes the retained archive fingerprints.

Outputs were written outside the repository. All existing predictions, reference data, scientific result files, experiment parameters and numerical routines remain byte-identical. The 200-setting R study was preserved and was not rerun for this source-compatibility change.

From `D_Final/`, reproduce the q check without replacing archived results:

```bash
python experiments/official_q_stability.py --b-root ../B_Delivery_to_D_updated --e-root ../Part_E/E_module --out-dir reproduced/q_stability
```
