# Vehicle Evaluation

Compare periodic cubic spline and linear reconstructions using normalized contour distance, IoU and geometric reliability checks.

## Run

Use Python 3.11 and an activated virtual environment. From `D_Final/`:

```bash
python -m pip install -r requirements.txt
python -m pytest
python run.py
```

For environment setup, see the [project README](../README.md#setup).

The run covers 20 vehicles × five knot counts (16, 32, 64, 128, 256) × two methods, with q = 4,096 and R = 2,048. It recomputes metrics, paired statistics, geometry diagnostics and figures. Generated outputs replace files in the output directories below.

## Inputs and outputs

Inputs are included: A's reference data in `data/reference/`, and 100 predictions per method in `results/official/*/predictions/`. To regenerate predictions, follow the [spline](../B_Delivery_to_D_updated/README.md) and [linear](../Part_E/E_module/README.md) instructions.

| Output | Location |
|---|---|
| Metrics, summaries and paired statistics | [results/official/comparison/](results/official/comparison/) |
| Per-method evaluation and geometry flags | [results/official/](results/official/) |
| Stability tables and source records | [results/stability/](results/stability/) |
| Figures | [figures/](figures/) |
| Analysis and tracing diagnostics | [reports/](reports/) |

## Stability experiments

The default run reads archived stability results for plotting. From `D_Final/`, rerun the full evaluation and both stability studies with:

```bash
python run.py --stability --b-root ../B_Delivery_to_D_updated --e-root ../Part_E/E_module
```

To rerun only the 18 q-doubling pairs without replacing archived results:

```bash
python experiments/official_q_stability.py --b-root ../B_Delivery_to_D_updated --e-root ../Part_E/E_module --out-dir reproduced/q_stability
```

[The source lock](configs/official_q_sources.lock.json) accepts the original deliveries and the reviewed repository E adapter. Algorithm files remain strictly hash-checked; actual source fingerprints are recorded in each run. Preserve file bytes when extracting or cloning.

Further details: [metric definitions](reports/RESEARCH_NOTES.md), [recorded reproduction](REPRODUCTION_REPORT.md), [AI use](AI_USE.md).
