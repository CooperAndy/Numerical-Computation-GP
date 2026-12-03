# D Final Audit

Date: 2026-12-02 (Asia/Shanghai). Destination: D_Final/ and D_Final.zip beside the untouched source deliveries.

Scope: independently reproducible D evaluation package. Full B/C/E source implementations are excluded. B/E own their algorithms; D owns the evaluation and reliability work.

Inventory before the inventory/audit/checksum indexes themselves: 1778 files. Added 980; modified 50; retained 469; archived 279. Exact paths, byte lengths, SHA-256 values and categories are in FILE_INVENTORY.csv. The checksum manifest includes those final indexes; checksums.sha256 excludes itself.

## Added / modified / retained / archived

- Added: strict E adapter; final evaluation/comparison/figure/stability/reproduction orchestration; 39 integration regressions; authoritative reference data, official E inputs; 200-setting official results; 10 PNG/SVG comparison figures; final reports, contribution summary and hash manifests.
- Modified: packaged reference search paths, B flat-folder discovery/historical test fixture discovery, final CLI routing, QA report wording, packaging-only test paths, pytest temp configuration, README, environment lock and pinned requirements. Core mathematical/validation modules remain byte-identical.
- Retained: every original ZIP in the parent project, original D_module tree, authoritative input coordinates/JSON, all original historical pilot results and figures, original D source/tests/docs snapshots.
- Archived: prior D documents and source/tests, previous official outputs, superseded reports, the prior 20-vehicle B prediction snapshot, predictions-only 10-vehicle B fixture, E context documentation. Historical prototypes remain results/pilot/prototype_only and figures/pilot; no prototype is used as a third official method.

## Checks and reproducibility

Working suite before the final figure-selection regression: 240 tests, zero failures/errors/skips. Independent fresh extraction and clean pip installation: 241 tests, zero failures/errors/skips; all eight reproduction stages exit 0. Official stability: 200/200 pass on both runs. Dataset QA: 1453 PASS, 7 WARN, 0 FAIL. B: 100 settings/5 warned/0 invalid/0 NA; E: 100/0/0/0.
All 751 authoritative input files match their source ZIP members by SHA-256. All original archive hashes are rechecked unchanged. All 100 existing D B arrays match the newly supplied updated B delivery. Fresh-install metric and reliability outputs reproduce within 1e−14 absolute tolerance (excluding runtime timing).
Fresh verification used an extraction with identical final executable source and input bytes. Final documentation, audit, checksums and execution logs were refreshed after verification. Final ZIP entries and checksums are separately verified after compression.
The first fresh suite skipped one test due to a sibling-directory fixture path; the corrected complete suite was rerun and its pytest_final XML/log are retained. Initial remediated failures are retained in results/reproduction; see D_TEST_REPORT.md for causes, exact command exit codes, test counts, runtimes and environment differences.

## Remaining issues

No missing source delivery, failed required test, invalid setting or NA setting remains. Seven reference QA warnings and five B geometry warnings are intentionally retained. The official deliveries contain only q=4096, so only fixed-q R doubling is validated for official curves; actual q=8192 solver outputs remain unavailable. Cross-platform results are newly validated on the recorded Windows/Python 3.11.9 runtime, not claimed to use the inherited Linux lock. Statistical and pixel-reference limitations remain as documented.

## Exact reproduction commands

From the extracted D_Final directory:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe experiments/reproduce.py
```

This runs environment check, python -m pytest, dataset QA, official B, official E, paired comparison, stability and tracing diagnostics, stopping on any nonzero exit. Individual commands and expected outputs are listed in README.md.

## Original archive checksums

| Filename | SHA-256 |
|---|---|
| A_Delivery_updated.zip | `96e10a5b8018ac15083529c2307e771f5895d4386a5d2aa8998fd397a2bdd67d` |
| B_Delivery_to_D.zip | `1c6797a0fe3c316b7735de69313348611dce67dbd916deeca8ac90357f5b25ea` |
| D_module (2).zip | `432c69c85934459a70004356795bdae7bb030f0f64d117c5bcd9251bf7ef774d` |
| D_module.zip | `99d9f58effb3744992c65ba3e64ba6639b527140b7c499b5e9ee2b6a306974ad` |
| E_Periodic_Linear_100_predictions.zip | `b61f291f5fd3beeddd3c703291aa67a55986d00c6f70168325661261758793a8` |
| Part_E.zip | `9c931be83c5822e45a96dfa5e2ce9bf3cc2c3a1cab0104fb36bf2cb287324c35` |
| B_Delivery_to_D_updated.zip | `83c8993ab6ce88e041e462ed659c35af4680fb92d50e67468e310b92d21ff54d` |
